"""
Spark CLI Client Wrapper.
"""
import math
import os
import sys
import time
import sqlite3
import subprocess
import shutil
import re
import glob
import email
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from .models import EmailSummary, OTPResult
from .config import config, DEFAULT_RULES
from .extractor import (
    extract_otp_from_thread,
    strict_subject_rule,
    get_domain_brand,
    get_domain_tokens,
    extract_brand_hint_tokens,
    get_root_domain,
    clean_domain,
    is_hosted_idp_domain,
    resolve_target_domain,
    sanitize_account_email,
    recipient_matches_account,
    COMMON_SERVICE_SUBDOMAINS,
    OTP_INTENT_PATTERN,
    SECURITY_LOGIN_ALERT_SUBJECT_RE,
    has_preheader_padding,
    _strip_html_body,
    _strip_urls_for_code_extraction,
    parse_email_date,
    domain_matches,
)

def parse_emails_table_output(raw_output: str) -> List[EmailSummary]:
    """Parse `spark emails` table output into EmailSummary items."""
    results = []
    lines = raw_output.splitlines()
    in_table = False
    
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("ID") and "Account" in stripped:
            in_table = True
            continue
        if stripped.startswith("Page ") or stripped.startswith("Emails in"):
            continue
        if not in_table:
            continue
            
        match = re.match(
            r"^\s*(\d+)\s+([^\s]+@[^\s]+|\"[^\"]+\")\s+(.*?)\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\s+(.*)$",
            line
        )
        if match:
            msg_id = match.group(1).strip()
            account = match.group(2).strip()
            sender = match.group(3).strip()
            date_str = match.group(4).strip()
            rest = match.group(5).strip()
            
            flags = ""
            flags_match = re.search(
                r"\s+((?:unread|read|starred|pinned|attachment|replied|forwarded|draft)(?:\s+(?:unread|read|starred|pinned|attachment|replied|forwarded|draft))*)$",
                rest,
                re.IGNORECASE
            )
            if flags_match:
                flags = flags_match.group(1).strip()
                subject = rest[:flags_match.start()].strip()
            else:
                subject = rest
                
            results.append(EmailSummary(
                message_id=msg_id,
                account=account,
                sender=sender,
                date_str=date_str,
                subject=subject,
                flags=flags
            ))
    return results

def parse_accounts_output(raw_output: str) -> List[str]:
    """Parse `spark accounts` output to extract email addresses."""
    accounts = []
    for line in raw_output.splitlines():
        match = re.search(r"Email Account:\s*([^\s@]+@[^\s@]+)", line)
        if match:
            acc = match.group(1).strip().strip('"')
            if acc not in accounts:
                accounts.append(acc)
    return accounts


def _exact_mailbox(raw: Optional[str], normalized: Optional[str]) -> bool:
    """Strict lookups must not turn a partial or malformed query into an account."""
    if not isinstance(raw, str) or not normalized or raw.strip().lower() != normalized.lower():
        return False
    return bool(re.fullmatch(
        r"[a-z0-9_%+-]+(?:\.[a-z0-9_%+-]+)*@"
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",
        normalized, re.ASCII | re.IGNORECASE,
    ))


