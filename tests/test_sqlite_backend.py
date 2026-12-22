"""
Tests for Spark Desktop SQLite Direct Fast-Path Backend.
Verifies sub-millisecond retrieval, account prioritization, and multi-code handling.
"""
import unittest
import sqlite3
import tempfile
import os
from datetime import datetime, timedelta
from spark_otp.spark_client import SparkClient
from spark_otp.config import config
from tests.fixtures import REAL_SAKURA_INTERNET_EMAIL

def create_mock_spark_sqlite(db_path: str):
    """Create a minimal SQLite schema mimicking Spark Desktop's messages table."""
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE messages (
            pk INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            accountPk INTEGER NOT NULL,
            userPk INTEGER NOT NULL DEFAULT 0,
            messageType INTEGER NOT NULL DEFAULT 0,
            creationDate INTEGER NOT NULL DEFAULT 0,
            receivedDate INTEGER NOT NULL,
            messageFrom TEXT,
            messageTo TEXT,
            subject TEXT,
            shortBody TEXT,
            unseen INTEGER NOT NULL DEFAULT 1,
            inInbox INTEGER NOT NULL DEFAULT 1,
            flags INTEGER NOT NULL DEFAULT 0,
            category INTEGER NOT NULL DEFAULT 2
        )
    """)
    conn.commit()
    conn.close()

def insert_mock_message(db_path: str, pk: int, sender: str, recipient: str, subject: str, short_body: str, received_ts: int):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        INSERT INTO messages (pk, accountPk, receivedDate, messageFrom, messageTo, subject, shortBody)
        VALUES (?, 1, ?, ?, ?, ?, ?)
    """, (pk, received_ts, sender, recipient, subject, short_body))
    conn.commit()
    conn.close()