class SparkClient:
    def __init__(
        self,
        spark_bin: Optional[str] = None,
        sqlite_path: Optional[str] = None,
        apple_mail_path: Optional[str] = None,
    ):
        self.spark_bin = spark_bin if spark_bin is not None else config.spark_bin
        self.sqlite_path = sqlite_path
        self.apple_mail_path = apple_mail_path
        self._thread_cache: Dict[str, str] = {}
        if spark_bin is None and not shutil.which(self.spark_bin):
            found = shutil.which("spark")
            if found:
                self.spark_bin = found

    @staticmethod
    def _has_silent_full_disk_access() -> bool:
        """Check macOS Full Disk Access via TCC.db without triggering any TCC prompt."""
        if sys.platform != "darwin":
            return True
        if os.environ.get("SPARK_OTP_SKIP_TCC_GUARD", "").lower() in ("1", "true", "yes"):
            return True
        for candidate in (
            Path("/Library/Application Support/com.apple.TCC/TCC.db"),
            Path.home() / "Library/Application Support/com.apple.TCC/TCC.db",
        ):
            try:
                with candidate.open("rb") as fh:
                    fh.read(1)
                return True
            except PermissionError:
                return False
            except OSError:
                continue
        return False

    @staticmethod
    def _is_macos_tcc_protected_path(path: Path) -> bool:
        """Return True when path resides in macOS TCC-gated Mail/Containers directories."""
        if sys.platform != "darwin":
            return False
        norm = os.path.normpath(os.path.expanduser(str(path)))
        return (
            "/Library/Mail" in norm
            or "/Library/Containers/" in norm
            or "/Library/Group Containers/" in norm
        )

    def _find_apple_mail_sqlite_db(self) -> Optional[Path]:
        """Locate macOS Mail.app Envelope Index SQLite database."""
        target = self.apple_mail_path if self.apple_mail_path is not None else getattr(config, "apple_mail_sqlite_path", "auto")
        if target in ("disabled", "off", "0", ""):
            return None
        if target and target != "auto":
            p = Path(os.path.expanduser(target))
            if self._is_macos_tcc_protected_path(p) and not self._has_silent_full_disk_access():
                return None
            if p.is_file() and os.access(p, os.R_OK):
                return p
            return None

        if self.sqlite_path in ("disabled", "off", "0") and self.apple_mail_path is None:
            return None

        base_dir = Path(os.path.expanduser("~/Library/Mail"))
        if self._is_macos_tcc_protected_path(base_dir) and not self._has_silent_full_disk_access():
            return None

        for v in ["V12", "V11", "V10", "V9"]:
            candidate = base_dir / v / "MailData" / "Envelope Index"
            if candidate.is_file() and os.access(candidate, os.R_OK):
                return candidate

        matches = sorted(base_dir.glob("V*/MailData/Envelope Index"), reverse=True)
        for m in matches:
            if m.is_file() and os.access(m, os.R_OK):
                return m
        return None

    @staticmethod
    def _stamp_row_precision(res: Optional["OTPResult"], pk, received_ts, now: Optional[datetime] = None) -> Optional["OTPResult"]:
        """Stamp an extraction result with the database row as the timing SSOT.

        Root cause (F-OTP-2): the `fetch_thread()` full-thread fallback text carries a
        minute-granular `Date:` line, so an OTPResult built from it used to report
        `received_at` truncated to `:00`. The race guard compares `received_at` against
        the login-request lower bound, so a truncated fresh code (e.g. 21:12:50 ->
        21:12:00) would be misclassified as stale and never submitted. The database row
        (`receivedDate`) is authoritative: overwrite `received_at`, `expires_at`
        (received_at + TTL), `message_id` and `time_remaining_seconds` from it.
        """
        if res is None:
            return None
        try:
            rec_dt = datetime.fromtimestamp(float(received_ts))
        except Exception:
            return res
        try:
            old_rec = None
            old_exp = None
            try:
                old_rec = datetime.fromisoformat(res.received_at)
            except Exception:
                old_rec = None
            try:
                old_exp = datetime.fromisoformat(res.expires_at)
            except Exception:
                old_exp = None
            ttl_seconds = None
            if old_rec is not None and old_exp is not None:
                delta = (old_exp - old_rec).total_seconds()
                if delta > 0:
                    ttl_seconds = delta
            if ttl_seconds is None:
                rule = next((r for r in config.rules if r.name == res.service), None)
                ttl_seconds = float(getattr(rule, "default_ttl_seconds", 600) or 600) if rule else 600.0
            exp_dt = rec_dt + timedelta(seconds=ttl_seconds)
            ref = now or datetime.now()
            res.received_at = rec_dt.isoformat()
            res.expires_at = exp_dt.isoformat()
            res.message_id = str(pk)
            res.time_remaining_seconds = max(0, int((exp_dt - ref).total_seconds()))
            res.is_expired = exp_dt <= ref
        except Exception:
            return res
        return res

    def _get_otp_from_apple_mail(
        self,
        domain: Optional[str],
        max_age: int,
        account: Optional[str],
        current_time: datetime,
        exclude_codes: Optional[List[str]] = None,
        exclude_message_ids: Optional[List[str]] = None,
        since_time: Optional[float] = None,
        allow_expired: bool = False,
        fallback_expired: bool = False,
        brand_hint: Optional[str] = None,
        strict_account: bool = False,
    ) -> Optional[OTPResult]:
        """
        Direct Apple Mail Envelope Index fast-path (<5ms).
        Queries local macOS Mail database for business domain mailboxes.
        """
        db_path = self._find_apple_mail_sqlite_db()
        if not db_path:
            return None

        include_expired = allow_expired or (domain is not None and fallback_expired)
        rule_max_ttl = max((r.default_ttl_seconds for r in config.rules), default=600)
        effective_max_age = max(max_age, rule_max_ttl, 86400 if include_expired else 0)
        since_timestamp = current_time.timestamp() - effective_max_age
        if since_time is not None and since_time > since_timestamp:
            since_timestamp = since_time
        until_timestamp = current_time.timestamp() + 30.0

        rows = None
        try:
            uri = f"file:{db_path}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT 
                        m.ROWID as pk,
                        a.address as sender_email,
                        a.comment as sender_name,
                        rec_a.address as recipient_email,
                        s.subject as subject,
                        sum_t.summary as body,
                        m.date_received as received_ts,
                        mb.url as mailbox_url
                    FROM messages m
                    LEFT JOIN addresses a ON m.sender = a.ROWID
                    LEFT JOIN subjects s ON m.subject = s.ROWID
                    LEFT JOIN summaries sum_t ON m.summary = sum_t.ROWID
                    LEFT JOIN recipients r ON r.message = m.ROWID AND r.type = 0
                    LEFT JOIN addresses rec_a ON r.address = rec_a.ROWID
                    LEFT JOIN mailboxes mb ON m.mailbox = mb.ROWID
                    WHERE m.date_received >= ? AND m.date_received <= ?
                    ORDER BY m.date_received DESC
                    LIMIT 80
                    """,
                    (since_timestamp, until_timestamp),
                )
                rows = cursor.fetchall()
            finally:
                conn.close()
        except Exception:
            return None

        if not rows:
            return None

        account = sanitize_account_email(account)
        if account:
            matching_acc = [r for r in rows if recipient_matches_account(r[3], account)]
            if strict_account:
                rows = matching_acc
            else:
                other_acc = [r for r in rows if not recipient_matches_account(r[3], account)]
                if matching_acc and other_acc:
                    newest_match_ts = matching_acc[0][6]
                    newest_other_ts = other_acc[0][6]
                    if newest_other_ts > newest_match_ts + 180:
                        rows = other_acc + matching_acc
                    else:
                        rows = matching_acc + other_acc
                elif matching_acc:
                    rows = matching_acc
                else:
                    rows = other_acc

        exclude_codes_set = set(str(c).strip().upper() for c in exclude_codes) if exclude_codes else set()
        exclude_msg_ids_set = set(str(m).strip() for m in exclude_message_ids) if exclude_message_ids else set()

        first_expired_otp: Optional[OTPResult] = None

        for pk, sender, s_name, recipient, subject, body, received_ts, mailbox_url in rows:
            if exclude_msg_ids_set and str(pk) in exclude_msg_ids_set:
                continue
            if since_time is not None and received_ts < since_time:
                continue
            if first_expired_otp and received_ts < (current_time.timestamp() - max_age):
                break
            sender = sender or ""
            recipient = recipient or ""
            subject = subject or ""
            body = body or ""
            dt_str = datetime.fromtimestamp(received_ts).strftime("%Y-%m-%d %H:%M:%S")

            thread_text = f"ID: {pk}\nSubject: {subject}\nFrom: {sender}\nTo: {recipient}\nDate: {dt_str}\n\n{body}\n"

            res = extract_otp_from_thread(
                thread_text=thread_text,
                domain_filter=domain,
                rules=config.rules,
                now=current_time,
                max_age_seconds=max_age,
                allow_expired=False,
                brand_hint=brand_hint,
            )
            if res:
                res = self._stamp_row_precision(res, pk, received_ts, current_time)
                if (not exclude_codes_set or res.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res.message_id not in exclude_msg_ids_set):
                    return res
            elif include_expired and first_expired_otp is None:
                res_exp = extract_otp_from_thread(
                    thread_text=thread_text,
                    domain_filter=domain,
                    rules=config.rules,
                    now=current_time,
                    max_age_seconds=max_age,
                    allow_expired=True,
                    brand_hint=brand_hint,
                )
                if res_exp:
                    res_exp = self._stamp_row_precision(res_exp, pk, received_ts, current_time)
                    if (not exclude_codes_set or res_exp.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_exp.message_id not in exclude_msg_ids_set):
                        first_expired_otp = res_exp

            # Only check full .emlx body if the subject, body, or rule relates to the domain or OTP intent
            if strict_subject_rule(domain, config.rules, subject):
                continue
            intent_match = bool(OTP_INTENT_PATTERN.search(subject) or OTP_INTENT_PATTERN.search(body))
            matching_rules = [
                r for r in config.rules
                if re.search(r.sender_pattern, sender) and re.search(r.subject_pattern, subject)
            ]
            if matching_rules:
                intent_match = True

            domain_ok = not domain
            if domain:
                for r in matching_rules:
                    if domain_matches(domain, None, r.associated_domains, sender, subject, body, brand_hint=brand_hint):
                        domain_ok = True
                        break
                if not domain_ok:
                    domain_ok = domain_matches(domain, None, None, sender, subject, body, brand_hint=brand_hint)

            if intent_match and domain_ok:
                row_age = current_time.timestamp() - received_ts
                rule_ttl_cap = max((r.default_ttl_seconds for r in matching_rules), default=max_age)
                can_still_be_valid = row_age <= max(max_age, rule_ttl_cap, 3600)
                if not can_still_be_valid and not (include_expired and first_expired_otp is None):
                    continue
                full_body = self._find_emlx_for_message(db_path, pk, mailbox_url=mailbox_url)
                if full_body and full_body != body:
                    full_thread_text = f"ID: {pk}\nSubject: {subject}\nFrom: {sender}\nTo: {recipient}\nDate: {dt_str}\n\n{full_body}\n"
                    res_full = extract_otp_from_thread(
                        thread_text=full_thread_text,
                        domain_filter=domain,
                        rules=config.rules,
                        now=current_time,
                        max_age_seconds=max_age,
                        allow_expired=False,
                        brand_hint=brand_hint,
                    )
                    if res_full:
                        res_full = self._stamp_row_precision(res_full, pk, received_ts, current_time)
                        if (not exclude_codes_set or res_full.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_full.message_id not in exclude_msg_ids_set):
                            return res_full
                    elif include_expired and first_expired_otp is None:
                        res_full_exp = extract_otp_from_thread(
                            thread_text=full_thread_text,
                            domain_filter=domain,
                            rules=config.rules,
                            now=current_time,
                            max_age_seconds=max_age,
                            allow_expired=True,
                            brand_hint=brand_hint,
                        )
                        if res_full_exp:
                            res_full_exp = self._stamp_row_precision(res_full_exp, pk, received_ts, current_time)
                            if (not exclude_codes_set or res_full_exp.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_full_exp.message_id not in exclude_msg_ids_set):
                                first_expired_otp = res_full_exp

        if include_expired and first_expired_otp:
            return first_expired_otp

        return None

    def _find_emlx_for_message(
        self,
        db_path: Path,
        message_id: int,
        mailbox_url: Optional[str] = None,
    ) -> Optional[str]:
        """Locate .emlx file corresponding to Apple Mail message ROWID and return body text."""
        try:
            from urllib.parse import urlparse, unquote

            if db_path.parent.name == "MailData":
                mail_v_dir = db_path.parent.parent
            else:
                mail_v_dir = db_path.parent

            if not mailbox_url and db_path.is_file():
                try:
                    uri = f"file:{db_path.resolve()}?mode=ro"
                    with sqlite3.connect(uri, uri=True, timeout=1.0) as conn:
                        row = conn.execute(
                            "SELECT mb.url FROM messages m LEFT JOIN mailboxes mb ON m.mailbox = mb.ROWID "
                            "WHERE m.ROWID = ? LIMIT 1;",
                            (int(message_id),),
                        ).fetchone()
                        if row and row[0]:
                            mailbox_url = row[0]
                except Exception:
                    pass

            matches: List[str] = []
            if mailbox_url:
                parsed = urlparse(mailbox_url)
                uuid_part = unquote(parsed.netloc or "").strip()
                mbox_parts = [p + ".mbox" for p in unquote(parsed.path or "").strip("/").split("/") if p]
                if uuid_part and mbox_parts:
                    mbox_dir = mail_v_dir / uuid_part
                    for part in mbox_parts:
                        mbox_dir = mbox_dir / part
                    escaped_mbox = glob.escape(str(mbox_dir))
                    rev_digits = list(reversed(str(int(message_id) // 1000))) if int(message_id) >= 1000 else []
                    direct_patterns = []
                    if rev_digits:
                        direct_patterns.append(os.path.join(escaped_mbox, "*", "Data", *rev_digits, "Messages", f"{message_id}*.emlx"))
                        direct_patterns.append(os.path.join(escaped_mbox, "Data", *rev_digits, "Messages", f"{message_id}*.emlx"))
                    else:
                        direct_patterns.append(os.path.join(escaped_mbox, "*", "Data", "Messages", f"{message_id}*.emlx"))
                        direct_patterns.append(os.path.join(escaped_mbox, "Data", "Messages", f"{message_id}*.emlx"))
                    for pat in direct_patterns:
                        matches = glob.glob(pat)
                        if matches:
                            break
                    if not matches and mbox_dir.exists():
                        matches = glob.glob(os.path.join(escaped_mbox, "**", f"{message_id}*.emlx"), recursive=True)

            if not matches:
                pattern = os.path.join(glob.escape(str(mail_v_dir)), "**", f"{message_id}*.emlx")
                matches = glob.glob(pattern, recursive=True)
            if not matches:
                return None
            emlx_file = matches[0]
            with open(emlx_file, "rb") as f:
                f.readline()  # Skip first line byte count
                raw_bytes = f.read()
            msg = email.message_from_bytes(raw_bytes)
            plain_parts = []
            html_parts = []
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    if ctype == "text/plain":
                        payload = part.get_payload(decode=True)
                        if payload:
                            plain_parts.append(payload.decode("utf-8", errors="ignore"))
                    elif ctype == "text/html":
                        payload = part.get_payload(decode=True)
                        if payload:
                            html_parts.append(payload.decode("utf-8", errors="ignore"))
            else:
                ctype = msg.get_content_type()
                payload = msg.get_payload(decode=True)
                if payload:
                    decoded = payload.decode("utf-8", errors="ignore")
                    if ctype == "text/html":
                        html_parts.append(decoded)
                    else:
                        plain_parts.append(decoded)

            if plain_parts:
                return "\n\n".join(plain_parts).strip()
            elif html_parts:
                raw_html = "\n\n".join(html_parts)
                cleaned = _strip_html_body(raw_html)
                if cleaned == raw_html and "<" in raw_html:
                    cleaned = re.sub(r"<[^>]+>", " ", raw_html)
                    cleaned = "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines())
                    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
                return cleaned
        except Exception:
            pass
        return None

    def _find_sqlite_db(self) -> Optional[Path]:
        """Locate Spark Desktop SQLite database on macOS."""
        target = self.sqlite_path if self.sqlite_path is not None else getattr(config, "sqlite_db_path", "auto")
        if target in ("disabled", "off", "0", ""):
            return None
        if target and target != "auto":
            p = Path(os.path.expanduser(target))
            if p.is_file() and os.access(p, os.R_OK):
                return p
            return None

        candidates = [
            Path(os.path.expanduser("~/Library/Application Support/Spark Mail/core-data/messages.sqlite")),
            Path(os.path.expanduser("~/Library/Containers/com.readdle.SparkDesktop-setapp/Data/Library/Application Support/Spark Mail/core-data/messages.sqlite")),
            Path(os.path.expanduser("~/Library/Application Support/Spark Mail Helper/core-data/messages.sqlite")),
        ]
        for p in candidates:
            if self._is_macos_tcc_protected_path(p) and not self._has_silent_full_disk_access():
                continue
            if p.is_file() and os.access(p, os.R_OK):
                return p
        return None

    def _find_cache_sqlite_db(self) -> Optional[Path]:
        """Locate Spark Desktop cache.sqlite database on macOS."""
        target = self.sqlite_path if self.sqlite_path is not None else getattr(config, "sqlite_db_path", "auto")
        if target in ("disabled", "off", "0", ""):
            return None
        if target and target != "auto":
            custom_p = Path(os.path.expanduser(target))
            candidate_cache = custom_p.parent / "cache.sqlite"
            if candidate_cache.is_file() and os.access(candidate_cache, os.R_OK):
                return candidate_cache

        msg_db = self._find_sqlite_db()
        if msg_db:
            candidate = msg_db.parent / "cache.sqlite"
            if candidate.is_file() and os.access(candidate, os.R_OK):
                return candidate

        candidates = [
            Path(os.path.expanduser("~/Library/Application Support/Spark Mail/core-data/cache.sqlite")),
            Path(os.path.expanduser("~/Library/Containers/com.readdle.SparkDesktop-setapp/Data/Library/Application Support/Spark Mail/core-data/cache.sqlite")),
            Path(os.path.expanduser("~/Library/Application Support/Spark Mail Helper/core-data/cache.sqlite")),
        ]
        for p in candidates:
            if self._is_macos_tcc_protected_path(p) and not self._has_silent_full_disk_access():
                continue
            if p.is_file() and os.access(p, os.R_OK):
                return p
        return None

    def _get_spark_sqlite_accounts(self) -> List[str]:
        """Directly query Spark SQLite messages.sqlite for configured accounts."""
        db_path = self._find_sqlite_db()
        if not db_path:
            return []
        acc_list: List[str] = []
        try:
            uri = f"file:{db_path.resolve()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT DISTINCT json_extract(additionalInfo, '$.accountAddress') "
                    "FROM accounts WHERE additionalInfo IS NOT NULL AND json_extract(additionalInfo, '$.accountAddress') IS NOT NULL;"
                )
                for (addr,) in cur.fetchall():
                    if addr and isinstance(addr, str):
                        clean_addr = addr.strip()
                        if "@" in clean_addr and clean_addr not in acc_list:
                            acc_list.append(clean_addr)
            finally:
                conn.close()
        except Exception:
            pass
        return sorted(acc_list)

    def _get_html_body_from_cache_sqlite(self, message_id: str) -> Optional[str]:
        """Directly query cache.sqlite messageBodyHtml table for email HTML body."""
        try:
            msg_pk = int(message_id)
        except (ValueError, TypeError):
            return None

        cache_db = self._find_cache_sqlite_db()
        if not cache_db:
            return None

        try:
            uri = f"file:{cache_db.resolve()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT data FROM messageBodyHtml WHERE messagePk = ? AND data IS NOT NULL LIMIT 1;",
                    (msg_pk,)
                )
                row = cur.fetchone()
                if row and row[0]:
                    raw_data = row[0]
                    if isinstance(raw_data, bytes):
                        return raw_data.decode("utf-8", errors="ignore")
                    elif isinstance(raw_data, str):
                        return raw_data
            finally:
                conn.close()
        except Exception:
            pass
        return None

    def _get_otp_from_sqlite(
        self,
        domain: Optional[str],
        max_age: int,
        account: Optional[str],
        current_time: datetime,
        exclude_codes: Optional[List[str]] = None,
        exclude_message_ids: Optional[List[str]] = None,
        since_time: Optional[float] = None,
        allow_expired: bool = False,
        fallback_expired: bool = False,
        brand_hint: Optional[str] = None,
        strict_account: bool = False,
    ) -> Optional[OTPResult]:
        """
        Direct SQLite fast-path lookup (<5ms).
        Bypasses Spark CLI IPC latency, avoids thread deduplication bugs,
        and directly reads real-time incoming messages from Spark's local store.
        """
        db_path = self._find_sqlite_db()
        if not db_path:
            return None

        include_expired = allow_expired or (domain is not None and fallback_expired)
        rule_max_ttl = max((r.default_ttl_seconds for r in config.rules), default=600)
        effective_max_age = max(max_age, rule_max_ttl, 86400 if include_expired else 0)
        since_timestamp = current_time.timestamp() - effective_max_age
        if since_time is not None and since_time > since_timestamp:
            since_timestamp = since_time
        until_timestamp = current_time.timestamp() + 30.0

        try:
            uri = f"file:{db_path}?mode=ro"
            with sqlite3.connect(uri, uri=True, timeout=2.0) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT pk, messageFrom, messageTo, subject, shortBody, receivedDate, unseen
                    FROM messages
                    WHERE receivedDate >= ? AND receivedDate <= ?
                    ORDER BY receivedDate DESC
                    LIMIT 150
                    """,
                    (since_timestamp, until_timestamp)
                )
                rows = cursor.fetchall()
        except Exception:
            return None

        if not rows:
            return None

        # Sort messages matching preferred_account first, followed by others.
        # Recency-aware guard: if another account has an OTP that is substantially fresher
        # (>180s newer) than the target account's newest message, prioritize the fresh attempt
        # so a stale OTP from an old default account doesn't hijack a live login attempt.
        account = sanitize_account_email(account)
        if account:
            matching_acc = [r for r in rows if recipient_matches_account(r[2], account)]
            if strict_account:
                rows = matching_acc
            else:
                other_acc = [r for r in rows if not recipient_matches_account(r[2], account)]
                if matching_acc and other_acc:
                    newest_match_ts = matching_acc[0][5]
                    newest_other_ts = other_acc[0][5]
                    if newest_other_ts > newest_match_ts + 180:
                        rows = other_acc + matching_acc
                    else:
                        rows = matching_acc + other_acc
                elif matching_acc:
                    rows = matching_acc
                else:
                    rows = other_acc

        exclude_codes_set = set(str(c).strip().upper() for c in exclude_codes) if exclude_codes else set()
        exclude_msg_ids_set = set(str(m).strip() for m in exclude_message_ids) if exclude_message_ids else set()

        first_expired_otp: Optional[OTPResult] = None

        for pk, sender, recipient, subject, short_body, received_ts, unseen in rows:
            if exclude_msg_ids_set and str(pk) in exclude_msg_ids_set:
                continue
            if since_time is not None and received_ts < since_time:
                continue
            if first_expired_otp and received_ts < (current_time.timestamp() - max_age):
                break
            sender = sender or ""
            recipient = recipient or ""
            subject = subject or ""
            short_body = short_body or ""
            dt_str = datetime.fromtimestamp(received_ts).strftime("%Y-%m-%d %H:%M:%S")

            thread_text = f"ID: {pk}\nSubject: {subject}\nFrom: {sender}\nTo: {recipient}\nDate: {dt_str}\n\n{short_body}\n"

            res = extract_otp_from_thread(
                thread_text=thread_text,
                domain_filter=domain,
                rules=config.rules,
                now=current_time,
                max_age_seconds=max_age,
                allow_expired=False,
                brand_hint=brand_hint,
            )
            if res:
                rule_obj = next((r for r in config.rules if r.name == res.service), None)
                if rule_obj and rule_obj.callback_regex and not res.callback_url:
                    full_thread = self.fetch_thread(str(pk))
                    if full_thread:
                        res_cb = extract_otp_from_thread(
                            thread_text=full_thread,
                            domain_filter=domain,
                            rules=config.rules,
                            now=current_time,
                            max_age_seconds=max_age,
                            allow_expired=False,
                            brand_hint=brand_hint,
                        )
                        if res_cb and res_cb.callback_url:
                            res = res_cb
                res = self._stamp_row_precision(res, pk, received_ts, current_time)
                if (not exclude_codes_set or res.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res.message_id not in exclude_msg_ids_set):
                    return res
            elif include_expired and first_expired_otp is None:
                res_exp = extract_otp_from_thread(
                    thread_text=thread_text,
                    domain_filter=domain,
                    rules=config.rules,
                    now=current_time,
                    max_age_seconds=max_age,
                    allow_expired=True,
                    brand_hint=brand_hint,
                )
                if res_exp:
                    rule_obj = next((r for r in config.rules if r.name == res_exp.service), None)
                    if rule_obj and rule_obj.callback_regex and not res_exp.callback_url:
                        full_thread = self.fetch_thread(str(pk))
                        if full_thread:
                            res_exp_cb = extract_otp_from_thread(
                                thread_text=full_thread,
                                domain_filter=domain,
                                rules=config.rules,
                                now=current_time,
                                max_age_seconds=max_age,
                                allow_expired=True,
                                brand_hint=brand_hint,
                            )
                            if res_exp_cb and res_exp_cb.callback_url:
                                res_exp = res_exp_cb
                    res_exp = self._stamp_row_precision(res_exp, pk, received_ts, current_time)
                    if (not exclude_codes_set or res_exp.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_exp.message_id not in exclude_msg_ids_set):
                        first_expired_otp = res_exp

            # If short_body was truncated or did not yield code, check if full thread should be fetched
            if strict_subject_rule(domain, config.rules, subject):
                continue
            has_otp_intent = bool(OTP_INTENT_PATTERN.search(subject) or OTP_INTENT_PATTERN.search(short_body))
            matching_rules = [
                r for r in config.rules
                if re.search(r.sender_pattern, sender) and re.search(r.subject_pattern, subject)
            ]
            has_otp_intent = has_otp_intent or bool(matching_rules)

            domain_ok = not domain
            if domain:
                for r in matching_rules:
                    if domain_matches(domain, None, r.associated_domains, sender, subject, short_body, brand_hint=brand_hint):
                        domain_ok = True
                        break
                if not domain_ok:
                    domain_ok = domain_matches(domain, None, None, sender, subject, short_body, brand_hint=brand_hint)

            # Domain-scoped fallback for security/login-alert subjects (e.g. "Security alert: New device login attempt")
            # or ESP preheader-padded shortBody (e.g. SendGrid U+034F runs hiding the entire email body from shortBody).
            should_fetch_full = False
            if has_otp_intent and domain_ok:
                should_fetch_full = True
            elif domain and domain_ok:
                is_recent_for_full = include_expired or (current_time.timestamp() - received_ts) <= max(max_age, 1800)
                if is_recent_for_full and (
                    SECURITY_LOGIN_ALERT_SUBJECT_RE.search(subject)
                    or has_preheader_padding(short_body)
                ):
                    should_fetch_full = True

            if should_fetch_full:
                full_thread = self.fetch_thread(str(pk))
                if full_thread:
                    res_full = extract_otp_from_thread(
                        thread_text=full_thread,
                        domain_filter=domain,
                        rules=config.rules,
                        now=current_time,
                        max_age_seconds=max_age,
                        allow_expired=False,
                        brand_hint=brand_hint,
                    )
                    if res_full:
                        res_full = self._stamp_row_precision(res_full, pk, received_ts, current_time)
                        if (not exclude_codes_set or res_full.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_full.message_id not in exclude_msg_ids_set):
                            return res_full
                    elif include_expired and first_expired_otp is None:
                        res_full_exp = extract_otp_from_thread(
                            thread_text=full_thread,
                            domain_filter=domain,
                            rules=config.rules,
                            now=current_time,
                            max_age_seconds=max_age,
                            allow_expired=True,
                            brand_hint=brand_hint,
                        )
                        if res_full_exp:
                            res_full_exp = self._stamp_row_precision(res_full_exp, pk, received_ts, current_time)
                            if (not exclude_codes_set or res_full_exp.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or res_full_exp.message_id not in exclude_msg_ids_set):
                                first_expired_otp = res_full_exp

        if include_expired and first_expired_otp:
            return first_expired_otp

        return None

    def is_available(self) -> bool:
        """Check if spark CLI or Spark SQLite database or Apple Mail SQLite database is available."""
        if self._find_sqlite_db() is not None:
            return True
        if getattr(config, "apple_mail_enabled", True) and self._find_apple_mail_sqlite_db() is not None:
            return True
        if not shutil.which(self.spark_bin):
            return False
        try:
            res = subprocess.run(
                [self.spark_bin, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return res.returncode == 0
        except Exception:
            return False

    def get_accounts(self, include_apple_mail: bool = False) -> List[str]:
        """List all accounts configured in Spark Desktop, optionally including Apple Mail."""
        accounts = []
        # Fast-path: read directly from Spark SQLite (<2ms) when using default production sqlite_path
        if self.sqlite_path is None:
            accounts = self._get_spark_sqlite_accounts()

        if not accounts:
            try:
                if shutil.which(self.spark_bin):
                    res = subprocess.run(
                        [self.spark_bin, "accounts"],
                        capture_output=True,
                        text=True,
                        timeout=15
                    )
                    if res.returncode == 0:
                        accounts = parse_accounts_output(res.stdout)
            except Exception:
                pass

        if not accounts:
            accounts = self._get_spark_sqlite_accounts()

        if include_apple_mail and getattr(config, "apple_mail_enabled", True):
            apple_db = self._find_apple_mail_sqlite_db()
            if apple_db:
                for a in self._get_apple_mail_accounts(apple_db):
                    if a not in accounts:
                        accounts.append(a)

        return accounts

    def _get_apple_mail_accounts(self, db_path: Path) -> List[str]:
        """Load unique account email addresses from Apple Mail databases."""
        acc_list: List[str] = []
        accounts_sqlite = Path(os.path.expanduser("~/Library/Accounts/Accounts4.sqlite"))
        if accounts_sqlite.is_file() and os.access(accounts_sqlite, os.R_OK):
            try:
                uri = f"file:{accounts_sqlite.resolve()}?mode=ro"
                aconn = sqlite3.connect(uri, uri=True, timeout=2.0)
                try:
                    acur = aconn.cursor()
                    acur.execute("SELECT ZUSERNAME FROM ZACCOUNT WHERE ZUSERNAME IS NOT NULL")
                    for (u,) in acur.fetchall():
                        u_str = (u or "").strip()
                        if "@" in u_str and u_str not in acc_list:
                            acc_list.append(u_str)
                finally:
                    aconn.close()
            except Exception:
                pass

        if not acc_list:
            try:
                uri = f"file:{db_path.resolve()}?mode=ro"
                conn = sqlite3.connect(uri, uri=True, timeout=2.0)
                try:
                    cur = conn.cursor()
                    cur.execute(
                        "SELECT DISTINCT a.address FROM recipients r JOIN addresses a ON r.address = a.ROWID WHERE a.address LIKE '%@%' LIMIT 30"
                    )
                    for (addr,) in cur.fetchall():
                        if addr and addr not in acc_list:
                            acc_list.append(addr)
                finally:
                    conn.close()
            except Exception:
                pass
        return sorted(acc_list)

    def list_recent_emails(
        self,
        page_size: Optional[int] = None,
        folder: Optional[str] = None,
        filter_query: Optional[str] = None
    ) -> List[EmailSummary]:
        """Fetch recent emails from Unified Inbox or a specific folder/account."""
        ps = page_size if page_size is not None else getattr(config, "email_page_size", 35)
        try:
            cmd = [self.spark_bin, "emails", "--page-size", str(ps)]
            if filter_query:
                cmd.extend(["--filter", filter_query])
            if folder:
                cmd.append(folder)

            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15
            )
            if res.returncode != 0:
                return []
            return parse_emails_table_output(res.stdout)
        except Exception:
            return []

    def fetch_thread(self, message_id: str) -> str:
        """Fetch thread details for a specific message ID (preferring sub-2ms local cache.sqlite before CLI IPC)."""
        msg_key = str(message_id)
        if hasattr(self, "_thread_cache") and msg_key in self._thread_cache:
            return self._thread_cache[msg_key]
        out = ""

        # Fast-path: read cached HTML body from Spark's local cache.sqlite (<2ms, exact DB timestamp, zero CLI IPC)
        try:
            html_body = self._get_html_body_from_cache_sqlite(msg_key)
            if html_body:
                db_path = self._find_sqlite_db()
                sender = ""
                recipient = ""
                subject = ""
                dt_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if db_path:
                    try:
                        uri = f"file:{db_path.resolve()}?mode=ro"
                        conn = sqlite3.connect(uri, uri=True, timeout=2.0)
                        try:
                            cur = conn.cursor()
                            cur.execute(
                                "SELECT messageFrom, messageTo, subject, receivedDate FROM messages WHERE pk = ? LIMIT 1;",
                                (int(msg_key),)
                            )
                            row = cur.fetchone()
                            if row:
                                sender = row[0] or ""
                                recipient = row[1] or ""
                                subject = row[2] or ""
                                if row[3]:
                                    dt_str = datetime.fromtimestamp(row[3]).strftime("%Y-%m-%d %H:%M:%S")
                        finally:
                            conn.close()
                    except Exception:
                        pass
                out = f"ID: {msg_key}\nSubject: {subject}\nFrom: {sender}\nTo: {recipient}\nDate: {dt_str}\n\n{html_body}\n"
        except Exception:
            pass

        # Fallback: invoke Spark Desktop CLI IPC when cache.sqlite is unavailable or lacks this message body
        if not out:
            try:
                if shutil.which(self.spark_bin):
                    res = subprocess.run(
                        [self.spark_bin, "thread", msg_key],
                        capture_output=True,
                        text=True,
                        timeout=15
                    )
                    if res.returncode == 0 and res.stdout:
                        out = res.stdout
            except Exception:
                pass

        if out and hasattr(self, "_thread_cache"):
            if len(self._thread_cache) >= 50:
                self._thread_cache.pop(next(iter(self._thread_cache)))
            self._thread_cache[msg_key] = out
        return out

    def _search_emails_for_otp(
        self,
        emails: List[EmailSummary],
        domain: Optional[str],
        max_age: int,
        current_time: datetime,
        preferred_account: Optional[str] = None,
        exclude_codes: Optional[List[str]] = None,
        exclude_message_ids: Optional[List[str]] = None,
        since_time: Optional[float] = None,
        allow_expired: bool = False,
        fallback_expired: bool = False,
        brand_hint: Optional[str] = None,
        strict_account: bool = False,
    ) -> Optional[OTPResult]:
        df_clean = ""
        brand = ""
        root_domain = ""
        domain_tokens: List[str] = []
        hint_tokens = extract_brand_hint_tokens(brand_hint)
        if domain:
            df_clean = clean_domain(domain)
            brand = get_domain_brand(df_clean)
            root_domain = get_root_domain(df_clean)
            domain_tokens = get_domain_tokens(df_clean)

        include_expired = allow_expired or (domain is not None and fallback_expired)

        # If a preferred account is specified, prioritize (or strictly isolate) emails from that account
        preferred_account = sanitize_account_email(preferred_account)
        sorted_emails = emails
        if preferred_account:
            pref = [e for e in emails if recipient_matches_account(e.account, preferred_account)]
            if strict_account:
                sorted_emails = pref
            else:
                others = [e for e in emails if not recipient_matches_account(e.account, preferred_account)]
                sorted_emails = pref + others

        exclude_codes_set = set(str(c).strip().upper() for c in exclude_codes) if exclude_codes else set()
        exclude_msg_ids_set = set(str(m).strip() for m in exclude_message_ids) if exclude_message_ids else set()

        first_expired_otp: Optional[OTPResult] = None

        for email in sorted_emails:
            if exclude_msg_ids_set and str(email.message_id) in exclude_msg_ids_set:
                continue
            # Pre-filter by summary date: if older than cutoff, skip instantly without calling thread fetch.
            # For domain-specific searches, allow a 2x TTL window (min 2 hours) to account for Spark CLI thread
            # summaries where root message timestamp is slightly older than recent reply/code.
            if email.date_str:
                parsed_date = parse_email_date(email.date_str)
                if parsed_date:
                    if since_time is not None and parsed_date.timestamp() < since_time:
                        continue
                    age = (current_time - parsed_date).total_seconds()
                    allowed_cutoff = 86400 if include_expired else (max(max_age * 2, 7200) if domain else max_age)
                    if age > allowed_cutoff:
                        continue

            potential_match = False
            if domain:
                # 1. Check if associated with any known rule
                for rule in config.rules:
                    rule_matches_domain = False
                    if rule.associated_domains:
                        if (re.match(r"^(bwh\d*|bawagon|bandwagon)(\.[a-z]{2,})?$", df_clean) or brand in ("bawagon", "bandwagon")) and any(ad in ("bandwagonhost.com", "64clouds.com", "bwh81.net", "bawagon") for ad in rule.associated_domains):
                            rule_matches_domain = True
                        else:
                            for ad in rule.associated_domains:
                                ad_clean = clean_domain(ad)
                                ad_root = get_root_domain(ad_clean)
                                if (
                                    df_clean == ad_clean
                                    or df_clean.endswith("." + ad_clean)
                                    or ad_clean.endswith("." + df_clean)
                                    or root_domain == ad_root
                                    or (len(brand) >= 3 and brand in ad_clean)
                                    or any(tok == ad_clean or (len(tok) >= 4 and tok in ad_clean) for tok in domain_tokens + hint_tokens)
                                ):
                                    rule_matches_domain = True
                                    break
                    if rule_matches_domain and re.search(rule.sender_pattern, email.sender) and re.search(rule.subject_pattern, email.subject):
                        potential_match = True
                        break

                # 2. Cloudflare Access special case (authenticates arbitrary domains via subject)
                if not potential_match and re.search(r"(?i)cloudflare", email.sender):
                    cf_match = re.search(r"(?i)for\s+([a-zA-Z0-9\.-]+)", email.subject)
                    if cf_match:
                        cf_target = cf_match.group(1).lower().rstrip("….").strip()
                        if cf_target and (cf_target in df_clean or df_clean.startswith(cf_target)):
                            potential_match = True

                # 3. Check if clean domain, brand, subdomain token, or hint token appears in sender or subject
                if not potential_match:
                    sender_lower = email.sender.lower()
                    subject_lower = email.subject.lower()
                    brand_clean = re.sub(r"[^a-z0-9]", "", brand)
                    sender_clean = re.sub(r"[^a-z0-9]", "", sender_lower)
                    subject_clean = re.sub(r"[^a-z0-9]", "", subject_lower)

                    if df_clean in sender_lower or df_clean in subject_lower or root_domain in sender_lower or root_domain in subject_lower:
                        potential_match = True
                    elif len(brand_clean) >= 3 and (brand_clean in sender_clean or brand_clean in subject_clean):
                        potential_match = True
                    elif (re.match(r"^(bwh\d*|bawagon)$", brand) or brand in ("bawagon", "bandwagon")) and any(alias in sender_clean or alias in subject_clean for alias in ("bandwagon", "bawagon", "64clouds", "kiwivm")):
                        potential_match = True
                    elif len(brand) >= 3 and (brand in sender_lower or brand in subject_lower):
                        # Verify no conflicting subdomain
                        conflicting = set(re.findall(r"([a-z0-9\.-]+\." + re.escape(root_domain) + r")", subject_lower))
                        if df_clean in conflicting or not any(cd != df_clean and not cd.startswith("www.") and cd.split(".")[0] not in COMMON_SERVICE_SUBDOMAINS for cd in conflicting):
                            potential_match = True
                    elif any(len(tok) >= 4 and (tok in subject_clean or tok in sender_clean) for tok in domain_tokens + hint_tokens):
                        potential_match = True
            else:
                # No domain filter: any rule or OTP intent matches
                for rule in config.rules:
                    if re.search(rule.sender_pattern, email.sender) or re.search(rule.subject_pattern, email.subject):
                        potential_match = True
                        break
                
                if not potential_match and OTP_INTENT_PATTERN.search(email.subject):
                    potential_match = True

            if not potential_match:
                continue

            thread_text = self.fetch_thread(email.message_id)
            if not thread_text:
                continue

            otp_result = extract_otp_from_thread(
                thread_text=thread_text,
                domain_filter=domain,
                rules=config.rules,
                now=current_time,
                max_age_seconds=max_age,
                allow_expired=False,
                brand_hint=brand_hint,
            )
            if otp_result:
                if (not exclude_codes_set or otp_result.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or otp_result.message_id not in exclude_msg_ids_set):
                    return otp_result
            elif include_expired and first_expired_otp is None:
                otp_exp = extract_otp_from_thread(
                    thread_text=thread_text,
                    domain_filter=domain,
                    rules=config.rules,
                    now=current_time,
                    max_age_seconds=max_age,
                    allow_expired=True,
                    brand_hint=brand_hint,
                )
                if otp_exp:
                    if (not exclude_codes_set or otp_exp.code.strip().upper() not in exclude_codes_set) and (not exclude_msg_ids_set or otp_exp.message_id not in exclude_msg_ids_set):
                        first_expired_otp = otp_exp

        if include_expired and first_expired_otp:
            return first_expired_otp

        return None

    def get_latest_otp(
        self,
        domain: Optional[str] = None,
        max_age_seconds: Optional[int] = None,
        account: Optional[str] = None,
        now: Optional[datetime] = None,
        exclude_codes: Optional[List[str]] = None,
        exclude_message_ids: Optional[List[str]] = None,
        since_time: Optional[float] = None,
        allow_expired: bool = False,
        fallback_expired: bool = False,
        brand_hint: Optional[str] = None,
        strict_account: bool = False,
        **kwargs
    ) -> Optional[OTPResult]:
        """
        Finds the most recent matching OTP email and extracts code.
        Optimized multi-tiered search:
        1. Direct SQLite Fast-Path (<5ms)
        2. Apple Mail Envelope Index Fast-Path (<5ms)
        3. Targeted rule filter query (runs in ~0.2s, immune to inbox noise/overflow)
        4. Unified Inbox listing with preferred account sorting
        5. Specific account folder fallback if explicitly requested
        """
        max_age = max_age_seconds if max_age_seconds is not None else config.max_email_age_seconds
        page_size = getattr(config, "email_page_size", 35)
        current_time = now or kwargs.get("current_time") or datetime.now()
        hint = brand_hint or kwargs.get("hint")
        raw_account = account
        account = sanitize_account_email(account)
        if domain and ("://" in domain or "?" in domain):
            resolved_domain, inferred_hint = resolve_target_domain(domain)
            domain = resolved_domain
            if inferred_hint and inferred_hint.lower() not in (hint or "").lower():
                hint = f"{hint} | {inferred_hint}".strip(" |") if hint else inferred_hint

        if strict_subject_rule(domain, config.rules):
            if (not _exact_mailbox(raw_account, account)
                    or since_time is None or not math.isfinite(since_time) or since_time <= 0):
                return None
            strict_account = True
            allow_expired = fallback_expired = False

        matching_rule = None
        if domain:
            df_clean = clean_domain(domain)
            brand = get_domain_brand(df_clean)
            root_domain = get_root_domain(df_clean)
            domain_tokens = get_domain_tokens(df_clean)
            hint_tokens = extract_brand_hint_tokens(hint)
            for rule in config.rules:
                if rule.associated_domains:
                    if (re.match(r"^(bwh\d*|bawagon|bandwagon)(\.[a-z]{2,})?$", df_clean) or brand in ("bawagon", "bandwagon")) and any(ad in ("bandwagonhost.com", "64clouds.com", "bwh81.net", "bawagon") for ad in rule.associated_domains):
                        matching_rule = rule
                        break
                    for ad in rule.associated_domains:
                        ad_clean = clean_domain(ad)
                        ad_root = get_root_domain(ad_clean)
                        if (
                            df_clean == ad_clean
                            or df_clean.endswith("." + ad_clean)
                            or ad_clean.endswith("." + df_clean)
                            or root_domain == ad_root
                            or (len(brand) >= 3 and brand in ad_clean)
                            or any(tok == ad_clean or (len(tok) >= 4 and tok in ad_clean) for tok in domain_tokens + hint_tokens)
                        ):
                            matching_rule = rule
                            break
                    if matching_rule:
                        break

        # Tier 0: Direct SQLite Fast-Path (<5ms, real-time message stream, immune to thread deduplication)
        sqlite_db = self._find_sqlite_db()
        sqlite_available = sqlite_db is not None
        sqlite_succeeded = False
        if sqlite_available:
            try:
                sqlite_res = self._get_otp_from_sqlite(
                    domain=domain,
                    max_age=max_age,
                    account=account,
                    current_time=current_time,
                    exclude_codes=exclude_codes,
                    exclude_message_ids=exclude_message_ids,
                    since_time=since_time,
                    allow_expired=allow_expired,
                    fallback_expired=fallback_expired,
                    brand_hint=hint,
                    strict_account=strict_account,
                )
                sqlite_succeeded = True
                if sqlite_res:
                    return sqlite_res
            except Exception:
                sqlite_succeeded = False

        # Tier 0b: Apple Mail SQLite Fast-Path (<5ms, checks macOS Mail.app for business domain mailboxes)
        if getattr(config, "apple_mail_enabled", True):
            apple_mail_res = self._get_otp_from_apple_mail(
                domain=domain,
                max_age=max_age,
                account=account,
                current_time=current_time,
                exclude_codes=exclude_codes,
                exclude_message_ids=exclude_message_ids,
                since_time=since_time,
                allow_expired=allow_expired,
                fallback_expired=fallback_expired,
                brand_hint=hint,
                strict_account=strict_account,
            )
            if apple_mail_res:
                return apple_mail_res

        # If Spark SQLite DB is available and was queried without error, skip slow CLI child processes.
        # Spark Desktop synchronizes all accounts directly to SQLite in real time, so Spark CLI will
        # not contain emails missing from SQLite, and running CLI commands introduces 5-15s latency.
        if sqlite_available and sqlite_succeeded:
            return None

        # Tier 1: Targeted rule filter query (runs in ~0.2s, immune to inbox noise/overflow)
        if matching_rule and matching_rule.filter_query:
            filter_emails = self.list_recent_emails(page_size=15, folder=None, filter_query=matching_rule.filter_query)
            if filter_emails:
                res = self._search_emails_for_otp(
                    filter_emails,
                    domain,
                    max_age,
                    current_time,
                    preferred_account=account,
                    exclude_codes=exclude_codes,
                    exclude_message_ids=exclude_message_ids,
                    since_time=since_time,
                    allow_expired=allow_expired,
                    fallback_expired=fallback_expired,
                    brand_hint=hint,
                    strict_account=strict_account,
                )
                if res:
                    return res

        # Tier 2: Unified Inbox (contains all accounts, prioritized by preferred_account)
        unified_emails = self.list_recent_emails(page_size=max(page_size, 40), folder=None)
        if unified_emails:
            res = self._search_emails_for_otp(
                unified_emails,
                domain,
                max_age,
                current_time,
                preferred_account=account,
                exclude_codes=exclude_codes,
                exclude_message_ids=exclude_message_ids,
                since_time=since_time,
                allow_expired=allow_expired,
                fallback_expired=fallback_expired,
                brand_hint=hint,
                strict_account=strict_account,
            )
            if res:
                return res

        # Tier 3: Specific account mailbox fallback
        if account:
            acc_emails = self.list_recent_emails(page_size=page_size, folder=account)
            if acc_emails:
                res = self._search_emails_for_otp(
                    acc_emails,
                    domain,
                    max_age,
                    current_time,
                    preferred_account=account,
                    exclude_codes=exclude_codes,
                    exclude_message_ids=exclude_message_ids,
                    since_time=since_time,
                    allow_expired=allow_expired,
                    fallback_expired=fallback_expired,
                    brand_hint=hint,
                    strict_account=strict_account,
                )
                if res:
                    return res

        return None

    def diagnose_dom_sample(self, sample: Any) -> Dict[str, Any]:
        """
        Evaluate a synthetic DOM input/form sample using the real SSOT JS engine
        (`diagnoseSyntheticSample` in `extension/content.js`) via Node.js.
        Guarantees zero duplicate simulated logic between CLI/HTTP and Chrome Extension.
        """
        import json
        if isinstance(sample, str):
            try:
                sample_obj = json.loads(sample)
            except Exception:
                sample_obj = {"labelText": sample, "placeholder": sample}
        elif isinstance(sample, dict):
            sample_obj = sample
        else:
            sample_obj = {}

        content_js = Path(__file__).resolve().parent.parent / "extension" / "content.js"
        if not content_js.exists():
            return {"error": f"content.js not found at {content_js}"}

        js_runner = r"""
const fs = require("fs");
const vm = require("vm");
const contentPath = process.env.SPARK_CONTENT_JS;
const sampleJson = process.env.SPARK_SAMPLE_JSON;
const code = fs.readFileSync(contentPath, "utf8");
const startMarker = "// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===";
const endMarker = "// === END CORE DOM DETECTION ENGINE (SSOT) ===";
const sIdx = code.indexOf(startMarker);
const eIdx = code.indexOf(endMarker);
const ssot = code.slice(sIdx + startMarker.length, eIdx);
const sample = JSON.parse(sampleJson);
const parsedUrl = sample.url || "";
let host = "";
let path = "";
try {
  if (parsedUrl) {
    const u = new URL(parsedUrl);
    host = u.hostname;
    path = u.pathname;
  }
} catch (e) {}
const ctx = {
  window: {
    location: { hostname: host, pathname: path, href: parsedUrl },
    getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" })
  },
  document: {
    title: sample.title || "",
    body: { innerText: sample.pageText || sample.formText || "" },
    querySelector: () => null,
    querySelectorAll: () => []
  },
  CSS: { escape: (s) => s },
  NodeFilter: { SHOW_ELEMENT: 1 },
  URL: URL
};
vm.createContext(ctx);
vm.runInContext(ssot, ctx);
const res = ctx.diagnoseSyntheticSample(sample);
process.stdout.write(JSON.stringify(res));
"""
        try:
            env = dict(os.environ)
            env["SPARK_CONTENT_JS"] = str(content_js)
            env["SPARK_SAMPLE_JSON"] = json.dumps(sample_obj)
            res = subprocess.run(
                ["node", "-e", js_runner],
                capture_output=True,
                text=True,
                timeout=5,
                env=env,
            )
            if res.returncode == 0 and res.stdout.strip():
                return json.loads(res.stdout.strip())
        except Exception:
            pass
        return {"error": "Failed to evaluate DOM sample"}

    def diagnose(
        self,
        target: str = "",
        account: Optional[str] = None,
        allow_expired: bool = False,
        now: Optional[datetime] = None,
        dom_sample: Optional[Any] = None,
        brand_hint: Optional[str] = None,
        strict_account: bool = False,
        since_time: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Diagnostic-First reconciliation engine.
        Inspects raw candidates from SQLite (or CLI), evaluates rule matches, explains
        account filtering and domain filtering, and outputs an auditable verdict.
        Also evaluates DOM input/context samples against the SSOT DOM detection engine when provided.
        """
        current_time = now or datetime.now()
        raw_account = account
        account = sanitize_account_email(account)
        clean_target = (target or "").strip()
        if clean_target:
            domain, inferred_hint = resolve_target_domain(clean_target)
            if inferred_hint and inferred_hint.lower() not in (brand_hint or "").lower():
                brand_hint = f"{brand_hint} | {inferred_hint}".strip(" |") if brand_hint else inferred_hint
        else:
            domain = None
        strict_site = strict_subject_rule(domain, config.rules)
        # Other providers may use masked hints or glue a label to the address.
        # Validate their normalized shape without using the placeholder for lookups.
        if strict_site:
            valid_account = _exact_mailbox(raw_account, account)
        elif raw_account is not None:
            shape = (account or "").replace("*", "x")
            valid_account = str(raw_account).count("@") == 1 and _exact_mailbox(shape, shape)
        else:
            valid_account = True
        if not valid_account:
            return {
                "query": {"target": domain, "domain": domain, "account": None,
                          "strict_account": True, "allow_expired": False, "since_time": since_time},
                "environment": {}, "dom_sample_diagnosis": None, "since_time": since_time,
                "excluded_by_since_time_count": 0, "excluded_by_since_time_reason": None,
                "candidates": [], "candidates_count": 0, "resolved_otp": None,
                "verdict": "INVALID_ACCOUNT: A full address is required.",
                "recommendation": "Use the address from the current login step.",
            }
        if strict_site:
            strict_account = True
            allow_expired = False
        dom_diag = self.diagnose_dom_sample(dom_sample) if dom_sample is not None else None
        if dom_diag is not None and not clean_target and not account:
            return {
                "query": {
                    "target": "",
                    "domain": None,
                    "account": None,
                    "brand_hint": brand_hint,
                    "allow_expired": allow_expired,
                    "since_time": since_time,
                    "diagnosed_at": current_time.isoformat(),
                },
                "since_time": since_time,
                "excluded_by_since_time_count": 0,
                "excluded_by_since_time_reason": None,
                "environment": {
                    "spark_bin": self.spark_bin,
                },
                "dom_sample_diagnosis": dom_diag,
                "candidates_count": 0,
                "candidates": [],
                "resolved_otp": None,
                "verdict": f"DOM_SAMPLE_EVALUATED: {dom_diag.get('channel')} ({dom_diag.get('rule_id')})",
                "recommendation": dom_diag.get("reason", ""),
            }

        db_path = self._find_sqlite_db()
        cache_path = self._find_cache_sqlite_db()
        accounts = [] if strict_site else self.get_accounts(include_apple_mail=True)

        candidates: List[Dict[str, Any]] = []

        if db_path:
            try:
                uri = f"file:{db_path.resolve()}?mode=ro"
                conn = sqlite3.connect(uri, uri=True, timeout=2.0)
                try:
                    cur = conn.cursor()
                    # Single bounded index-order scan via `messages_index_received_date` (avoids multi-GB
                    # full-table `LIKE '%term%'` scans and temp B-tree sorts while covering recent days of mail).
                    cur.execute(
                        "SELECT pk, accountPk, receivedDate, messageFrom, messageTo, subject, shortBody "
                        "FROM messages ORDER BY receivedDate DESC LIMIT 800;"
                    )
                    scanned_rows = cur.fetchall()
                    recent_rows = scanned_rows[:20]
                    target_rows = []
                    if domain or brand_hint:
                        search_terms = []
                        if domain:
                            search_terms.append(domain.lower())
                            for tok in get_domain_tokens(domain):
                                tok_l = tok.lower()
                                if len(tok_l) >= 4 and tok_l not in search_terms:
                                    search_terms.append(tok_l)
                        for tok in extract_brand_hint_tokens(brand_hint):
                            tok_l = tok.lower()
                            if len(tok_l) >= 4 and tok_l not in search_terms:
                                search_terms.append(tok_l)
                        terms = search_terms[:5]
                        if terms:
                            for r in scanned_rows:
                                haystack = f"{r[5] or ''}\n{r[6] or ''}\n{r[3] or ''}".lower()
                                if any(t in haystack for t in terms):
                                    target_rows.append(r)
                                    if len(target_rows) >= 20:
                                        break

                    seen_pks = set()
                    rows = []
                    for r in target_rows + recent_rows:
                        if r[0] not in seen_pks:
                            seen_pks.add(r[0])
                            rows.append(r)
                    rows.sort(key=lambda r: (r[2] or 0, r[0] or 0), reverse=True)
                    cli_full_fetches = 0
                    max_cli_full_fetches = 2
                    for pk, acc_pk, rec_date, msg_from, msg_to, subj, short_b in rows:
                        msg_from = msg_from or ""
                        msg_to = msg_to or ""
                        subj = subj or ""
                        short_b = short_b or ""
                        if strict_site and (not account or "*" in account
                                            or not recipient_matches_account(msg_to, account)):
                            continue
                        rec_dt = datetime.fromtimestamp(rec_date) if rec_date else current_time
                        age_secs = int((current_time - rec_dt).total_seconds())

                        if age_secs < 60:
                            age_human = f"{age_secs}s ago"
                        elif age_secs < 3600:
                            age_human = f"{age_secs // 60}m {age_secs % 60}s ago"
                        else:
                            age_human = f"{age_secs // 3600}h {(age_secs % 3600) // 60}m ago"

                        account_match = True
                        account_match_reason = "No account filter applied"
                        if account:
                            if recipient_matches_account(msg_to, account):
                                account_match = True
                                account_match_reason = f"Recipient '{msg_to}' matches '{account}'"
                            else:
                                account_match = False
                                account_match_reason = f"Recipient '{msg_to}' does not match '{account}'"

                        matched_rule = None
                        extracted_domain = None
                        for r in config.rules:
                            if re.search(r.sender_pattern, msg_from):
                                sub_m = re.search(r.subject_pattern, subj)
                                if sub_m:
                                    matched_rule = r.name
                                    if r.domain_group and sub_m.lastindex and sub_m.lastindex >= r.domain_group:
                                        extracted_domain = sub_m.group(r.domain_group).strip()
                                    break

                        domain_match = True
                        domain_match_reason = "No target domain requested"
                        strict = strict_subject_rule(domain, config.rules, subj)
                        if strict:
                            domain_match = strict_site is strict and matched_rule == strict.name
                            domain_match_reason = f"Exact site and sender match: {domain_match}"
                        elif domain:
                            if matched_rule:
                                r_obj = next((r for r in config.rules if r.name == matched_rule), None)
                                assoc = r_obj.associated_domains if r_obj else None
                                is_match = domain_matches(domain, extracted_domain, assoc, msg_from, subj, short_b, brand_hint=brand_hint)
                                domain_match = is_match
                                domain_match_reason = f"Rule '{matched_rule}' domain match: {is_match}"
                            else:
                                is_match = domain_matches(domain, None, None, msg_from, subj, short_b, brand_hint=brand_hint)
                                domain_match = is_match
                                domain_match_reason = f"Generic domain match: {is_match}"

                        dt_str = rec_dt.strftime("%Y-%m-%d %H:%M:%S")
                        thread_text = f"ID: {pk}\nSubject: {subj}\nFrom: {msg_from}\nTo: {msg_to}\nDate: {dt_str}\n\n{short_b}\n"
                        diag_max_age = getattr(config, "max_email_age_seconds", 600)
                        full_t = None
                        otp_cand = extract_otp_from_thread(
                            thread_text=thread_text,
                            domain_filter=domain,
                            rules=config.rules,
                            now=current_time,
                            max_age_seconds=diag_max_age,
                            allow_expired=True,
                            brand_hint=brand_hint,
                        )

                        if otp_cand:
                            r_obj = next((r for r in config.rules if r.name == otp_cand.service), None)
                            if r_obj and r_obj.callback_regex and not otp_cand.callback_url:
                                full_t = self.fetch_thread(str(pk))
                                if full_t:
                                    otp_cand_cb = extract_otp_from_thread(
                                        thread_text=full_t,
                                        domain_filter=domain,
                                        rules=config.rules,
                                        now=current_time,
                                        max_age_seconds=diag_max_age,
                                        allow_expired=True,
                                        brand_hint=brand_hint,
                                    )
                                    if otp_cand_cb and otp_cand_cb.callback_url:
                                        otp_cand = otp_cand_cb
                        elif not otp_cand:
                            has_local_intent = bool(
                                matched_rule
                                or OTP_INTENT_PATTERN.search(subj)
                                or OTP_INTENT_PATTERN.search(short_b)
                            )
                            has_preheader = has_preheader_padding(short_b)
                            has_alert = bool(SECURITY_LOGIN_ALERT_SUBJECT_RE.search(subj))
                            # Parity with _get_otp_from_sqlite(): do not fetch full body solely for a
                            # generic_otp subject when the target domain did not match short metadata,
                            # unless ESP preheader padding may be hiding the body/domain.
                            should_fetch_diag_full = (
                                has_preheader
                                or (not domain and (has_local_intent or has_alert))
                                or (bool(domain) and domain_match and (has_local_intent or has_alert))
                            )
                            if should_fetch_diag_full and not strict:
                                has_cached_html = bool(self._get_html_body_from_cache_sqlite(str(pk)))
                                is_recent_for_cli = age_secs <= 86400 or allow_expired
                                if has_cached_html or (is_recent_for_cli and cli_full_fetches < max_cli_full_fetches):
                                    if not has_cached_html:
                                        cli_full_fetches += 1
                                    full_t = self.fetch_thread(str(pk))
                                    if full_t:
                                        otp_cand = extract_otp_from_thread(
                                            thread_text=full_t,
                                            domain_filter=domain,
                                            rules=config.rules,
                                            now=current_time,
                                            max_age_seconds=diag_max_age,
                                            allow_expired=True,
                                            brand_hint=brand_hint,
                                        )

                        if otp_cand:
                            if not matched_rule or matched_rule in ("generic_otp", "universal"):
                                matched_rule = otp_cand.service
                            if domain and not domain_match:
                                domain_match = True
                                domain_match_reason = f"Rule '{matched_rule}' domain match: True"

                        extracted_code = otp_cand.code if otp_cand else None
                        callback_url = otp_cand.callback_url if otp_cand else None
                        is_expired = otp_cand.is_expired if otp_cand else (age_secs > diag_max_age)

                        full_t_intent = bool(
                            full_t and OTP_INTENT_PATTERN.search(_strip_urls_for_code_extraction(_strip_html_body(full_t)))
                        )
                        has_intent = bool(matched_rule or OTP_INTENT_PATTERN.search(subj) or OTP_INTENT_PATTERN.search(short_b) or full_t_intent)
                        if not has_intent:
                            status = "NON_AUTH_EMAIL"
                            failure_reason = "No auth/OTP intent or known provider rule matched"
                        elif domain and not domain_match:
                            status = "DOMAIN_MISMATCH"
                            failure_reason = f"Email is for another service/domain (extracted: {extracted_domain})"
                        elif account and not account_match:
                            status = "ACCOUNT_MISMATCH"
                            failure_reason = account_match_reason
                        elif not extracted_code:
                            status = "NO_CODE_EXTRACTED"
                            failure_reason = "Subject matched rule but code could not be extracted from body"
                        elif is_expired:
                            status = "EXPIRED"
                            failure_reason = f"Code expired ({age_human}, exceeds rule TTL)"
                        else:
                            status = "VALID_ACTIVE"
                            failure_reason = None

                        if has_intent or domain_match or (domain and domain in subj.lower()):
                            candidates.append({
                                "message_id": str(pk),
                                "subject": subj,
                                "sender": msg_from,
                                "recipient": msg_to,
                                "received_at": dt_str,
                                "age_seconds": age_secs,
                                "age_human": age_human,
                                "account_match": account_match,
                                "account_match_reason": account_match_reason,
                                "rule_matched": matched_rule,
                                "domain_match": domain_match,
                                "domain_match_reason": domain_match_reason,
                                "extracted_code": extracted_code,
                                "callback_url": callback_url,
                                "is_expired": is_expired,
                                "excluded_by_since_time": bool(
                                    since_time is not None and rec_date and float(rec_date) < float(since_time)
                                ),
                                "since_time_verdict": (
                                    "excluded_stale"
                                    if (since_time is not None and rec_date and float(rec_date) < float(since_time))
                                    else "eligible"
                                ),
                                "status": status,
                                "failure_reason": failure_reason,
                            })
                finally:
                    conn.close()
            except Exception:
                pass

        resolved_otp = self.get_latest_otp(
            domain=domain,
            account=account,
            allow_expired=allow_expired,
            since_time=since_time,
            now=current_time,
            brand_hint=brand_hint,
            strict_account=strict_account,
        )

        excluded_stale_candidates = [c for c in candidates if c.get("excluded_by_since_time")]
        if resolved_otp:
            matching_cand = next((c for c in candidates if c["message_id"] == resolved_otp.message_id), None)
            if matching_cand and not matching_cand["account_match"]:
                verdict = f"SUCCESS (ACCOUNT FALLBACK): Active code '{resolved_otp.code}' resolved for service '{resolved_otp.service}' via fallback from mailbox '{matching_cand['recipient']}' (requested: '{account}')."
                recommendation = f"Autofill ready to proceed, but consider switching configured account from '{account}' to '{matching_cand['recipient']}' or Unified Inbox."
            else:
                verdict = f"SUCCESS: Active code '{resolved_otp.code}' resolved for service '{resolved_otp.service}' ({resolved_otp.time_remaining_seconds}s left)."
                recommendation = "Autofill ready to proceed."
        elif excluded_stale_candidates:
            since_iso = datetime.fromtimestamp(float(since_time)).isoformat() if since_time else None
            verdict = (
                f"STALE_CANDIDATES_EXCLUDED: {len(excluded_stale_candidates)} candidate email(s) were received "
                f"before the login-attempt lower bound (since_time={since_time} / {since_iso}) and are excluded as stale."
            )
            recommendation = (
                "Wait for (or trigger) a new login code so a fresh email arrives after the login request; "
                "the extension auto-resends at most twice and then asks for manual action."
            )
        elif candidates:
            expired_cands = [c for c in candidates if c["status"] == "EXPIRED"]
            acc_mismatch = [c for c in candidates if c["status"] == "ACCOUNT_MISMATCH"]
            dom_mismatch = [c for c in candidates if c["status"] == "DOMAIN_MISMATCH"]
            if expired_cands:
                verdict = f"NO_ACTIVE_OTP: Found candidate code(s) but expired (latest {expired_cands[0]['age_human']})."
                recommendation = "Trigger a new verification code on the target login page or pass --allow-expired."
            elif acc_mismatch:
                verdict = f"ACCOUNT_FILTER_MISMATCH: Candidates arrived in mailbox '{acc_mismatch[0]['recipient']}', but query requested '{account}'."
                recommendation = f"Check email in account '{acc_mismatch[0]['recipient']}' or switch popup account to 'Unified Inbox'."
            elif dom_mismatch:
                verdict = f"DOMAIN_MISMATCH: Recent verification emails did not match target domain '{domain}'."
                if is_hosted_idp_domain(domain):
                    recommendation = (
                        f"'{domain}' is a hosted auth provider domain; pass the full login URL containing redirect_uri "
                        "or the target application domain instead."
                    )
                else:
                    recommendation = "Verify target site domain or check if provider sends from an unexpected domain."
            else:
                verdict = "NO_ACTIVE_OTP: Candidates inspected but none satisfied all criteria."
                recommendation = "Trigger a new verification code or check email inbox."
        else:
            verdict = "NO_CANDIDATE_EMAILS: No recent verification emails found in local mailbox store."
            recommendation = "Ensure Spark Desktop is running, synchronized, and that the verification email has arrived."

        return {
            "query": {
                "target": domain or "",
                "domain": domain,
                "account": account,
                "strict_account": strict_account,
                "brand_hint": brand_hint,
                "allow_expired": allow_expired,
                "since_time": since_time,
                "diagnosed_at": current_time.isoformat(),
            },
            "environment": {
                "spark_bin": self.spark_bin,
                "spark_cli_available": self.is_available(),
                "sqlite_db": str(db_path) if db_path else None,
                "sqlite_available": bool(db_path),
                "cache_sqlite_db": str(cache_path) if cache_path else None,
                "cache_sqlite_available": bool(cache_path),
                "configured_accounts": accounts,
                "accounts_count": len(accounts),
            },
            "dom_sample_diagnosis": dom_diag,
            "candidates_count": len(candidates),
            "since_time": since_time,
            "excluded_by_since_time_count": len(excluded_stale_candidates),
            "excluded_by_since_time_reason": (
                f"{len(excluded_stale_candidates)} candidate email(s) received before since_time={since_time} "
                f"(excluded as stale; a later 'Send login code' invalidates older codes)"
                if excluded_stale_candidates
                else None
            ),
            "candidates": candidates,
            "resolved_otp": resolved_otp.to_dict() if resolved_otp else None,
            "verdict": verdict,
            "recommendation": recommendation,
        }