class TestSparkSqliteBackend(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "messages.sqlite")
        create_mock_spark_sqlite(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_sqlite_fastpath_extraction_bandwagon(self):
        """Verify that SparkClient reads directly from SQLite and extracts 273529."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=721280,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 273529. It is valid for 1 hour. Do NOT share this code with anyone.",
            received_ts=ts_now - 120  # 2 minutes ago
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="bandwagonhost.com", now=now)
        self.assertIsNotNone(otp, "Must extract OTP from SQLite")
        self.assertEqual(otp.code, "273529")
        self.assertEqual(otp.service, "bandwagon_auth")
        self.assertEqual(otp.message_id, "721280")

    def test_sqlite_account_prioritization(self):
        """Verify that when account=alex.turner@example.com is requested, that account's message is prioritized."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        # Email for dev.team received 30 seconds ago (newer)
        insert_mock_message(
            self.db_path,
            pk=721275,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="dev.team@example.com",
            subject="Device verification",
            short_body="Your device verification code: 111222. It is valid for 1 hour.",
            received_ts=ts_now - 30
        )

        # Email for alex.turner received 60 seconds ago
        insert_mock_message(
            self.db_path,
            pk=721280,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 273529. It is valid for 1 hour.",
            received_ts=ts_now - 60
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        # Query specifying alex.turner@example.com
        otp_yang = client.get_latest_otp(domain="bandwagonhost.com", account="alex.turner@example.com", now=now)
        self.assertIsNotNone(otp_yang)
        self.assertEqual(otp_yang.code, "273529", "Must prioritize alex.turner message")

        # Query specifying dev.team@example.com
        otp_fly = client.get_latest_otp(domain="bandwagonhost.com", account="dev.team@example.com", now=now)
        self.assertIsNotNone(otp_fly)
        self.assertEqual(otp_fly.code, "111222", "Must prioritize dev.team message")

    def test_sqlite_account_fallback_when_not_in_requested_account(self):
        """Verify that if account=dev.team@example.com is requested but OTP only arrived in alex.turner, it gracefully returns alex.turner's OTP."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        insert_mock_message(
            self.db_path,
            pk=721280,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 875358. It is valid for 1 hour.",
            received_ts=ts_now - 60
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="bandwagonhost.com", account="dev.team@example.com", now=now)
        self.assertIsNotNone(otp, "Should fallback to check all accounts if requested account has no match")
        self.assertEqual(otp.code, "875358")

    def test_sqlite_expired_otp_rejection(self):
        """Verify that OTP older than TTL is rejected."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        # Bandwagon OTP received 75 minutes ago (TTL is 3600s = 60 minutes)
        insert_mock_message(
            self.db_path,
            pk=721200,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 999888. It is valid for 1 hour.",
            received_ts=ts_now - 4500
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="bandwagonhost.com", now=now)
        self.assertIsNone(otp, "Expired OTP (75 min > 60 min TTL) must be rejected by default")

        # When fallback_expired=True, it gracefully returns the expired code flagged as expired
        otp_fallback = client.get_latest_otp(domain="bandwagonhost.com", now=now, fallback_expired=True)
        self.assertIsNotNone(otp_fallback)
        self.assertEqual(otp_fallback.code, "999888")
        self.assertTrue(otp_fallback.is_expired)
        self.assertEqual(otp_fallback.time_remaining_seconds, 0)

        # When allow_expired=True, it also returns the expired code
        otp_allowed = client.get_latest_otp(domain="bandwagonhost.com", now=now, allow_expired=True)
        self.assertIsNotNone(otp_allowed)
        self.assertEqual(otp_allowed.code, "999888")
        self.assertTrue(otp_allowed.is_expired)

    def test_sqlite_upper_bound_future_rejection(self):
        """Verify that emails received in the future (>30s) relative to 'now' are rejected."""
        now = datetime(2026, 9, 8, 21, 38, 0)
        ts_now = int(now.timestamp())

        # Email arrives 10 minutes in the future relative to 'now'
        insert_mock_message(
            self.db_path,
            pk=721303,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 856968. It is valid for 1 hour.",
            received_ts=ts_now + 600
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="bandwagonhost.com", now=now)
        self.assertIsNone(otp, "Future email must not be returned when evaluating at past time")

    def test_sqlite_recency_aware_fallback(self):
        """Verify that a fresh OTP in alex.turner takes precedence over a 40-minute-old OTP in dev.team."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        # Stale email for dev.team received 40 minutes ago (still within 60 min TTL)
        insert_mock_message(
            self.db_path,
            pk=721200,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="dev.team@example.com",
            subject="Device verification",
            short_body="Your device verification code: 111222. It is valid for 1 hour.",
            received_ts=ts_now - 2400
        )

        # Fresh email for alex.turner received 15 seconds ago
        insert_mock_message(
            self.db_path,
            pk=721280,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 273529. It is valid for 1 hour.",
            received_ts=ts_now - 15
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="bandwagonhost.com", account="dev.team@example.com", now=now)
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "273529", "Fresh OTP from alex.turner must override stale 40-minute-old OTP from dev.team")

    def test_sqlite_real_host_historical_screenshot_codes(self):
        """Verify that Spark SQLite backend extracts historical codes (875358 and 273529)."""
        t_937 = datetime(2026, 9, 8, 21, 37, 30)
        insert_mock_message(
            self.db_path,
            pk=721270,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 875358. It is valid for 1 hour.",
            received_ts=int(t_937.timestamp()) - 25
        )
        t_938 = datetime(2026, 9, 8, 21, 39, 0)
        insert_mock_message(
            self.db_path,
            pk=721280,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="alex.turner@example.com",
            subject="Device verification",
            short_body="Your device verification code: 273529. It is valid for 1 hour.",
            received_ts=int(t_938.timestamp()) - 36
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        otp_937 = client.get_latest_otp(domain="bandwagonhost.com", account="alex.turner@example.com", now=t_937)
        self.assertIsNotNone(otp_937)
        self.assertEqual(otp_937.code, "875358")

        otp_938 = client.get_latest_otp(domain="bandwagonhost.com", account="alex.turner@example.com", now=t_938)
        self.assertIsNotNone(otp_938)
        self.assertEqual(otp_938.code, "273529")

    def test_sqlite_exclude_codes_and_message_ids(self):
        """Verify that exclude_codes and exclude_message_ids bypass rejected codes."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        # Bad code (913626) from 30s ago
        insert_mock_message(
            self.db_path,
            pk=721537,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="dev.team@example.com",
            subject="Device verification",
            short_body="Your device verification code: 913626. It is valid for 1 hour.",
            received_ts=ts_now - 30
        )

        # Older good code (855329) from 90s ago
        insert_mock_message(
            self.db_path,
            pk=721530,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="dev.team@example.com",
            subject="Device verification",
            short_body="Your device verification code: 855329. It is valid for 1 hour.",
            received_ts=ts_now - 90
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        # Without exclusion, newest code 913626 is returned
        otp_default = client.get_latest_otp(domain="bandwagonhost.com", now=now)
        self.assertIsNotNone(otp_default)
        self.assertEqual(otp_default.code, "913626")

        # With exclude_codes=["913626"], 913626 is bypassed and older 855329 is returned
        otp_excluded = client.get_latest_otp(domain="bandwagonhost.com", exclude_codes=["913626"], now=now)
        self.assertIsNotNone(otp_excluded)
        self.assertEqual(otp_excluded.code, "855329")

        # With exclude_message_ids=["721537"], same bypass occurs
        otp_msg_excluded = client.get_latest_otp(domain="bandwagonhost.com", exclude_message_ids=["721537"], now=now)
        self.assertIsNotNone(otp_msg_excluded)
        self.assertEqual(otp_msg_excluded.code, "855329")

        # When all codes are excluded, None is returned
        otp_none = client.get_latest_otp(domain="bandwagonhost.com", exclude_codes=["913626", "855329"], now=now)
        self.assertIsNone(otp_none)

    def test_sqlite_since_time_filter(self):
        """Verify that since_time only returns messages newer than the given timestamp."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        insert_mock_message(
            self.db_path,
            pk=721540,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="dev.team@example.com",
            subject="Device verification",
            short_body="Your device verification code: 334455. It is valid for 1 hour.",
            received_ts=ts_now - 100
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        # since_time is after the message arrival -> returns None
        otp = client.get_latest_otp(domain="bandwagonhost.com", since_time=ts_now - 50, now=now)
        self.assertIsNone(otp)

        # since_time is before the message arrival -> returns 334455
        otp2 = client.get_latest_otp(domain="bandwagonhost.com", since_time=ts_now - 150, now=now)
        self.assertIsNotNone(otp2)
        self.assertEqual(otp2.code, "334455")

    def test_sqlite_truncated_short_body_triggers_fetch_thread(self):
        """Verify that when shortBody is truncated before the OTP (like Sakura CoreData),
        domain_matches triggers fetch_thread and successfully extracts the OTP."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        # Exact truncated shortBody from Sakura Internet CoreData SQLite
        truncated_body = (
            "-------------------------------------------------------- "
            "本メールにお心あたりのない場合は、他の方が誤ってメールアドレスを "
            "入力した可能性がございますので、お見捨ておきください。 "
            "-------------------------------------------------------- "
            "さくらインターネットの会員登録をお申込みいただき、誠にありがとうございます。 "
            "メールアドレスの確認ページで、以下6桁の認証コードを入力してください。 "
        )

        insert_mock_message(
            self.db_path,
            pk=722910,
            sender='さくらインターネット <support@sakura.ad.jp>',
            recipient='user@invalid.test',
            subject='[さくらインターネット]認証コード入力と会員情報登録のお願い',
            short_body=truncated_body,
            received_ts=ts_now - 60
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        # Mock fetch_thread to return the full thread text containing the code
        full_email_text = REAL_SAKURA_INTERNET_EMAIL.format(
            date_str=now.strftime("%Y-%m-%d %H:%M:%S")
        )
        fetch_thread_called = []

        def mock_fetch_thread(msg_id):
            fetch_thread_called.append(msg_id)
            return full_email_text if msg_id == "722910" else ""

        client.fetch_thread = mock_fetch_thread

        otp = client.get_latest_otp(domain="secure.sakura.ad.jp", account="user@invalid.test", now=now)
        self.assertIsNotNone(otp, "Must extract OTP by falling back to fetch_thread when shortBody is truncated")
        self.assertEqual(otp.code, "945521")
        self.assertEqual(otp.service, "sakura_internet")
        self.assertEqual(otp.message_id, "722910")
        self.assertIn("722910", fetch_thread_called, "fetch_thread must be invoked when shortBody is truncated")

    def test_sqlite_sakura_with_full_short_body(self):
        """Verify that when shortBody contains the full text including OTP, it extracts without fetch_thread."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        body_with_code = (
            "さくらインターネットの会員登録をお申込みいただき、誠にありがとうございます。\n"
            "※このコードの有効期限は、本メールが送信されてから30分間です。\n"
            "認証コード：945521\n"
        )
        insert_mock_message(
            self.db_path,
            pk=722911,
            sender='さくらインターネット <support@sakura.ad.jp>',
            recipient='user@invalid.test',
            subject='[さくらインターネット]認証コード入力と会員情報登録のお願い',
            short_body=body_with_code,
            received_ts=ts_now - 60
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetch_thread_called = []
        client.fetch_thread = lambda msg_id: fetch_thread_called.append(msg_id) or ""

        otp = client.get_latest_otp(domain="secure.sakura.ad.jp", account="user@invalid.test", now=now)
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "945521")
        self.assertEqual(otp.service, "sakura_internet")
        self.assertEqual(len(fetch_thread_called), 0, "fetch_thread should not be called if shortBody has code")

    def test_sqlite_unrelated_domain_truncated_short_body_does_not_fetch_thread(self):
        """Adversarial check: Unrelated domain must not trigger fetch_thread for Sakura email."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        truncated_body = "メールアドレスの確認ページで、以下6桁の認証コードを入力してください。"
        insert_mock_message(
            self.db_path,
            pk=722912,
            sender='さくらインターネット <support@sakura.ad.jp>',
            recipient='user@invalid.test',
            subject='[さくらインターネット]認証コード入力と会員情報登録のお願い',
            short_body=truncated_body,
            received_ts=ts_now - 60
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetch_thread_called = []
        client.fetch_thread = lambda msg_id: fetch_thread_called.append(msg_id) or ""

        # Query for an unrelated domain
        otp = client.get_latest_otp(domain="evil-phishing.com", now=now)
        self.assertIsNone(otp)
        self.assertEqual(len(fetch_thread_called), 0, "fetch_thread must NOT be invoked for mismatched domain")

    def test_sqlite_sakura_truncated_short_body_fetches_thread_when_domain_is_none(self):
        """When domain is None, truncated short body with OTP intent must trigger fetch_thread."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        dt_str = now.strftime("%Y-%m-%d %H:%M:%S")

        truncated_body = "メールアドレスの確認ページで、以下6桁の認証コードを入力してください。"
        insert_mock_message(
            self.db_path,
            pk=722913,
            sender='さくらインターネット <support@sakura.ad.jp>',
            recipient='user@invalid.test',
            subject='[さくらインターネット]認証コード入力と会員情報登録のお願い',
            short_body=truncated_body,
            received_ts=ts_now - 60
        )

        full_thread_content = f"""
ID: 722913
Subject: [さくらインターネット]認証コード入力と会員情報登録のお願い
From: さくらインターネット <support@sakura.ad.jp>
To: user@invalid.test
Date: {dt_str}

メールアドレスの確認ページで、以下6桁の認証コードを入力してください。

認証コード：945521
有効期限は、本メールが送信されてから30分間です。
"""
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetch_thread_called = []
        client.fetch_thread = lambda msg_id: fetch_thread_called.append(msg_id) or full_thread_content

        otp = client.get_latest_otp(domain=None, now=now)
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "945521")
        self.assertEqual(fetch_thread_called, ["722913"], "fetch_thread must be invoked when domain is None and OTP intent matches")

    def test_sqlite_non_otp_email_does_not_fetch_thread(self):
        """Adversarial check: Non-OTP emails (e.g. registration complete) must NOT trigger fetch_thread."""
        now = datetime.now()
        ts_now = int(now.timestamp())

        insert_mock_message(
            self.db_path,
            pk=722914,
            sender='さくらインターネット <support@sakura.ad.jp>',
            recipient='user@invalid.test',
            subject='会員登録完了のお知らせ [icc75482]',
            short_body='この度は、さくらインターネットの会員にご登録をいただき、誠にありがとうございます。',
            received_ts=ts_now - 30
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetch_thread_called = []
        client.fetch_thread = lambda msg_id: fetch_thread_called.append(msg_id) or ""

        otp = client.get_latest_otp(domain="secure.sakura.ad.jp", now=now)
        self.assertIsNone(otp)
        self.assertEqual(len(fetch_thread_called), 0, "fetch_thread must NOT be invoked for non-OTP messages")

    def test_sqlite_diagnose_active_match(self):
        """Diagnose correctly identifies and resolves valid active OTP candidates."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=723001,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="user@example.com",
            subject="Device verification",
            short_body="Your verification code is 273529. Valid for 1 hour.",
            received_ts=ts_now - 30
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        diag = client.diagnose(target="bandwagonhost.com", now=now)

        self.assertTrue(diag["environment"]["sqlite_available"])
        self.assertGreaterEqual(diag["candidates_count"], 1)
        cand = diag["candidates"][0]
        self.assertEqual(cand["message_id"], "723001")
        self.assertEqual(cand["status"], "VALID_ACTIVE")
        self.assertEqual(cand["extracted_code"], "273529")
        self.assertEqual(cand["rule_matched"], "bandwagon_auth")
        self.assertTrue(cand["domain_match"])
        self.assertTrue(diag["verdict"].startswith("SUCCESS"))
        self.assertIsNotNone(diag["resolved_otp"])
        self.assertEqual(diag["resolved_otp"]["code"], "273529")

    def test_sqlite_diagnose_expired_explanation(self):
        """Diagnose explains expired OTP candidates and provides actionable recommendations."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=723002,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="user@example.com",
            subject="Device verification",
            short_body="Your verification code is 273529. Valid for 1 hour.",
            received_ts=ts_now - 5000  # > 1 hour
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        diag = client.diagnose(target="bandwagonhost.com", now=now)

        self.assertGreaterEqual(diag["candidates_count"], 1)
        cand = diag["candidates"][0]
        self.assertEqual(cand["status"], "EXPIRED")
        self.assertTrue(cand["is_expired"])
        self.assertIsNone(diag["resolved_otp"])
        self.assertTrue(diag["verdict"].startswith("NO_ACTIVE_OTP"))
        self.assertIn("--allow-expired", diag["recommendation"])

    def test_sqlite_diagnose_account_mismatch(self):
        """Diagnose explains account filter mismatch and indicates when resolved via fallback."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=723003,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="user_alpha@example.com",
            subject="Device verification",
            short_body="Your verification code is 273529. Valid for 1 hour.",
            received_ts=ts_now - 30
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        diag = client.diagnose(target="bandwagonhost.com", account="user_beta@example.com", now=now)

        self.assertGreaterEqual(diag["candidates_count"], 1)
        cand = diag["candidates"][0]
        self.assertEqual(cand["status"], "ACCOUNT_MISMATCH")
        self.assertFalse(cand["account_match"])
        self.assertIsNotNone(diag["resolved_otp"])
        self.assertEqual(diag["resolved_otp"]["code"], "273529")
        self.assertTrue(diag["verdict"].startswith("SUCCESS (ACCOUNT FALLBACK)"))

    def test_sqlite_diagnose_account_mismatch_without_resolution(self):
        """Diagnose outputs ACCOUNT_FILTER_MISMATCH verdict when candidate is expired and not resolved."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        # Candidate is expired, allow_expired=False, so resolved_otp will be None
        insert_mock_message(
            self.db_path,
            pk=723005,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="user_alpha@example.com",
            subject="Device verification",
            short_body="Your verification code is 273529. Valid for 1 hour.",
            received_ts=ts_now - 4000
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        diag = client.diagnose(target="bandwagonhost.com", account="user_beta@example.com", allow_expired=False, now=now)

        self.assertGreaterEqual(diag["candidates_count"], 1)
        self.assertIsNone(diag["resolved_otp"])
        # Both expired and account mismatch occurred
        self.assertIn(diag["verdict"].split(":")[0], ["NO_ACTIVE_OTP", "ACCOUNT_FILTER_MISMATCH"])

    def test_sqlite_diagnose_domain_mismatch(self):
        """Diagnose explains domain filter rejection when emails belong to different service."""
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=723004,
            sender="Bandwagon Host <noreply@64clouds.com>",
            recipient="user@example.com",
            subject="Device verification",
            short_body="Your verification code is 273529. Valid for 1 hour.",
            received_ts=ts_now - 30
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        diag = client.diagnose(target="stripe.com", now=now)

        self.assertGreaterEqual(diag["candidates_count"], 1)
        cand = diag["candidates"][0]
        self.assertEqual(cand["status"], "DOMAIN_MISMATCH")
        self.assertFalse(cand["domain_match"])
        self.assertIsNone(diag["resolved_otp"])

    def test_sqlite_self_hosted_subdomain_phonetic_and_multiline_code(self):
        """
        Verify SQLite search and diagnose resolve self-hosted subdomain (multika.example.com)
        when the email sender is a relay domain (notification@relay.example.org) and the subject/sender
        uses phonetic brand spelling ('Multica') with a multiline standalone code block.
        """
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=736525,
            sender="Multica <notification@relay.example.org>",
            recipient="alex.turner@example.com",
            subject="[Multica] Verification Code",
            short_body="Multica\n\nYour verification code\n\n291240\n\nThis code expires in 10 minutes.",
            received_ts=ts_now - 45
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="multika.example.com", now=now)
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "291240")
        self.assertEqual(otp.service, "multica_auth")

        diag = client.diagnose(target="multika.example.com", brand_hint="Sign in to Multica", now=now)
        self.assertIsNotNone(diag["resolved_otp"])
        self.assertEqual(diag["resolved_otp"]["code"], "291240")
        self.assertTrue(diag["verdict"].startswith("SUCCESS"))

    def test_sqlite_strict_account_prevents_cross_mailbox_hijack(self):
        """
        When strict_account=True (e.g. browser detected exact recipient on page),
        an OTP sent to another mailbox must NEVER hijack the requested account.
        """
        now = datetime.now()
        ts_now = int(now.timestamp())
        insert_mock_message(
            self.db_path,
            pk=738674,
            sender="Cloudflare <noreply@notify.cloudflare.com>",
            recipient="alice@example.com",
            subject="Cloudflare Access login code for status.xomoair.com",
            short_body="Your login code: 056957 Your Cloudflare Access code 056957",
            received_ts=ts_now - 30,
        )
        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")

        # Strict mode for bob@example.com must return None while waiting for bob's own code
        strict_res = client.get_latest_otp(
            domain="status.xomoair.com",
            account="bob@example.com",
            strict_account=True,
            now=now,
        )
        self.assertIsNone(strict_res, "strict_account=True must not return another mailbox's OTP")

        # Legacy non-strict mode still permits fallback
        fallback_res = client.get_latest_otp(
            domain="status.xomoair.com",
            account="bob@example.com",
            strict_account=False,
            now=now,
        )
        self.assertIsNotNone(fallback_res)
        self.assertEqual(fallback_res.code, "056957")

    def test_sqlite_preheader_padded_security_alert_and_cache_fastpath(self):
        """
        Emails whose shortBody is filled with invisible preheader spacers (U+034F) and whose subject is
        'Security alert: New device or new location login attempt' must trigger full-body fetch via
        sibling cache.sqlite (<2ms fast-path) and extract lowercase hex codes with accurate second precision.
        """
        now = datetime(2026, 11, 27, 9, 10, 0)
        ts_msg = int(datetime(2026, 11, 27, 9, 5, 47).timestamp())
        padded_short = "An attempt to access your Spaceship account was made from a new device or a new location" + (" \u034f" * 80)

        insert_mock_message(
            self.db_path,
            pk=742786,
            sender="Spaceship <alert@spaceship.com>",
            recipient="Alex <user@example.com>",
            subject="Security alert: New device or new location login attempt",
            short_body=padded_short,
            received_ts=ts_msg,
        )

        # Populate sibling cache.sqlite with raw HTML body
        cache_path = os.path.join(os.path.dirname(self.db_path), "cache.sqlite")
        cconn = sqlite3.connect(cache_path)
        cconn.execute("CREATE TABLE messageBodyHtml (messagePk INTEGER PRIMARY KEY, data BLOB)")
        html_body = (
            "<html><body>"
            "<div style='display:none'>An attempt to access your Spaceship account" + ("&#847; " * 40) + "</div>"
            "<p>Simply copy and paste the temporary authentication code into the verification form on the Spaceship website.</p>"
            "<div>62c2fe</div>"
            "<p>The code will expire in thirty minutes after the request was made.</p>"
            "</body></html>"
        ).encode("utf-8")
        cconn.execute("INSERT INTO messageBodyHtml (messagePk, data) VALUES (742786, ?)", (html_body,))
        cconn.commit()
        cconn.close()

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        otp = client.get_latest_otp(domain="spaceship.com", now=now)
        self.assertIsNotNone(otp, "Must extract 62c2fe from cache.sqlite HTML when shortBody is U+034F preheader-padded")
        self.assertEqual(otp.code, "62c2fe")
        self.assertEqual(otp.service, "spaceship_auth")
        self.assertIn("09:05:47", otp.received_at)
        self.assertFalse(otp.is_expired)

        # Same-second since_time boundary (received_ts == since_time) must be accepted; since_time + 1 excluded
        otp_same_sec = client.get_latest_otp(domain="spaceship.com", since_time=ts_msg, now=now)
        self.assertIsNotNone(otp_same_sec, "Email arriving in the exact same integer second as since_time must be accepted")
        self.assertEqual(otp_same_sec.code, "62c2fe")
        otp_after = client.get_latest_otp(domain="spaceship.com", since_time=ts_msg + 1, now=now)
        self.assertIsNone(otp_after, "Email older than since_time must remain excluded")

    def test_sqlite_generic_provider_preheader_padding_and_diagnose_expiry_accuracy(self):
        """
        Unknown providers using U+034F preheader padding + security-alert subject must trigger full-body
        fetch only for matching domain, and diagnose() must accurately mark 10-hour-old universal OTPs as EXPIRED.
        """
        now = datetime(2026, 11, 27, 9, 10, 0)
        ts_recent = int((now - timedelta(seconds=60)).timestamp())
        ts_old = int((now - timedelta(hours=10)).timestamp())
        padded = "New sign-in detected for your AcmeCloud account" + (" \u034f" * 40)

        insert_mock_message(
            self.db_path,
            pk=749001,
            sender="AcmeCloud <alert@acme-cloud.net>",
            recipient="user@example.com",
            subject="Security alert: New device login attempt",
            short_body=padded,
            received_ts=ts_recent,
        )
        insert_mock_message(
            self.db_path,
            pk=749002,
            sender="AcmeCloud <alert@acme-cloud.net>",
            recipient="user@example.com",
            subject="Security alert: New device login attempt",
            short_body=padded,
            received_ts=ts_old,
        )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetched = []

        def mock_fetch(msg_id):
            fetched.append(msg_id)
            ts = ts_recent if msg_id == "749001" else ts_old
            code = "9b4e21" if msg_id == "749001" else "4d7a10"
            dt_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
            return (
                f"ID: {msg_id}\nSubject: Security alert: New device login attempt\n"
                "From: AcmeCloud <alert@acme-cloud.net>\nTo: user@example.com\n"
                f"Date: {dt_str}\n\n"
                "Simply copy and paste the temporary authentication code into the verification form.\n\n"
                f"{code}\n\n"
                "The code will expire in ten minutes.\n"
            )

        client.fetch_thread = mock_fetch

        # Unrelated domain must NOT fetch full body
        self.assertIsNone(client.get_latest_otp(domain="unrelated.example.org", now=now))
        self.assertEqual(fetched, [], "Unrelated domain must not fetch full body for preheader-padded email")

        # Matching domain extracts universal standalone hex OTP
        otp = client.get_latest_otp(domain="acme-cloud.net", now=now)
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "9b4e21")
        self.assertEqual(otp.service, "universal_otp")

        # diagnose() must accurately mark the 10-hour-old candidate as EXPIRED (not VALID_ACTIVE via 30-day TTL bug)
        diag = client.diagnose(target="acme-cloud.net", allow_expired=True, now=now)
        old_cand = next((c for c in diag["candidates"] if c["message_id"] == "749002"), None)
        self.assertIsNotNone(old_cand)
        self.assertEqual(old_cand["extracted_code"], "4d7a10")
        self.assertTrue(old_cand["is_expired"], "10-hour-old universal OTP must be flagged is_expired=True in diagnose()")
        self.assertEqual(old_cand["status"], "EXPIRED")

    def test_sqlite_fiverr_shortbody_masked_strict_and_diagnose_bounded_fetches(self):
        """
        Fiverr single-line shortBody must extract directly without calling fetch_thread(),
        support strict masked-account filtering (`1**********@g****.c**`), and diagnose()
        must NOT invoke CLI fetch_thread() on historical non-OTP Fiverr emails (bounded CLI fetches).
        """
        now = datetime(2026, 11, 30, 9, 57, 30)
        ts_active = (now - timedelta(seconds=39)).timestamp()

        insert_mock_message(
            self.db_path,
            pk=743653,
            sender="Fiverr <noreply@e.fiverr.com>",
            recipient="123xxxxxxh@gmail.com",
            subject="Here's Your Fiverr Verification Code",
            short_body=(
                "Use This Code To Log In Hi sampleuser, You’ve just requested to access your "
                "Fiverr account from a new device. Use this code to log in: 221440 Device Chrome 156"
            ),
            received_ts=ts_active,
        )
        # Seed 8 historical non-OTP Fiverr emails + 3 old login alerts (>24h ago)
        for i in range(8):
            insert_mock_message(
                self.db_path,
                pk=730000 + i,
                sender="Fiverr <noreply@e.fiverr.com>",
                recipient="123xxxxxxh@gmail.com",
                subject=f"You’ve got new messages from Freelancer {i}",
                short_body=f"Hi sampleuser, Freelancer {i} messaged you regarding your Fiverr order.",
                received_ts=(now - timedelta(days=5 + i)).timestamp(),
            )
        for i in range(3):
            insert_mock_message(
                self.db_path,
                pk=731000 + i,
                sender="Fiverr <noreply@e.fiverr.com>",
                recipient="123xxxxxxh@gmail.com",
                subject="New login on your Fiverr account",
                short_body="Are You Trying To Log In From a New Device? Device Chrome 156.",
                received_ts=(now - timedelta(days=10 + i)).timestamp(),
            )

        client = SparkClient(sqlite_path=self.db_path, spark_bin="/usr/bin/false")
        fetched = []
        client.fetch_thread = lambda mid: (fetched.append(mid) or "")

        # 1. Direct shortBody resolution with strict masked account — zero fetch_thread calls!
        otp = client.get_latest_otp(
            domain="fiverr.com",
            account="1**********@g****.c**",
            strict_account=True,
            now=now,
        )
        self.assertIsNotNone(otp)
        self.assertEqual(otp.code, "221440")
        self.assertEqual(otp.service, "fiverr_auth")
        self.assertEqual(fetched, [], "Fiverr shortBody must resolve directly without fetch_thread()")

        # 2. Strict mismatched masked account must be rejected
        otp_wrong = client.get_latest_otp(
            domain="fiverr.com",
            account="2**********@g****.c**",
            strict_account=True,
            now=now,
        )
        self.assertIsNone(otp_wrong)

        # 3. diagnose() must match masked account AND make 0 fetch_thread calls for old non-OTP / >24h alerts
        diag = client.diagnose(
            target="fiverr.com",
            account="1**********@g****.c**",
            strict_account=True,
            now=now,
        )
        self.assertEqual(fetched, [], "diagnose() must skip CLI fetch_thread on old non-OTP/non-recent emails")
        self.assertIsNotNone(diag["resolved_otp"])
        self.assertEqual(diag["resolved_otp"]["code"], "221440")
        cand = next((c for c in diag["candidates"] if c["message_id"] == "743653"), None)
        self.assertIsNotNone(cand)
        self.assertTrue(cand["account_match"])
        self.assertEqual(cand["status"], "VALID_ACTIVE")

        # 4. Even with allow_expired=True and many alert emails, uncached CLI fetches stay capped at <= 2
        diag_exp = client.diagnose(
            target="fiverr.com",
            allow_expired=True,
            now=now,
        )
        self.assertLessEqual(len(fetched), 2, f"Uncached CLI fetches in diagnose() must be capped at 2, got {fetched}")

        # 5. Guardrail: diagnose() must NEVER run unbounded SQL `LIKE` scans across messages.sqlite
        executed_sql = []
        orig_connect = sqlite3.connect

        def traced_connect(*args, **kwargs):
            conn = orig_connect(*args, **kwargs)
            conn.set_trace_callback(executed_sql.append)
            return conn

        from unittest.mock import patch
        with patch("spark_otp.spark_client.sqlite3.connect", side_effect=traced_connect):
            client.diagnose(
                target="fiverr.com",
                account="1**********@g****.c**",
                strict_account=True,
                now=now,
            )
        like_queries = [q for q in executed_sql if "LIKE" in q.upper()]
        self.assertEqual(like_queries, [], f"diagnose() must not execute full-table LIKE scans: {like_queries}")

    def test_hosted_idp_diagnose_parity_with_get_latest_otp(self):
        """
        Bare hosted-IdP diagnose() must never mark an unrelated email VALID_ACTIVE when
        get_latest_otp() returns None, and full Auth0 redirect_uri URLs must resolve cleanly.
        """
        import sqlite3
        import tempfile
        from datetime import datetime
        from pathlib import Path
        from spark_otp.spark_client import SparkClient

        now = datetime(2026, 12, 22, 18, 0, 0)
        ts = int(now.timestamp()) - 90
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "messages.sqlite"
            cache_path = Path(td) / "cache.sqlite"
            conn = sqlite3.connect(str(db_path))
            conn.execute(
                "CREATE TABLE messages (pk INTEGER PRIMARY KEY, accountPk INTEGER, receivedDate REAL, "
                "messageFrom TEXT, messageTo TEXT, subject TEXT, shortBody TEXT, unseen INTEGER)"
            )
            conn.execute(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    8001, 1, ts,
                    "ExampleApp <hello@example.org>",
                    "alex.turner@example.com",
                    "Your ExampleApp Login Code",
                    "Your login code is: 303063 Thanks! ExampleApp",
                    1,
                ),
            )
            conn.commit()
            conn.close()

            cconn = sqlite3.connect(str(cache_path))
            cconn.execute("CREATE TABLE messageBodyHtml (messagePk INTEGER PRIMARY KEY, data BLOB)")
            cconn.execute(
                "INSERT INTO messageBodyHtml (messagePk, data) VALUES (?, ?)",
                (
                    8001,
                    (
                        "<style>@font-face{src:url(https://cdn.auth0.com/fonts/f.eot)}</style>"
                        "<p>Your login code is: <b>303063</b></p>"
                    ).encode("utf-8"),
                ),
            )
            cconn.commit()
            cconn.close()

            client = SparkClient(
                spark_bin="/usr/bin/false",
                sqlite_path=str(db_path),
                apple_mail_path="disabled",
            )

            # Bare hosted-IdP host: get_latest_otp() is None AND diagnose() agrees (DOMAIN_MISMATCH)
            self.assertIsNone(client.get_latest_otp(domain="tenant.us.auth0.com", account="alex.turner@example.com", now=now))
            diag_bare = client.diagnose(target="tenant.us.auth0.com", account="alex.turner@example.com", allow_expired=True, now=now)
            self.assertIsNone(diag_bare["resolved_otp"])
            self.assertEqual(diag_bare["candidates"][0]["status"], "DOMAIN_MISMATCH")
            self.assertIn("redirect_uri", diag_bare["recommendation"])

            # Full Auth0 login URL with redirect_uri: both resolve 303063 for app.example.org
            full_url = (
                "https://tenant.us.auth0.com/login?state=abc"
                "&redirect_uri=https%3A%2F%2Fapp.example.org%2Fauth%2Fsigned-in%2F"
            )
            otp = client.get_latest_otp(domain=full_url, account="alex.turner@example.com", now=now)
            self.assertIsNotNone(otp)
            self.assertEqual(otp.code, "303063")
            diag_full = client.diagnose(target=full_url, account="alex.turner@example.com", allow_expired=True, now=now)
            self.assertIsNotNone(diag_full["resolved_otp"])
            self.assertEqual(diag_full["resolved_otp"]["code"], "303063")
            self.assertEqual(diag_full["query"]["domain"], "app.example.org")
            self.assertEqual(diag_full["candidates"][0]["status"], "VALID_ACTIVE")

if __name__ == "__main__":
    unittest.main()

