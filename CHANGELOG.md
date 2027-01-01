# Changelog - Spark OTP Autofill

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.7.6] - 2027-01-01

### Fixed
- Recognize ten-digit temporary Mobbin login codes, including leading zeros, only with the exact login subject, sender domain, matching site, account and request time. Keep unrelated long numbers out of the generic matcher.
- Wait for a usable field during page transitions. Ignore hidden and ambiguous inputs, preserve the original request time on verification, and avoid filling the same code again on refresh.
- Share the acceptance check between the extension and the userscript. Verify the write before showing success, preserve existing input and remember completed message IDs across reloads even with auto-submit disabled.
- Reject malformed strict-site accounts before opening a mailbox. Keep URLs, account details, code fragments, file paths and exception text out of telemetry. Report the running package version in the local OpenAPI document.

## [1.7.5] - 2026-12-22

### Fixed & Hardened
- **Auth0 Lock v11 `vcode` Detection, Hosted IdP `redirect_uri` Resolution, Visibility/Overlay & BFCache Hardening (`extension/content.js`, `extension/background.js`, `extension/styles.css`, `extension/popup/popup.js`, `extension/types/contracts.d.ts`, `userscript/spark-otp.user.js`, `spark_otp/extractor.py`, `spark_otp/spark_client.py`, `spark_otp/server.py`, `scripts/e2e_extension_smoke.py`)**:
  - Detected Auth0 Lock v11 passwordless email `vcode` inputs (`name="vcode"`, `.auth0-lock-input-code`, `placeholder="your code"`, Step 1 `.auth0-lock-widget` email card, `.auth0-lock-alternative-link` resend control, and `.auth0-global-message-error` / `Wrong email or verification code.`), while guarding `"Did not get the code?"` from tripping `detectPageError()` and blocking Auth0 Lock SMS `vcode` prompts (`An SMS with the code has been sent to ...`) via Gate C3 (`sms_only_context`).
  - Resolved top-level hosted OAuth/IdP login pages (`tenant.us.auth0.com`, Clerk, Cognito, Okta, etc.) to their public `redirect_uri` / `document.referrer` target domain (`app.example.org`) across both frontend (`detectTargetDomain()` / `detectTargetDomainInfo()`) and backend (`resolve_target_domain()`), exposing `domain_source` in `diagnosePageDom()` and Popup Inspector; updated Popup candidate lookup (`diag.candidates`) and account forwarding.
  - Aligned `diagnose()` full-body fetch gating with `_get_otp_from_sqlite()`, stripped `<style>`/`<script>` blocks before `domain_matches()` so CDN font URLs cannot cross-match tenants, excluded generic hosted-IdP provider labels from brand matching, and added an actionable `redirect_uri` recommendation for bare hosted-IdP queries.
  - Fixed `MutationObserver` missing Auth0 Lock inline `style="visibility: hidden;"` entrance transitions by observing `attributes: true` (`style`, `class`, `hidden`, `aria-hidden`) with a 150ms throttle and pill-node guard.
  - Raised `#spark-otp-pill-container` (extension + userscript) `z-index` from `999999` to `2147483647` so Auth0 Lock's `z-index: 1000000` overlay no longer buries or blocks clicks on the pill.
  - Cleaned up BFCache port disconnects (`pagehide`/`pageshow`, `chrome.runtime.lastError` reads, safe `postMessage`), raised `SparkOTPHTTPServer` `request_queue_size = 64` for 30-way concurrent load, and updated `scripts/e2e_extension_smoke.py` to probe healthy Chromium binaries and attach `Network.enable` to the MV3 service worker relay via browser-level `Target.setAutoAttach`.
  - Added positive and adversarial tests across `tests/test_dom_detection.py`, `tests/test_stream_relay.py`, `tests/test_extractor.py`, and `tests/test_sqlite_backend.py` using RFC 2606 fixtures (**258 passed**, `e2e_extension_smoke.py` PASS in `6.6s`, live Ego Lite screenshot & daemon telemetry verified).
- **macOS TCC Non-Blocking Guard & Daemon Health/Recovery (`spark_otp/spark_client.py`, `spark_otp/server.py`, `scripts/manage_daemon.sh`)**:
  - Added silent `TCC.db` Full Disk Access preflight (`_has_silent_full_disk_access()`, `_is_macos_tcc_protected_path()`) so LaunchAgent background daemons without FDA skip probing `~/Library/Mail`, `~/Library/Containers/`, and `~/Library/Group Containers/` instead of blocking `os.access()` inside macOS `UserNotificationCenter` TCC modals (`SPARK_OTP_SKIP_TCC_GUARD=1` escape hatch).
  - Updated `OTPRequestHandler.handle_health()` in `spark_otp/server.py` to serialize the JSON payload before emitting HTTP `200` headers, preventing half-open `0`-byte responses.
  - Added `--max-time 3` to all `curl` health probes in `scripts/manage_daemon.sh`, stale port-`9428` listener cleanup before `start`, and automatic `LaunchAgent` unload + `nohup` background daemon fallback when macOS `launchd` hits `EINTR` (`Interrupted system call` on `./` TCC) during unattended runs; added `test_tcc_guard_skips_macos_mail_dir_without_fda` in `tests/test_apple_mail_fastpath.py`.

## [1.7.4] - 2026-11-27

### Added
- **Spaceship Email 2FA Rule & Universal Standalone Alphanumeric/Hex OTP Extraction (`spark_otp/config.py`, `spark_otp/extractor.py`)**:
  - Added dedicated `spaceship_auth` rule (`spaceship.com` sender rule, 30-minute TTL) handling both `Security alert: New device or new location login attempt` and `Important action required: Please verify account` emails with 6-character lowercase hex OTP codes (e.g. `62c2fe`, `c16fae`, `723204`, including rare all-hex-letter codes).
  - Added universal standalone mixed alphanumeric/hex OTP line extraction (`_extract_standalone_alnum_otp()`) gated by explicit OTP prompt / expiry cues on adjacent lines and non-auth label guards (username, order, version, timestamp rejection).
  - Extended `detect_ttl()` to parse spelled-out English durations (`thirty minutes`, `fifteen minutes`, `one hour`, `an hour`, optional `in`/`after`).

### Fixed
- **SendGrid / Tracking URL Noise Poisoning (`spark_otp/extractor.py`)**:
  - Stripped markdown link destinations (`[label](https://...)` -> `label`), bare HTTP(S) URLs, and invisible email preheader spacer chars (`U+034F`, `U+00AD`, `U+2007`, `U+200B`–`U+200D`, `U+FEFF`, `U+2060`) prior to universal OTP intent/code matching (`_strip_urls_for_code_extraction()`), and added enclosing URL-token rejection on every candidate match.
  - Enforced word boundaries (`\b2fa\b`, `\bmfa\b`, `\botp\b`) and mandatory keyword-to-code separators so SendGrid click URLs containing `-2FA...` / `-2Fa...` / `-2BV-2F4-` can never hijack OTP extraction.
- **Preheader-Padded `shortBody` Full-Body Fetch, `cache.sqlite` Fast-Path, Same-Second `since_time` Parity & `diagnose()` Accuracy (`spark_otp/spark_client.py`)**:
  - Updated `_get_otp_from_sqlite()` to trigger full-body fetch for recent domain-matched emails with security/login-alert subjects (`SECURITY_LOGIN_ALERT_SUBJECT_RE`) or ESP invisible preheader padding (`has_preheader_padding()`).
  - Reordered `fetch_thread()` to read local Spark `cache.sqlite` (`messageBodyHtml`) first (<2ms, exact DB timestamp, zero Spark CLI IPC latency) before falling back to `spark thread`.
  - Aligned `since_time` boundary across SQLite, Apple Mail, and CLI search from `<=` to `<` (matching SQL `>=` and `diagnose()` `<`) so fresh codes arriving in the same integer second as `loginRequestAt` are never dropped.
  - Fixed `diagnose()` passing `max_age_seconds=86400*30` (which masked 10-hour-old universal OTPs as `VALID_ACTIVE` / `is_expired=False`), added `messageFrom LIKE ?` to SQL target search, and included fetched full-body intent in status classification.
- **Spaceship `/zh/auth/secondFactor/` DOM, Concurrency & Resend/Error Hardening (`extension/content.js`, `userscript/spark-otp.user.js`)**:
  - Added href-less `a:not([href])` fallback in `findResendControl()`, expanded Chinese invalid/expired code error matching in `detectPageError()` with a static resend/help-question guard (`isStaticResendOrHelpHint`, preventing normal prompts like `您的验证码已过期或您没有收到？ 重新发送验证码` or `Code expired or didn't receive it?` from falsely tripping error rejection), added `second[-_ ]?factor` affinity/form context (strictly behind Priority Gates A–D so TOTP stays blocked), respected `aria-disabled="true"` in `triggerSubmit()`, and prevented in-flight `EventSource`/`pollOnce` responses carrying the already-filled `activeCode` from clobbering the green success pill with a false `rejected` banner when no page error exists.

### Tests
- Added positive & adversarial suites in `tests/test_extractor.py`, `tests/test_sqlite_backend.py`, and `tests/test_dom_detection.py` (`test_spaceship_second_factor_zh_detection_hex_fill_resend_and_totp_guard`); verified **241/241 pytest**, `scripts/sync_engine.py --check`, `scripts/e2e_extension_smoke.py`, and live Spaceship `/api/otp` + `/api/diagnose` + browser autofill E2E.

## [1.7.3] - 2026-11-26

### Added
- **Pure Uppercase Alphabetic OTP Extraction (`spark_otp/extractor.py`, `spark_otp/config.py`)**: Added deterministic extraction for 6–8 uppercase ASCII alphabetic verification codes (`extract_pure_alpha_otp_code()`) running strictly after all digit-bearing and hyphenated patterns so numeric codes keep priority. Supports explicit assignment, multiline prompts, leading-code formats, and standalone lines sandwiched by OTP/expiry cues, guarded by strict anti-false-positive filters (explicit OTP intent nouns, promo/coupon/tracking prefix rejection, curated English/calendar/UI stopword list, dynamic sender/brand/mixed-case echo filtering, URL/HTML boundary checks, and adjacent ALL-CAPS heading/button rejection). Added HTML `<style>`/`<script>`/tag stripping (`_strip_html_body()`) for clean extraction from cached HTML email tables.

### Fixed
- **DOM-Glued Email Sanitization — Client & Server Defense-in-Depth (`extension/content.js`, `userscript/spark-otp.user.js`, `spark_otp/extractor.py`, `spark_otp/server.py`, `spark_otp/spark_client.py`)**:
  - Updated `findEmailOnPage()` to read block/inline boundary-aware text (`getNodeReadableText()`) and scan shortest-matching containers first, preventing sibling DOM labels (e.g. a trailing `"Verification"`, `".Enter"`, or non-ASCII suffix concatenated onto `user@example.com`) from corrupting the extracted TLD.
  - Hardened `sanitizeEmail()` / `buildApiQuery()` on the client and added `sanitize_account_email()` + boundary-aware `recipient_matches_account()` across `/api/otp`, `/api/stream`, `/api/diagnose`, and `SparkClient` so CamelCase, ALL-CAPS, lowercase, dot-glued, digit, or CJK trailing suffixes are stripped cleanly while preserving valid ccTLDs and multi-word TLDs (`.co.uk`, `.company`, `.network`, `.solutions`, `.codes`).
- **Segmented & Alphanumeric Input Fill + Resend/Refresh Race-Guard Hardening (`extension/content.js`, `userscript/spark-otp.user.js`)**:
  - Hardened multi-box segmented OTP filling (`fillAndSubmit()`, `setInputValue()`, `setInputValueWithReactSupport()`) with `skipPaste` to avoid redundant per-box `paste` events clobbering React segmented inputs after a full-code paste; made submission/rejection dedup case-insensitive for alphabetic codes; added `6-character`/`6-letter`/`alphanumeric` detection cues and multi-box return for Priority 5 label matching.
  - Wired manual Resend clicks (`onCaptured`) to clear stale `activeCode`, refresh the pill timestamp, and restart active SSE/polling streams immediately; captured passwordless Step-1 email submission buttons (excluding OAuth/SSO buttons); added `.text-destructive` / `<label>` error detection; stopped active listening on `pollOnce()` hit; and wired the userscript `#spark-user-race-poll` Refresh button to trigger live polling.

### Tests
- Added two-sided positive and adversarial suites in `tests/test_extractor.py`, `tests/test_server.py`, `tests/test_spark_client.py`, `tests/test_adversarial.py`, and `tests/test_dom_detection.py` (`TestGluedEmailAndPureAlphaOtp`) using virtualized RFC 2606 fixtures (**235 passed**); verified 100% extension/userscript SSOT parity (`scripts/sync_engine.py --check`), unpacked Chromium packaging gate (`tests/test_extension_packaging.py`), and real-browser smoke E2E (`scripts/e2e_extension_smoke.py`).

## [2026-11-22] - 2026-11-22

### Fixed
- **Production telemetry isolation & 5 MB rotation (`spark_otp/telemetry.py`, `tests/conftest.py`)**: Isolated `pytest` runs from production `~/.spark_otp/telemetry.jsonl` via `SPARK_OTP_LOG_PATH` / temp path redirection (eliminating 22.2% synthetic test noise in production metrics) and added atomic 5 MB file rotation (retaining the latest 5,000 entries); verified with 227/227 tests passing and 0 lines appended to production telemetry (`234a5d6`).

## [2026-11-21] - 2026-11-21

### Fixed
- **Unpacked Chrome/Ego extension reload crash on root `__pycache__` (`DISABLE_RELOAD`)**: Because the repo root hosts `manifest.json` for live unpacked browser installations (`eoocpjcgdmnilcdpcaobcogaeiiebgad`), any top-level `__pycache__` directory breaks Chromium's `UnpackedInstaller::CheckForIllegalFilenames` (`Filenames starting with "_" are reserved for use by the system`), flipping the extension to disabled.
- **Bytecode suppression across all Python entrypoints**: Enforced `-B` / `PYTHONDONTWRITEBYTECODE=1` / `sys.dont_write_bytecode = True` in `cli.py`, `scripts/manage_daemon.sh`, `scripts/e2e_extension_smoke.py`, `scripts/sync_engine.py`, `tests/conftest.py`, `package.json`, and `use-spark/scripts/get_otp.py`; scoped `pyproject.toml` `norecursedirs`.
- **Rung-3 packaging & E2E gates**: Added `tests/test_extension_packaging.py` (enforces Chromium leading-`_` filename check on both repo root and `extension/`, manifest version/asset parity, and bytecode suppression contract) and added the same Chromium unpacked filename preflight to `scripts/e2e_extension_smoke.py` (closing the blind spot where `--load-extension` passed even when `chrome://extensions` reload failed).

## [2026-11-16] - 2026-11-16

### Maintenance
- Virtualize test fixture emails/domains and make received_at precision test time-independent (`7b6b0e5`)

## [1.7.2] - 2026-11-13

### Fixed
- **D1 (HIGH for helper UX) — email-step pill could stay missing for the whole first paint on the dual-IdP Cloudflare Access page**: `handleEmailStep()` painted `email_ready` only *after* `await resolvePreferredEmail()`, and that path can fall through to `/api/accounts` through the extension service-worker proxy with no timeout. A cold service worker measured up to **26s** for that round-trip in one Ego Lite profile, so the page showed no email target hint, no Send Code shortcut and never started OTP listening at the usual check moment. The pill now renders **synchronously** on the email step using only local hints (`defaultEmail` / `selectedAccount` / remembered `spark_otp_last_email_<domain>` / `resolvedAutoEmail`); when the hint is still unknown it shows the existing non-email-specific "Passwordless email login detected — enter email or click Send Code" state. The daemon-only email lookup is now a bounded (`EMAIL_RESOLVE_TIMEOUT_MS = 2500`) async hydration step that re-renders the hint only while the pill is still current, and its failures are caught (no unhandled rejection). `autoEmail` auto-fill and OTP-listening behavior are unchanged.
- `daemonFetchJson()` gained an optional hard timeout so a half-open `chrome.runtime.sendMessage` channel or a stalled `fetch` can no longer block a caller forever; calls without a timeout keep the old behavior.

### Tests
- New `TestEmailStepPillFailSafe` node-vm harness in `tests/test_dom_detection.py`: dual-IdP-like Access DOM (Google `js-idp` button + inline `#email` / `#totp-form`) detects the email input; `email_ready` paints immediately even when `/api/accounts` never resolves; the hint hydrates once it does; a known hint never calls the daemon; `autoEmail` fill/fill-after-hydrate paths stay green; and the `checkPage` dispatch enters no email branch at all on Google-button-only DOM (no email input, no OTP input).
- `python3 -m pytest tests/ -q` green; `python3 scripts/sync_engine.py --check` green (SSOT untouched); extension/userscript parity maintained.

## [1.7.1] - 2026-11-13

### Fixed
- **F-OTP-2 (HIGH) — `received_at` loses seconds on the `fetch_thread()` fallback, wrongly excluding fresh codes**: The race guard compares `received_at` against the login-request lower bound, but the full-thread fallback text carries a minute-granular `Date:` line, so an OTPResult built from it reported `received_at` truncated to `:00` (real: 20:19:36 → returned 20:19:00). A fresh code received later in the bound's own minute could therefore be classified stale and never submitted. Fix: the database row is now the timing SSOT — `SparkClient._stamp_row_precision()` overwrites `received_at` (`datetime.fromtimestamp(row_received_ts)`), `expires_at` (received_at + TTL), `message_id` and `time_remaining_seconds` on every OTPResult branch of the SQLite and Apple Mail fast paths (short-body hit, expired variants, and all `fetch_thread` full-thread fallbacks). Regression: `tests/test_received_at_precision.py` (proven red on the pre-fix code, then green), covering client + `/api/otp`.
- **Defensive 5s stale tolerance (never minute-level)**: `isCodeRejected()` rule 0 and `recordRaceCandidate()` now classify as stale only when `received_at < since_time - 5s` (`RACE_STALE_TOLERANCE_MS`), exposed as `stale_tolerance_ms` in the race-guard report and popup. This absorbs small timestamp granularity without re-opening the 36s stale-code race.
- **F-OTP-1 (LOW/MED) — auto-resend no longer over-claims**: When the page bounces back to the email step, `attemptAutoResend()` now fills the email (from `findEmailOnPage() → spark_otp_last_email_<domain> → configured account/default email`) and dispatches input/change before the programmatic click; with no email available it does not click at all and shows `manual_required` (`email_unknown`). The pill wording changed from "auto re-sent a new login code" to "requested a new login code", and a one-shot 45s confirmation window downgrades to `manual_required` (`resend_unconfirmed`) when no fresh eligible code arrives — never clicking twice. The race-guard report and popup now expose `resend: {count, last_resend_at, last_resend_result, confirm_window...}` (`requested` / `email_filled` / `email_unknown` / `unconfirmed`), synced in `extension/types/contracts.d.ts`. Regression: `TestResendHonesty` (18 race-guard tests total).

### Tests
- `tests/test_received_at_precision.py` (3): short-body hit, `fetch_thread` minute-granular fallback, and `/api/otp` all keep `:56` seconds from the DB row.
- `tests/test_race_guard.py` (18): previous 14 + 5s stale-tolerance + resend-honesty (email fill → exactly one guarded click; no email → 0 clicks + `email_unknown`; 45s window → `resend_unconfirmed` with no second click; confirmed path stays non-manual; extension/userscript parity).
- `scripts/e2e_extension_smoke.py` and `pytest tests/ -q` re-run green.

## [1.7.0] - 2026-11-13

### Added
- **Race Guard — First-Query Time Lower Bound (`loginRequestAt`)**: The first `/api/otp` and `/api/stream` query now always carries `since_time`, derived as `max(loginRequestAt, lastResendAt, pageLoadAt - 300s)` instead of only being added after a failure. Captures the exact login-request instant from (1) the `autoEmail` auto-fill submit path, (2) document-capture clicks on `Send login code / Resend / Continue with email / 发送验证码 / 重新发送`, form submits and email-input `Enter`, and (3) the email-step → OTP-step DOM transition as a fallback; if the assistant is injected on the code page with no record, it degrades to the conservative `pageLoadAt - 300s` bound. New per-domain session state: `loginRequestAt`, `loginRequestSource`, `lastResendAt`, `resendCount`, `resendForFailedAt`, `lastResendReason`, `lastFailedReason` (extends the existing `spark_otp_auth_<domain>` state, backward compatible).
- **Bounded Auto-Resend After Rejection**: When `detectPageError()` confirms a real auth rejection (`__cf_access_message=unauthorized` / "That account does not have access." / incorrect-code banners) and a resend control exists, the extension/userscript clicks it once, records `lastResendAt`/`resendCount`, and restarts listening with the click instant as the new lower bound. Hard limits: `>= 20s` cooldown, at most `2` auto-resends per page session, one resend per distinct failure timestamp, no resend when no control exists — then it stops and shows "manual action required". Dangerous buttons (`Sign out`, `Delete`, `Cancel`, `返回`, ...) and the pill's own buttons are never matched.
- **Race Guard UI**: Four new floating-pill states — `race_guarded`, `resend_sent`, `waiting_new_code`, `manual_required` — with full English/Chinese i18n via the existing `t()` system.
- **Popup "Login Attempt / Race Guard" Inspector Block**: Shows target domain, email, `loginRequestAt` (+ source), effective `since_time` bound (+ source), candidate codes with `message_id` + `received_at` + verdict (`accepted` / `excluded_stale` / `rejected`), auto-resend count/limit and last failure reason. Fed by `race_guard` in the existing `SPARK_OTP_DIAGNOSE_PAGE` report; `extension/types/contracts.d.ts` now ships `RaceGuardReport`, `RaceGuardCandidate` and `PageDiagnosisReport`.
- **Diagnostic-First `since_time`**: `/api/diagnose?since_time=` now reports `since_time`, `excluded_by_since_time_count` and an explanatory `excluded_by_since_time_reason`, marks each candidate with `excluded_by_since_time` / `since_time_verdict`, and never resolves a code received before the bound. `spark-otp diagnose --since-time <epoch>` prints the same summary; OpenAPI contract updated.

### Fixed
- **Cloudflare Access stale-code race**: A stale code requested before the current login attempt (e.g. `19:48`'s `262007` submitted at `19:59:39` after the `19:59` re-send) can no longer be picked up by a first query; it is excluded as `excluded_stale` and the UI waits for the fresh email instead of submitting it.
- `isCodeRejected()` gained an explicit race-guard rule 0 (candidate older than the login-attempt bound) that runs before the blacklist/`lastFailedAt` rules.
- **Programmatic auto-resend click no longer resets the auto-resend budget**: the document-capture login-request listener now ignores the code-driven `.click()` on the resend control via a synchronous `runProgrammaticClick()` guard, so `resendCount` / `resendForFailedAt` / the 20s cooldown survive the auto-resend — the two-resend hard cap and one-resend-per-failure rule can no longer be bypassed by the programmatic click bubbling back through capture. A genuine user click still registers a new login request and resets the budget (intended). Regression tests: `TestProgrammaticResendClickGuard` in `tests/test_race_guard.py`.

### Tests
- `tests/test_race_guard.py`: 12 new conformance tests via the existing Node vm harness (first query bound, stale exclusion, resend forward-bound, cooldown/cap/one-per-failure, no-control manual escalation, dangerous-button filtering, pill/i18n parity, popup/type contracts, diagnose-engine stale counting).
- `tests/test_contracts.py`: `/api/diagnose` `since_time` parameter + echo/excluded-count contract.
- `extension/content.js` ↔ `userscript/spark-otp.user.js` SSOT parity enforced by `python3 scripts/sync_engine.py --check`.
- `scripts/e2e_extension_smoke.py`: one-command real-browser smoke E2E (Chrome for Testing + unpacked extension from repo root + mock Cloudflare login page) asserting the first `/api/stream` query carries `since_time == floor(loginRequestAt/1000)` and the pill renders `race_guarded`; SKIPs when no Chromium build is available. Usage: `python3 scripts/e2e_extension_smoke.py --chrome-bin <path>`.

## [2026-11-13] - 2026-11-13

### Fixes
- Prioritize ~/.local/bin and /usr/local/bin in PATH over Homebrew python3.15 (`1ad7e68`)

### Maintenance
- Auto-sanitize privacy files and local paths (`f4b0c42`)

## [1.6.3] - 2026-11-07

### Fixed
- **Unconditional Phone / SMS Login & Verification Disqualification (`sms_only_blocked`)**:
  - **Enclosing Login Panel Ancestor Climbing & Sibling Phone Input Detection (`sms_only_companion_field`)**: Fixed DOM scope resolution in `isDisqualifiedInput(el)` (`extension/content.js` & `userscript/spark-otp.user.js`) so single-input row wrappers (e.g. `label.auth-code` inside `div.login-container > div.right` on Xiaohongshu `xiaohongshu.com`) climb up local panel ancestors (before `BODY`/`MAIN`) and inspect sibling `<input>` / `<select>` attributes (`placeholder`, `aria-label`, `autocomplete="tel"`, `name`, `id`, `type="tel"`). Generic verification inputs (`placeholder="输入验证码"`) paired with a companion phone number input (`+86 输入手机号`) are now deterministically disqualified as `sms_only_companion_field`.
  - **Unconditional Priority Gate C Enforcement**: Removed the `emailOnlyMode` bypass from Priority Gate C, `isExplicitOtpMarker`, `targetedSelectors`, `hasVerificationAffinity`, and `popup.js` fallback because Spark Mail Desktop and Apple Mail have zero phone SMS capability.
  - **Targeted Switcher Stripping & Strict `hasExplicitEmailContext` Recipient Validation**: Fixed `rawScope` switcher stripping so primary headings/buttons (`手机号登录`, `获取短信验证码`) are never stripped, and tightened `hasExplicitEmailContext` so masked phone number prompts (`已向 138****5678 发送验证码`, `We sent a 6-digit verification code to +1 ***-***-4829`) are never misclassified as email contexts.
  - **Graphic Captcha Disqualification & Detached Synthetic Sample Isolation**: Added Chinese graphic/math captcha terms (`图形验证码`, `图片验证码`, `字符验证码`, `算术验证码`) to Priority Gate D (`promo_or_search_field`) and isolated `diagnoseSyntheticSample()` (`isSyntheticSample: true`) from live `document.body` inputs.

## [1.6.2] - 2026-11-06

### Added
- **SiteGround Authentication Code Provider Rule & 24-Hour TTL Support (`siteground_auth`)**:
  - Added `siteground_auth` rule in `spark_otp/config.py` covering `siteground.com`, `login.siteground.com`, `my.siteground.com`, and `tools.siteground.com` with `default_ttl_seconds=86400` (24 hours).
  - Enhanced `generic_otp` in `spark_otp/config.py` and `extract_universal_otp()` in `spark_otp/extractor.py` to support `"authentication code"`, `"confirmation code"`, and multiline `"Use the code below to authenticate/verify:\n\n648551"` body blocks.

### Fixed
- **DOM Detection for Unattributed Inputs Wrapped in `"Authentication code"` Labels (SiteGround `/code-authentication`)**:
  - Expanded Priority 5 label matching (`findOtpInputs`), `isExplicitOtpMarker` (`isDisqualifiedInput`), `hasVerificationAffinity`, `targetedSelectors`, and Priority 6 dedicated auth form/route matching in `extension/content.js` (synced to `userscript/spark-otp.user.js`) to match `auth(?:entication)?` and `confirm(?:ation)?` alongside `verification|security|login|device|email`, as well as `/code-authentication` routes and `.sg-field-label` / `[data-e2e*="field-label"]` wrappers.
  - Added `"Enter the authentication code you have received"` to `hasExplicitEmailContext` so received-code prompts are never misclassified as Authenticator App (TOTP) prompts.
- **Singular `"expire in X hours/minutes"` TTL Parsing**:
  - Fixed `EXP_PATTERNS` in `spark_otp/extractor.py` (`expires?` instead of `expires`) so emails stating `"will expire in 24 hours"` or `"expire in 15 minutes"` accurately resolve their explicit TTL instead of falling back to 600s.
- **Parent/Child Subdomain Conflict False-Positive in `domain_matches`**:
  - Fixed `non_infra_conflicts` in `spark_otp/extractor.py` so parent/child domain pairs (e.g. `login.acmehost.example.org` vs `acmehost.example.org`) are recognized as the same tenant hierarchy rather than conflicting sibling tenants.
- **Synthetic Sample Diagnostic Parity (`diagnoseSyntheticSample`)**:
  - Updated `diagnoseSyntheticSample()` in `extension/content.js` and `userscript/spark-otp.user.js` so inputs without any positive OTP selector or label affinity return `qualified: false, rule_id: "not_matched_by_selectors"`, matching `diagnosePageDom()` live inspection behavior 100%.

## [1.6.1] - 2026-11-04

### Added
- **Self-Hosted Subdomain, Phonetic Brand Alias & Page Brand Hint Reconciliation**:
  - Enhanced `spark_otp/extractor.py` (`get_domain_tokens`, `_expand_phonetic_brand_variants`, `extract_brand_hint_tokens`, `domain_matches`) and `spark_otp/spark_client.py` to reconcile self-hosted services on custom subdomains (e.g. `multika.<domain>`) when verification emails are sent from third-party SMTP relay domains (`notification@...`) or use phonetic C/K brand spelling (`Multica` vs `multika`).
  - Added `--hint` / `?hint=` support across `spark-otp get`, `spark-otp diagnose`, `/api/otp`, `/api/stream`, and `/api/diagnose`, plus `detectPageBrandHint()` in the DOM SSOT engine.
  - Added `multica_auth` provider rule and multiline standalone verification code extraction (`Your verification code\n\n291240`) in `spark_otp/config.py` and `spark_otp/extractor.py`.
- **Passwordless Email-OTP Login Step 1 Detection & SPA Client-Side Redirect Support**:
  - Upgraded `findEmailInput()` and `diagnosePageDom()` in `extension/content.js` (synced to `userscript/spark-otp.user.js`) to detect passwordless Email-OTP login screens (e.g. `"Sign in to Multica / Enter your email to get a login code"`) while strictly ignoring standard email+password forms.
  - Upgraded `checkPage()` and its `MutationObserver` to handle Next.js / SPA client-side redirects (e.g. `/issues` -> `/login`) and Step 1 (email input) -> Step 2 (OTP input) transitions automatically, resolving the primary Spark mailbox account when `defaultEmail` is not manually configured.
- **Popup UI Observability — Live Backend Email & Domain Reconciliation**:
  - Fixed message payload mismatch between `content.js` (`report`/`result`) and `popup.js` (`diagnosis`).
  - Added live **Mailbox Reconciliation** inside the Popup Page Detection Inspector (`/api/diagnose?target=...&hint=...&allow_expired=true`) with a 1-click **Fill on Page** button (`SPARK_OTP_FILL_CODE`).

## [2026-11-01] - 2026-11-01

### Maintenance
- Use generic sender display name in fixture (`8fd1879`)

## [1.6.0] - 2026-10-31

### Added
- **UI Observability & Diagnostic-First Popup Controls ("能读、能试、能调")**:
  - **Page Detection Inspector ("能读")**: Live DOM inspection panel in `extension/popup/popup.html` & `popup.js` querying the active tab (`SPARK_OTP_DIAGNOSE_PAGE`) to display the detected channel (`email_otp`, `card_payment_blocked`, `authenticator_app_blocked`, `sms_only_blocked`, `site_disabled`, or `none`), active rule ID, and rejection/acceptance reason.
  - **Rule & Input Diagnostic Tester ("能试")**: Interactive sandbox in the Extension Popup (`SPARK_OTP_TEST_SAMPLE`), CLI (`spark-otp diagnose --dom-sample '<json>'`), and HTTP daemon (`GET /api/diagnose?dom_sample=<json>`) executing the authoritative SSOT `diagnoseSyntheticSample()` / `diagnoseDomInput()` engine with 1-click presets (`Card CVV`, `Authenticator App`, `SMS Code`, `Email OTP`).
  - **Strict Email-Only Mode & Custom Blocked Field Keywords ("能调")**: Added `emailOnlyMode` (default `true`) toggle, `customBlockedTerms` keyword chip list, and 1-click `Block Current Site` button synced via `chrome.storage.sync`.

### Fixed
- **Credit/Debit Card Checkout & Authenticator App False-Positive Suppression**:
  - Implemented **Priority Gate A (Card & Payment Disqualification)** before any `maxlength="1"` or `autocomplete="one-time-code"` check: blocks `cc-*` autocomplete attributes, `cvv`/`cvc`/`csc`/`card security code` fields, 3-digit CVV inputs, payment gateway iframes (`payment.www.linkedin.com`, `/self-serve-checkout/`, Stripe, Adyen, Braintree, etc.), and forms containing sibling card number / expiration date fields (`Security code*` on LinkedIn Checkout).
  - Implemented **Priority Gate B (Authenticator App / TOTP / Passkey Disqualification)**: blocks Google Authenticator, Microsoft Authenticator, Authy, 1Password, Bitwarden, Passkey, WebAuthn, YubiKey, recovery codes, and TOTP prompts (even when inputs use `autocomplete="one-time-code"`, `data-input-otp="true"`, or 6-box `maxlength="1"` segmented inputs), while stripping secondary switcher button text (e.g., `"Use authenticator app instead"`) so genuine Email OTP pages with alternative-method links still work seamlessly.
  - Implemented **Priority Gate C (Strict Email-Only Mode)**: blocks SMS-only / phone-only verification fields when `emailOnlyMode` is enabled.
  - Added SPA `MutationObserver` self-healing in `checkPage()` to immediately hide the floating pill and stop background SSE/polling if an OTP input disappears or transitions into a disqualified card/TOTP step.

## [1.5.3] - 2026-10-18

### Fixed
- **Root Manifest & Userscript Version Synchronization**:
  - Aligned repository root `manifest.json` from stale `1.3.7` to `1.5.3` and standardized extension display name to `Spark OTP Autofill`, resolving version divergence when loading repository root into Chrome developer mode.
  - Aligned `userscript/spark-otp.user.js` metadata `@version` to `1.5.3`.
  - Updated `README.md` test metrics badge to reflect full passing suite (182 tests).
  - Validated end-to-end DOM floating pill injection, live ticking timer, and daemon bridge connectivity in headless browser automation via ego-browser.

## [1.5.2] - 2026-10-17

### Fixed
- **Extension Content Script Syntax Error (`Uncaught SyntaxError: Unexpected token ')'`)**:
  - Closed unescaped brace on `renderPill()` in `extension/content.js` (line 1654), resolving closure encapsulation collision that prevented `startListening()` and `init()` from executing on web pages and triggered Chrome developer extension syntax crash.
  - Verified with AST static syntax analysis (`node --check`) and full 178 unit tests passing.

## [1.5.1] - 2026-10-16

### Added
- **LisaHost Rule**: Added `lisahost_auth` rule for LisaHost password reset link extraction and OTP handling.

### Fixed
- **Open-Source Privacy Compliance**: Virtualized private estate domain references and test emails with RFC 2606 reserved domains across CLI documentation and test suites.

## [1.5.0] - 2026-10-07

### Added
- **Diagnostic-First Reconciliation Tool (`spark-otp diagnose` and `/api/diagnose`)**:
  - Implemented `diagnose()` method on `SparkClient` to inspect raw candidates from local Spark stores (`messages.sqlite` and `cache.sqlite`), evaluate provider rules and domain/account filters, and output actionable verdicts and recommendations.
  - Added CLI subcommand `spark-otp diagnose <target>` supporting `--account`, `--allow-expired`, and `--json` formatting.
  - Added REST endpoint `GET /api/diagnose` registered in `spark_otp/contracts.py` OpenAPI 3.0 specification with timing telemetry.
  - Added comprehensive test coverage in `tests/test_cli.py`, `tests/test_server.py`, `tests/test_contracts.py`, and `tests/test_sqlite_backend.py`.
- **Spark Direct-Read SQLite Fallback Parity**:
  - Implemented `_get_spark_sqlite_accounts()` to query `messages.sqlite` (`accounts` table `additionalInfo` JSON) directly when Spark CLI fails or is unavailable.
  - Implemented `_get_html_body_from_cache_sqlite()` to extract raw HTML message bodies from `cache.sqlite` (`messageBodyHtml` table BLOBs).
  - Added thread synthesis and HTML extraction fallback in `fetch_thread()` when CLI is inaccessible.

### Fixed
- **Cloudflare Access Input Detection (Affinity & False-Positive Disqualification)**:
  - Fixed `hasVerificationAffinity(el)` in DOM engine which failed to inspect `className` or call `isUnambiguousVerificationInput(el)`, causing generic selectors (`input#code`, `input[name="code"]`) on Cloudflare Access to be dropped by `findOtpInputs()`.
  - Added `input[class*="CodeInput" i]` and `input[class*="code-input" i]` to targeted selectors.
  - Fixed regex word boundary bug in `kycPatterns` (`\bein\b` and `\bssn\b`) where `ein` matched `CodeInput` (c-o-d-ein-p-u-t) on Cloudflare Access login pages.
  - Added `isUnambiguousVerificationInput` check inside `isExplicitOtpMarker` to prioritize explicit OTP markers before evaluating negative KYC patterns.
- **SSOT Synchronization Boundary Expansion**:
  - Expanded SSOT boundary (`// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===`) to encapsulate `detectTargetDomain()`, storage helpers, auth state persistence, error detection, failure tracking, and API query builder, preventing ghost logic drift between `extension/content.js` and `userscript/spark-otp.user.js`.
  - Fixed `detectTargetDomain()` regex matching path tokens (e.g. `/cdn-cgi/access/login/abcdef123` returning `abcdef123`) by requiring a domain dot and adding active DOM/title sniffing for the protected application domain.
- **Extractor Domain Matching & Tenant Subdomain Resolution**:
  - Fixed `domain_matches` short-circuit in `spark_otp/extractor.py:261` where `extracted_domain` (e.g. `app.example.com`) caused visiting tenant domain (`tenant.cloudflareaccess.com`) to immediately return `False`, degrading to `generic_otp` and dropping the magic link `callback_url`. Now falls back to `associated_domains` (`cloudflareaccess.com`).
- **Global CLI Availability Invariant (`~/.local/bin/spark-otp`)**:
  - Added standalone executable wrapper `bin/spark-otp` and created symlink in `~/.local/bin/spark-otp` ensuring zero "command not found" errors when executed from `$HOME` or any working directory.
  - Added `--target` (`-t`) alias to `spark-otp diagnose` subparser.
- **Zero-Hardcoding & Real Account Configuration**:
  - Eliminated hardcoded placeholder `alex.turner@example.com` across `popup.html`, `popup.js`, and `content.js`.
  - Set default email to empty string, allowing the user's configured Spark accounts or target page context to drive account selection.
- **Popup UI Freeze & Dynamic Refresh**:
  - Added self-healing short-polling retry loop to `fetchLatestOtp` in `extension/popup/popup.js` when no code is immediately present.
  - Added click-to-refresh handler on the latest OTP card (`#latest-card`) with defensive `style` existence checks.
  - Wired `spark_sqlite_available` awareness into popup status indicator.
- **Cloudflare Access HTML Magic Link & Rule Extraction**:
  - Updated `cloudflare_access` rule `callback_regex` in `spark_otp/config.py` to match both markdown links and raw HTML `href` URLs.
  - Added `html.unescape()` in `spark_otp/extractor.py` to clean HTML entities in callback URLs.

## [2026-10-04] - 2026-10-04

### Fixes
- Virtualize test emails to RFC mock domains (`5755fab`)

### Documentation
- Add .env.example and mark OpenAPI contract mock annotations (`8338132`)

### Maintenance
- Align mock account fixture with client deduplication contract (`9fe2446`)

## [1.4.2] - 2026-09-13

### Fixed
- **SQLite Connection & File Descriptor Leak Prevention**:
  - Replaced unclosed `with sqlite3.connect(...) as conn:` blocks with explicit `try: ... finally: conn.close()` across `_get_otp_from_sqlite`, `_get_otp_from_apple_mail`, and `_get_apple_mail_accounts` in `spark_otp/spark_client.py`. Prevents accumulating dozens of open file descriptors and persistent WAL read locks during high-frequency polling.
- **Redundant Secondary Query Elimination**:
  - Removed obsolete secondary fallback block in `handle_otp` (`spark_otp/server.py`) where a second query with `allow_expired=True` was triggered on misses. Because `fallback_expired` is evaluated natively in a single pass in `SparkClient.get_latest_otp`, the second query was redundant and caused double latency on domain misses.
- **Sub-Millisecond Thread Caching (`fetch_thread`)**:
  - Added bounded in-memory cache `self._thread_cache` to `SparkClient` for thread details fetched via `spark thread <message_id>`. Repeated lookups for active verification emails now execute in <1ms without repeated IPC overhead.
- **TCP Socket `TIME_WAIT` Race Protection in `manage_daemon.sh`**:
  - Added bounded polling loop in `scripts/manage_daemon.sh` `restart` to ensure port 9428 is fully freed before starting the replacement process, eliminating `[Errno 48] Address already in use` launch failures.
- **Health Diagnostic Telemetry Enhancement**:
  - Added `spark_sqlite_available` and `spark_sqlite_path` to `/api/health` JSON response to give immediate visibility into SQLite fast-path operational status.

## [1.4.1] - 2026-09-13

### Fixed
- **SSE Realtime Stream Expired Domain Fallback**:
  - Wired `allow_expired` and `fallback_expired` query parameter handling into SSE `/api/stream` endpoint in `spark_otp/server.py`, ensuring live push events are immediately sent to the browser extension floating pill instead of stalling on `: keepalive\n\n`.
  - Added OpenAPI parameter contracts for `allow_expired` under `/api/stream` in `spark_otp/contracts.py` and validated in `tests/test_contracts.py`.
- **Latency Optimization & Elimination of Redundant Spark CLI Subprocesses**:
  - Eliminated 5-15s latency penalty on SQLite query misses by skipping slow Spark CLI fallback child processes when Spark Desktop SQLite DB is available and healthy.
  - Fixed latent NameError in `spark_client.py` and removed ad-hoc disk trace file logging.
  - Optimized SQLite message scan loop to break early once a valid expired code is identified for older timestamps.
  - Reduced domain lookup latency from 24,000ms+ down to 55ms on hit and 240ms on miss.
- **macOS LaunchAgent ProcessType Standardization**:
  - Changed `ProcessType` in `scripts/com.spark_otp.daemon.plist` from `Adaptive` to `Standard` to prevent macOS launchd from killing background daemon processes during memory/idle state management.
  - Added `PYTHONUNBUFFERED=1` and `-u` python flag in `scripts/manage_daemon.sh` for instant unbuffered logs in `/tmp/spark-otp.log` and `/tmp/spark-otp-err.log`.

## [1.4.0] - 2026-09-13

### Added
- **Universal Multilingual OTP Coverage (15+ Global Languages)**:
  - Expanded `OTP_INTENT_PATTERN` in `spark_otp/extractor.py` to cover all major global languages: English, Chinese (Simplified & Traditional), Japanese, Korean, Spanish, French, German, Portuguese, Russian, Italian, Vietnamese, Thai, Indonesian/Malay, Arabic, and Hindi.
  - Expanded `EXP_PATTERNS` in `spark_otp/extractor.py` to accurately detect expiration TTLs in all supported languages (minutes/hours in Korean, Spanish, French, German, Portuguese, Russian, Italian, Vietnamese, Thai, Indonesian, Arabic, Hindi).
  - Added language-specific proximity extractors and connectors (e.g., German `lautet`/`ist`, Portuguese `é` and `código de verificação`, Indonesian `Anda`/`kamu`, Arabic `الخاص بك`, Korean `인증번호`/`확인코드`).
- **Multilingual DOM Input & Button Engine (SSOT Parity)**:
  - Updated `findOtpInputs` (`hasVerificationAffinity`) in `extension/content.js` and `userscript/spark-otp.user.js` to recognize verification fields labeled in all global languages.
  - Updated `isVerifyButton` with international positive verification action terms (`확인`, `인증`, `Verificar`, `Bestätigen`, `prüfen`, `Vérifier`, `Подтвердить`, `Xác thực`, `ยืนยัน`, `Verifikasi`, `تأكيد`) and negative action button rejection (`다시 보내기`, `재전송`, `Reenviar`, `Cancelar`, `Erneut senden`, `Abbrechen`, `Renvoyer`, `Annuler`, `Отмена`, `Gửi lại`).
  - Synchronized via `scripts/sync_engine.py` maintaining 100% SSOT parity between extension and userscript.
- **Multilingual & Two-Sided Test Suite (163 passing tests)**:
  - Added `test_multilingual_otp_extraction_and_ttl` covering all 11 non-English language samples with exact code extraction and dynamic TTL calculations.
  - Added `test_multilingual_adversarial_rejection` testing non-OTP transactional emails (invoices, shipping notices) in German and Spanish.
  - Added `test_verify_button_global_multilingual_acceptance_and_rejection` executing both `extension/content.js` and `userscript/spark-otp.user.js` in Node.js.

### Fixed
- **Alphanumeric Code Word Collision**:
  - Gated alphanumeric candidates in `generic_otp` with digit lookahead `(?=[0-9A-Za-z]*\d)` to ensure regular language words like `lautet` or `valido` are never captured as OTP codes.

## [1.3.10] - 2026-09-13

### Fixed
- **macOS LaunchAgent Self-Healing & Legacy Plist Cleanup**:
  - Fixed broken LaunchAgent configuration that referenced obsolete `operations/manage_daemon.sh` (which caused launchd crash loop exit code 127), unifying daemon management under `scripts/manage_daemon.sh`.
  - Added automatic detection and unloading/removal of legacy LaunchAgent plists (`com.legacy.spark-otp.plist`, `com.spark-otp.daemon.plist`) in `scripts/manage_daemon.sh`.
  - Updated `start` and `restart` subcommands in `scripts/manage_daemon.sh` to prioritize launchd supervision (`launchctl load`) when `TARGET_PLIST` is present, maintaining `KeepAlive: true` daemon persistence.
  - Added 10-second bounded health check polling during daemon startup to eliminate intermittent false-negative launch reports.
- **Domain-Targeted Expired OTP Fallback & Parameter Support**:
  - Added `allow_expired: bool = False` parameter across `extract_universal_otp`, `extract_otp_from_thread`, `_get_otp_from_sqlite`, `_get_otp_from_apple_mail`, and `get_latest_otp`.
  - Implemented automatic domain-targeted fallback in `spark_otp/server.py`: when a specific domain is queried (e.g., `secure.sakura.ad.jp`) and no fresh code is found within its TTL, the server returns the most recent OTP for that domain marked with `is_expired=True` and `time_remaining_seconds=0` according to OpenAPI specification.
  - Added query parameter `?allow_expired=true` support on `/api/otp` for instant sub-second lookup of recent verification codes.

### Added
- **Test Suite Expansion (160 passing tests)**:
  - Added `test_sakura_allow_expired` in `tests/test_extractor.py`.
  - Added `test_otp_endpoint_allow_expired_fallback` and `test_otp_endpoint_explicit_allow_expired` in `tests/test_server.py`.

## [1.3.9] - 2026-09-13

### Fixed
- **CJK Boundary Handling in Regular Expressions**:
  - Replaced trailing ASCII word boundaries (`\b`) with lookaheads `(?!\d)` and `(?![0-9a-zA-Z])` across `sakura_internet` and `generic_otp` in `spark_otp/config.py`, eliminating extraction failure when OTP digits are directly followed by Japanese/Chinese characters (e.g. `認証コードは945521です`, `842075用于登录`).
- **Unicode NFKC Normalization across Extraction Pipeline**:
  - Added `unicodedata.normalize("NFKC", ...)` across `detect_ttl`, `clean_extracted_code`, `extract_universal_otp`, and `extract_otp_from_thread` in `spark_otp/extractor.py`, automatically normalizing full-width CJK digits (e.g., `９４５５２１` -> `945521`), full-width colons (`：` -> `:`), and ideographic spaces.
- **SQLite Fast-Path Gating on OTP Intent & Fallback Robustness**:
  - Gated `fetch_thread` in `spark_otp/spark_client.py` on OTP intent (`OTP_INTENT_PATTERN` in subject/shortBody or matching rules), ensuring non-OTP transactional emails (e.g. `会員登録完了のお知らせ`) never trigger expensive subprocess calls.
  - Handled `domain=None` and associated domains (e.g. `64clouds.com` for `bandwagonhost.com`) in `_get_otp_from_sqlite` and `_get_otp_from_apple_mail` so truncated messages trigger `fetch_thread` accurately without false rejections.
- **SSOT DOM Engine Isolation & Dynamic Setter Dispatch**:
  - Resolved `ReferenceError` in isolated test runners and heterogeneous browser environments by implementing dynamic setter dispatch (`setValueFn`) and making `setInputValueWithReactSupport` and `setInputValue` self-contained within the SSOT block.
  - Hardened `triggerSubmit` with safe `checkVerifyBtn` fallback and negative action keyword disqualification (`認証コードを再送信`, `重新发送`, `戻る`, `Cancel`, `Back`), preventing accidental clicks on resend or navigation controls.

### Added
- **Adversarial & CJK Test Suite Expansion (157 passing tests)**:
  - Added tests for full-width digits, boundary-less CJK text, and bracketed Japanese codes in `tests/test_extractor.py`.
  - Added tests for `domain=None` truncated fallback and non-OTP email fetch rejection in `tests/test_sqlite_backend.py`.
  - Added adversarial negative action keyword disqualification tests in `tests/test_dom_detection.py`.

## [1.3.8] - 2026-09-13

### Fixed
- **Authoritative Second-Level ccTLD Parsing & Brand Extraction**:
  - Resolved root domain and brand name misparsing for ccTLD domains (e.g., `secure.sakura.ad.jp` incorrectly extracted brand as `"ad"` and root domain as `"ad.jp"` due to missing `.ad.jp`, `.ne.jp`, etc. in second-level TLD tables).
  - Implemented single source of truth (SSOT) helpers `clean_domain()`, `get_root_domain()`, and refactored `get_domain_brand()` in `spark_otp/extractor.py`.
  - Replaced inline ad-hoc `split(".")[0]` ghost logic across `spark_otp/spark_client.py` (`_get_otp_from_apple_mail`, `_search_emails_for_otp`, `get_latest_otp`).
- **Spark CoreData SQLite Body Truncation Fallback**:
  - In `spark_otp/spark_client.py`, resolved failure where CoreData's 250-character `shortBody` truncated before the OTP code and failed to invoke `fetch_thread()` due to broken domain brand matching.
  - Excluded common corporate service subdomains (`help`, `support`, `docs`, `about`, `blog`, etc.) from conflict domain rejection in `domain_matches()` so help links in transactional email footers do not disqualify valid emails.

### Added
- **Sakura Internet (`sakura.ad.jp`) Service Definition**:
  - Added first-class `sakura_internet` rule in `spark_otp/config.py` with 1800s (30-minute) TTL and associated domains `sakura.ad.jp`, `sakura.ne.jp`.
  - Added Japanese TTL pattern support (`※このコードの有効期限は、本メールが送信されてから30分間です。`) in `detect_ttl()`.
  - Added Japanese submit action keywords (`"進む"`, `"次へ進む"`, `"送信"`, `"登録"`) in `isVerifyButton` / `isBtnVerify` in `extension/content.js` and `userscript/spark-otp.user.js` with 100% SSOT parity check.
- **Two-Sided Automated Test Suite Expansion (151 passing tests)**:
  - Added `REAL_SAKURA_INTERNET_EMAIL` fixture in `tests/fixtures.py`.
  - Added comprehensive tests in `tests/test_extractor.py` (brand parsing, root domain resolution, Sakura rule extraction, universal fallback, associated domain matching, adversarial domain mismatch, expired code rejection).
  - Added `test_sqlite_truncated_short_body_triggers_fetch_thread`, `test_sqlite_sakura_with_full_short_body`, and `test_sqlite_unrelated_domain_truncated_short_body_does_not_fetch_thread` in `tests/test_sqlite_backend.py`.
  - Verified live execution against real Spark CoreData SQLite database (Message PK 722910) extracting OTP `945521` with sub-millisecond latency.

## [2026-09-12] - 2026-09-12

### Documentation
- Document SSOT sync CLI commands, scripts, and updated 142-test coverage (`1c629ee`)

## [1.3.7] - 2026-09-11

### Fixed
- **Disqualify Stepper Navigation, Multi-Step Wizards & Persona QR Handoff Elements**:
  - Completely resolved false-positive OTP collection on onboarding/KYC flows (e.g. Kraken KYC flow `https://kraken.com/verify/flow` on "Continue on another device" / Persona handoff screens).
  - Explicitly excluded inputs located inside `<nav>`, `<aside>`, `<header>`, `<footer>`, `[role="navigation"]`, `[role="tablist"]`, and cookie/consent banners.
  - Disqualified stepper/wizard navigation identifiers (`step`, `stepper`, `wizard`, `sidebar`, `nav`, `tab`, `section`, `menu`, `stage`, `status`, `toggle`, `breadcrumb`).
  - Disqualified inputs containing URLs, handoff links, or long existing values (`https://`, `perso.na`, length > 12).
  - Disqualified media, QR scanning, webcam, and document verification handoff selectors (`camera`, `webcam`, `photo`, `selfie`, `qr`, `scan`, `barcode`, `upload`, `document`, `identity_check`, `persona`, `handoff`).
  - Tightened `2fa` selector matching in `findOtpInputs()` targeted selectors to require authentic code suffixes (`2fa_code`, `2fa-code`, `2facode`, `twofacode`) rather than generic `input[id*="2fa"]` or `input[name*="2fa"]` which matched stepper items like `id="step-2fa"`.

### Added
- **Single Source of Truth (SSOT) Synchronization Engine**:
  - Unified core DOM detection engine across `extension/content.js` and `userscript/spark-otp.user.js` using tagged SSOT boundaries.
  - Built `scripts/sync_engine.py` and integrated `spark-otp sync` (and `--check`) into `spark_otp/cli.py` and `package.json` (`npm run sync`, `npm run sync:check`), eliminating snippet rot and logic drift between targets.
- **Configurable Domain Blacklisting & 1-Click Domain Mute**:
  - Added 1-click domain disabling button (`🚫`) to floating pill in both Chrome extension and userscript, allowing users to silence detection on any non-SMS site with one click.
  - Added "Disabled Sites (Blacklist)" card in extension popup (`popup.html`, `popup.css`, `popup.js`) supporting tag pill display, custom domain addition, and one-click removal synced via `chrome.storage.sync`.
  - Added `localStorage` and `GM_setValue` / `GM_getValue` persistence for disabled domains in userscript.
- **Two-Sided Adversarial Test Coverage**:
  - Added `test_kraken_persona_qr_handoff_and_stepper_disqualification` in `tests/test_dom_detection.py` verifying that stepper navigation, Persona QR handoff boxes, and cookie banners produce 0 false positives while authentic 2FA codes are reliably captured.
  - Automated test suite expanded to 142 passing tests with 100% SSOT parity check.

## [1.3.6] - 2026-09-11

### Fixed
- **Eliminate False-Positive OTP Detection on Non-SMS and KYC Pages**:
  - **Purged Blind Auth Path Fallback**: Completely removed the aggressive single-input form fallback in `findOtpInputs()` Priority 6 that triggered on any URL containing `/verify/`, `/login/`, or `/auth/` (which caused business onboarding and profile forms, such as Kraken's `https://kraken.com/verify/flow`, to incorrectly flag `Company website` inputs as OTP fields). Form context detection now strictly targets dedicated 2FA/OTP forms (`form[action*="browser_auth.php"]`, `form[action*="twofactor"]`, `form[id*="totp"]`, `form[id*="otp"]`).
  - **Comprehensive Negative Semantic Disqualification Heuristics**: Overhauled `isDisqualifiedInput` in `extension/content.js` and `isDisqualified` in `userscript/spark-otp.user.js` to disqualify non-SMS inputs across:
    - Web addresses and URLs: `type="url"`, `website`, `web_url`, `domain`, `homepage`, or placeholder starting with `http://`, `https://`, `www.`.
    - Business & onboarding profile data: `business_activity`, `company_name`, `industry`, `occupation`, `job_title`.
    - Identity & KYC documentation: `passport_number`, `tax_id`, `ein`, `ssn`, `driver_license`, `doc_num`.
    - Non-auth codes: `country_code`, `area_code`, `currency_code`, `tracking_code`, `postal_code`, `airport_code`, `source_code`.
    - Device attributes: `device_name`, `device_alias`, `device_model` (preserving authentic `devicecode` / `device_code`).
    - Input length constraint: fields with `maxlength > 20` disqualified from OTP consideration.
  - **Session Dismissal Memory**:
    - When a user clicks the dismiss button (`×`) on the floating pill, the plugin records `spark_otp_dismissed_{domain} = "1"` in session storage, preventing the pill from re-emerging on the current browsing session.
  - **Polled Loop Removal in Userscript**:
    - Replaced the aggressive 1-second `setInterval` loop in `spark-otp.user.js` with reactive `MutationObserver` (which cleanly disconnects once found or dismissed) and targeted `focusin` listeners.
  - **Restricted `focusin` Activation**:
    - Focused events now verify `if (otpInputs.includes(e.target))` instead of eagerly starting collection on any non-disqualified element focus.

### Added
- **Two-Sided Verification & Adversarial Test Coverage**:
  - Added `test_kraken_onboarding_and_kyc_non_sms_disqualification` in `tests/test_dom_detection.py` simulating the exact Kraken onboarding page structure (`https://kraken.com/verify/flow` with `company_website`, textarea, and checkbox), asserting 0 detected OTP inputs while simultaneously proving authentic 2FA inputs on the same domain remain detected with 100% parity across extension and userscript.
  - Added adversarial DOM tests in `tests/test_adversarial.py` verifying negative semantic rejection for URLs, KYC/business onboarding fields, and non-auth codes.
  - Expanded automated test suite from 137 to 141 passing tests.

## [1.3.5] - 2026-09-10

### Added
- **Apple Mail (`Mail.app`) Envelope Index SQLite Fast-Path (Tier 0b Fallback)**:
  - Added direct read-only SQLite fast-path (<5ms) querying `~/Library/Mail/V*/MailData/Envelope Index` via URI `mode=ro`.
  - Automatically bridges verification code extraction for business domain mailboxes configured in macOS Mail (@example.com, @auth.example.com, and custom company domains).
  - Added `apple_mail_sqlite_path` and `apple_mail_enabled` configuration settings in `spark_otp/config.py` and `spark_otp/spark_client.py`.
  - Refined `google_auth` rule regex and subject pattern to match Google Accounts email verification templates (`Verify your email address` and `use this code to verify`).
  - Added comprehensive automated test suite `tests/test_apple_mail_fastpath.py` (4 contract tests covering DB discovery, mock extraction, cascade fallback, and adversarial exclusion).

## [1.3.4] - 2026-09-10

### Added
- **Full Reactive Bilingual i18n for Chrome Extension**:
  - Implemented dynamic language switcher in `extension/popup/popup.js` supporting English (`en`), 简体中文 (`zh`), and browser auto-detection (`auto`).
  - Added `data-i18n` attributes across all labels, buttons, cards, and status indicators in `extension/popup/popup.html`.
  - Added instant real-time translation dispatch upon selecting language in the dropdown, plus persistence in `chrome.storage.sync`.
  - Added `test_popup_and_plugin_bilingual_i18n` in `tests/test_dom_detection.py` verifying popup translation mechanics, DOM listeners, and bilingual parity across `content.js` and `spark-otp.user.js`.
- **Showcase Visuals & Hero Banner**:
  - Designed and generated high-resolution dark-mode widescreen hero banner graphic (`docs/assets/hero-banner.png`) illustrating the zero-cloud macOS Spark mail integration, floating detection pill, and 6-digit autofill interface.
  - Updated `README.md` with the centered hero banner, GitHub repository badge, FastAPI badge, and architecture badge.
  - Synchronized the `README.md` directory tree to physically match the repository tree (including `scripts/` and `docs/assets/hero-banner.png`).
- **Automated Release Pipeline & Distribution**:
  - Added `./scripts/release.sh` for one-command release packaging, pre-flight privacy audit, asset bundling (standalone Chrome extension zip and userscript), and GitHub release publishing.
  - Published official release `v1.3.4` on GitHub with downloadable assets.
- **Documentation & Copywriting Polish**:
  - Streamlined `README.md` callouts by removing awkward meta-labels (`• English:`) and converting secondary translations into clean collapsible disclosure blocks.

## [1.3.3] - 2026-09-08

### Added
- **Anti-Loop Protection on Rejected / Failed Verification Pages**:
  - Automatically detects page error states via URL query params (`?incorrect=true`, `?error=...`, `?failed=...`, `?invalid=...`) and DOM alert elements (`role="alert"`, `.alert-danger`, "Incorrect code, please try again", "验证码错误", etc.).
  - Preserves submitted code state, failed codes, and failure timestamps across page reloads via `sessionStorage` (`spark_otp_auth_{domain}`).
  - When an error is detected upon reload after submitting a code, that code and its message ID are immediately registered into `failedCodes` and `failedMessageIds`.
  - Floating pill enters `code_failed` state with warning badge and context: `"验证码 {code} 校验失败，等待新邮件..."` with manual override ("强制填充") and refresh ("刷新") buttons.
- **Backend Rejection & Exclude Query Filtering (`/api/otp` and `/api/stream`)**:
  - Added `exclude_codes`, `exclude_message_ids`, and `since_time` query parameters to `/api/otp` and `/api/stream`.
  - Added SQL filtering in `_get_otp_from_sqlite` and CLI filtering in `_search_emails_for_otp` to prevent the daemon from returning previously rejected codes.
  - OpenAPI 3.0.3 contract updated in `spark_otp/contracts.py` documenting the new query parameters.
- **Auto-Submit Guardrails**:
  - Max 1 auto-submission per unique OTP code (`submissionCounts[code] >= 1`).
  - Pre-flight rejection gate (`isCodeRejected`): blocks autofill and submission of failed codes, stale emails received before error detection, or previously submitted codes on error pages.
  - Fresh OTP recovery: seamlessly auto-fills and submits new codes (`code !== failedCode`, `received_at > lastFailedAt`) arriving via SSE or polling.
- **End-to-End & Cross-Script Verification Suite**:
  - Added `test_bandwagon_incorrect_loop_rejection_and_recovery` in `tests/test_dom_detection.py` simulating the exact BandwagonHost `browser_auth.php?incorrect=true` loop rejection and recovery with 100% parity across `extension/content.js` and `userscript/spark-otp.user.js`.
  - Added `test_sqlite_exclude_codes_and_message_ids` and `test_sqlite_since_time_filter` in `tests/test_sqlite_backend.py`.
  - Added `test_otp_endpoint_exclude_codes`, `test_stream_endpoint_exclude_codes`, and `test_stream_endpoint_exclude_message_ids` in `tests/test_server.py`.
  - Added `test_e2e_failed_code_anti_loop_and_recovery` in `tests/test_e2e_flow.py`.
  - Added `test_error_page_input_sniffing_and_storage_order_resilience` in `tests/test_dom_detection.py`.
  - Total automated test suite expanded to 132 passing tests.

### Fixed
- **Polymorphic Storage Argument Ordering**: Made `saveAuthState` polymorphic (`(state, domain)` or `(domain, state)`), eliminating key pollution (`spark_otp_auth_[object Object]`) and ensuring failure state persists properly across reloads.
- **Userscript State Staleness & Failed State Rendering**: Fixed `start()` in `spark-otp.user.js` referencing stale `authState` after calling `recordCodeFailed`, guaranteeing `renderFailedState` is rendered immediately upon error reload.
- **Error Page Input Sniffing**: If `sessionStorage` has no recorded submitted code on reload (e.g., fresh tab, cleared session), automatically sniff the failed code from existing `#verification_code` input when an error banner is present, registering it as rejected and preventing loop.
- **Non-Creeping Timestamp Invariant**: Prevented repeated background checks and DOM mutations from bumping `lastFailedAt` forward in time, ensuring newly arrived emails are not falsely rejected as stale.
- **SSE Keepalive for Excluded Codes & Exclude Message IDs**: `/api/stream` now emits continuous `: keepalive\n\n` when an excluded code or excluded message ID matches, preventing socket starvation or client hang.
- **Timestamp Propagation in `fillAndSubmit`**: Passed `receivedMs` through `fillAndSubmit` so `receivedAtMs <= lastFailedAt` rejection rule is strictly enforced on submission.
- **Empty Code Display Fallback**: `renderPill("code_failed")` and `renderFailedState()` cleanly display `"验证码校验失败，等待新邮件..."` without `"undefined"` text or non-functional force-fill buttons when no code is available.

## [1.3.2] - 2026-09-08

### Added
- **Complete End-to-End DOM Lifecycle Test (`test_e2e_bandwagon_browser_auth_dom_flow`)**:
  - Full simulation of `bandwagonhost.com/browser_auth.php` DOM tree.
  - Verifies DOM input resolution (`#verification_code`), email extraction (`alex.turner@example.com`), value setting, and submission targeting `"Verify and remember this device"`.
  - Enforces identical parity across both Chrome Extension (`content.js`) and Tampermonkey Userscript (`spark-otp.user.js`).
- **Live Historical Verification Test (`test_sqlite_real_host_historical_screenshot_codes`)**:
  - Directly tests live host Spark Desktop SQLite DB against historical codes from user screenshots:
    - Code `875358` at 21:37:30 (9:37 PM)
    - Code `273529` at 21:39:00 (9:38 PM)
- **Recency-Aware Account Fallback**:
  - In `_get_otp_from_sqlite`, when an explicit `account` is requested (or defaulted, e.g. `dev.team@example.com`), if another linked account (`alex.turner@example.com`) receives a fresh OTP that is >180s newer than the target account's latest message, the fresh OTP takes precedence. Prevents stale OTPs from trapping users.
  - Fix: handle edge-case where mail database stores timestamps without timezone metadata by normalizing against local datetime.

## [1.2.0] - 2026-09-08

### Added
- Multi-Service OTP Extraction Engine:
  - First-class deterministic extraction rule for Bandwagon Host (`noreply@auth.example.com`, `Bandwagon Host`, `KiwiVM`, `IT7`).
  - Added support for AWS Cognito, Auth0, Stytch, Clerk, and GitHub notification structures.
- Intelligent Unified Inbox Fallback:
  - When querying a specific mailbox account (e.g. `dev.team@example.com`), if no matching OTP is found, gracefully falls back to Unified Inbox (`all accounts`) so cross-account verification codes (e.g. arriving in `alex.turner@example.com`) are never missed.
### Fixed
- **Future Email Rejection & Upper-Bound Query**:
  - Added `receivedDate <= ?` (now + 30s clock skew tolerance) in `_get_otp_from_sqlite` and strict negative `age_seconds < -30` check in `extractor.py`, eliminating time-travel match errors during past-time simulation and historical replay.
- **Userscript / Extension Full Feature Parity**:
  - Added steps 3 (account info blocks), 4 (emphasis regex extraction), and 5 (global single user email scan) to `findEmailOnPage()` in `spark-otp.user.js`.
  - Added dynamic re-sniffing of page email on every polling tick and "刷新" click, dynamically attaching `&account=` and updating pill subtitle text.
  - Fixed submit button targeting in `triggerSubmit()`: prioritizes submit buttons matching `isVerifyButton` over generic buttons, and includes `input[type="submit"]` in container searches.

## [1.3.1] - 2026-09-08

### Added
- **Direct SQLite Fast-Path (Tier 0 Backend)**:
  - Added sub-millisecond direct query (`mode=ro`) to Spark Desktop's CoreData database (`~/Library/Application Support/Spark Mail/core-data/messages.sqlite`).
  - Response time dropped from ~7,500ms to <5ms (sub-10ms end-to-end HTTP response).
  - Bypasses Spark CLI thread-collapsing bug where multiple emails with identical subject (`Device verification`) only return the root message ID, hiding fresh incoming verification codes.
  - Account prioritization: honors `account` query parameter to inspect the target inbox first, with seamless fallback across all accounts.
  - Full test isolation: configurable via `SPARK_OTP_SQLITE_PATH` (`auto` in production, `disabled` in pytest via `tests/conftest.py`).
- **Universal Page Email Sniffing (`findEmailOnPage`)**:
  - Implemented high-fidelity sentence matching for auth pages (e.g. `"To protect your account, we have sent a 6-digit verification code to alex.turner@example.com"` and Chinese equivalents).
  - Added candidate email sanitization stripping surrounding punctuation, quotes, brackets, and colons.
  - Strict system/support email disqualification (`support@`, `help@`, `billing@`, etc.) ensuring only user recipient addresses are selected.
  - Wired into extension and userscript, automatically passing `&account=` to `/api/otp` and `/api/stream`, and displaying account badge in pill UI.
- **WHMCS & Custom Submit Button Detection**:
  - Added support for `browser_auth.php` input fields (`input[name="verification_code"]`, `input[name="code"]`).
  - Added support for submit buttons like `"Verify and remember this device"` across `<button>` and `<input type="submit">`.
- **Comprehensive E2E Simulation**:
  - Added `tests/test_sqlite_backend.py` (4 unit tests).
  - Added `test_e2e_bandwagon_sqlite_flow` in `tests/test_e2e_flow.py` testing the full pipeline from SQLite to daemon HTTP and SSE stream.
  - Expanded automated test suite to 120 passing tests.

### Fixed
- **CLI Thread Root Date Filtering**:
  - Prevented false-positive pre-filtering of thread root timestamps when a specific domain is queried, avoiding drops of newly received verification codes within existing threads.
- **Punctuation Stripping in Page Sniffer**:
  - Resolved trailing punctuation (`.`, `,`, `:`) attaching to extracted email strings before regex validation.

## [1.3.0] - 2026-09-08

### Added
- **Contract-First Architecture & OpenAPI 3.0.3**:
  - Added `spark_otp/contracts.py` defining authoritative JSON schemas and OpenAPI 3.0.3 documentation.
  - Implemented `/api/openapi.json` and `/api/schema` endpoints in `spark_otp/server.py`.
  - Added TypeScript contract interfaces `extension/types/contracts.d.ts` for compile-time safety across extension and userscript.
  - Added `tests/test_contracts.py` verifying schema conformance across all endpoints (6/6 passing).
- **Single Source of Truth & Unidirectional Reactive Flow**:
  - Added `chrome.storage.onChanged` listener in `extension/content.js` allowing instant propagation of settings (port, account, auto-submit) across all active tabs without page reload.
  - Dynamic expiration rendering: pill UI derives time remaining from authoritative `expires_at` / `time_remaining_seconds` rather than drifting local stopwatches.
- **Push-based Realtime Streaming in Userscript**:
  - Upgraded `userscript/spark-otp.user.js` to full `EventSource` SSE streaming (`/api/stream`) with automatic polling fallback.
- **Two-Sided Adversarial Verification ("测遍了不会说谎的那一半，也要测遍会说谎的那一半")**:
  - Added `tests/test_adversarial.py` (14/14 tests passing) verifying:
    - Rejection of false-friend DOM fields: promo/coupon codes, zip/postal codes, search inputs, captcha boxes, password change inputs.
    - Rejection of false-friend emails: shipment tracking numbers, invoice billing receipts.
    - Strict expiration boundary enforcement (rejecting expired standard & Bandwagon tokens, accepting active tokens within 1-hour window).
    - Spark CLI crash/corruption tolerance.
    - 30-client concurrent load test.
  - Total automated test count expanded from 89 to 109 tests (100% pass rate).
- **Service & CLI Enhancements**:
  - Added `daemon` subcommand to `cli.py` (`start`, `stop`, `restart`, `status`, `logs`, `enable-autostart`, `disable-autostart`).
  - Added `schema` and `openapi` subcommands to `cli.py`.
  - Added `logs` command to `operations/manage_daemon.sh`.
- **Version Parity**:
  - Bumped `extension/manifest.json` and root `manifest.json` to version `1.3.0`.

## [1.2.2] - 2026-09-08

### Fixed
- **Flaky Test Port Allocation (Errno 48 Address Already in Use)**:
  - Replaced hardcoded ports (`19430`, `19428`) in `test_server.py` and `test_e2e_flow.py` with dynamic kernel port allocation (`port=0`), retrieving `server.server_address[1]` dynamically.
  - Enabled `daemon_threads = True` on `ThreadingHTTPServer` to prevent dangling client handler threads from blocking process shutdown.
- **Multi-Sender Filter Query for Bandwagon Host**:
  - Expanded `bandwagon_auth` `filter_query` from `from:64clouds.com` to `from:64clouds.com OR from:bandwagonhost.com OR from:it7.net`. Verified against actual user inbox containing official emails from `Bandwagon Host <support@auth.example.com>`.
- **Background Polling & SSE Stream Resource Leak**:
  - In `extension/content.js`, automatically invoke `stopListening()` when an OTP code is detected and filled in both `EventSource` stream and fallback polling modes, preventing unbounded CPU and Spark CLI IPC usage.
  - In `spark_otp/server.py`, added backoff sleep (5s instead of 2s) in `/api/stream` after a code has already been dispatched.
  - Added "重新获取" (Retry) action button to the found state pill so users can easily re-listen if a code expires.
  - In `userscript/spark-otp.user.js`, added `isPollingInflight` lock to prevent parallel fetch storms.
- **WHMCS & Bootstrap Control-Group DOM Heuristics**:
  - In `extension/content.js` and `userscript/spark-otp.user.js`, expanded Priority 5 label matcher to inspect enclosing `.control-group`, `.form-group`, `.field`, and sibling inputs when `<label>` lacks a `for="id"` attribute.
  - In `isDisqualifiedInput`, inspected associated `<label>` text so that password-masked OTP inputs with valid labels are not prematurely disqualified.
- **Extension Manifest Sync**:
  - Bumped `extension/manifest.json` version to `1.2.2`.

## [1.2.1] - 2026-09-08

### Fixed
- **Bawagon Alias & Shorthand Matching**:
  - Added support for `bawagon`, `bawagon.com`, and non-.net mirror domains (`bwh81.com`, `bwh88.org`) across `config.py`, `domain_matches`, and `spark_client.py`.
- **Targeted Filter Query & Ultra-Low Latency (<200ms)**:
  - Added `filter_query` capability to `RuleDefinition` (`from:64clouds.com` for Bandwagon Host).
  - Multi-tier search hierarchy: targeted rule query first (~150-200ms, completely immune to inbox alert spam eviction), followed by single Unified Inbox listing with preferred account prioritization, reducing Spark IPC calls by 50-70%.
- **DOM Detection & WHMCS 2FA Coverage**:
  - Expanded `isOtpLike` in `content.js` and `spark-otp.user.js` to include `device`, `twofactor`, `twofa`, `secondfactor`, and `twofactorauthcode`.
  - Added label-based input detection (`label[for]` and enclosing `<label>`) to correctly identify OTP inputs where name/ID is generic.
  - Added inflight lock (`isPollingInflight`) in `content.js` to prevent overlapping requests during fallback polling.
- **Extractor TTL Calculation**:
  - Corrected `effective_max_age = max(max_age_seconds, rule_max_ttl)` in `extractor.py` so passing custom `max_age_seconds` cannot prematurely evict 1-hour valid tokens.

## [1.2.0] - 2026-09-08

### Added
- **Bandwagon Host & KiwiVM Support (`bandwagon_auth`)**:
  - First-class deterministic extraction rule for Bandwagon Host (`noreply@auth.example.com`, `Bandwagon Host`, `KiwiVM`, `IT7`).
  - Supported domains: `bandwagonhost.com`, `bwh81.net`, `bwh88.net`, `bwh89.net`, `bwh1.net`, `bwh8.net`, `bwh9.net`, `64clouds.com`, `kiwivm.it7.net`, `it7.net`.
  - Added support for 1-hour expiration TTL (`It is valid for 1 hour.`, `小时`, `小時`, `時間`) scaling to 3600 seconds.
- **Resilient Account Fallback (`spark_otp/spark_client.py`)**:
  - When querying a specific mailbox account (e.g. `dev.team@example.com`), if no matching OTP is found, gracefully falls back to Unified Inbox (`all accounts`) so cross-account verification codes (e.g. arriving in `alex.turner@example.com`) are never missed.
- **Enhanced DOM Input Detection**:
  - Added `device` and `2fa` field selectors (`input[name*="device"]`, `input[id*="device"]`, `input[placeholder*="device"]`, `input[name*="2fa"]`) to `findOtpInputs` in both Chrome extension and Userscript.
- **Comprehensive Verification**:
  - Added 6 new automated tests covering official domain, mirror domains (`bwh81.net`, `bwh88.net`), 1-hour TTL expiration boundary, and account fallback mechanism (89/89 tests passing).

### Changed
- **Brand Space & Mirror Normalization**:
  - Added space-collapsed brand matching (`bandwagon host` matches `bandwagonhost`).
  - Added `bwh\d*` mirror domain regex resolution across `domain_matches` and `spark_client.py`.
- **Extension Defaults**:
  - Updated default preferred email in `content.js`, `popup.html`, and `popup.js` to `alex.turner@example.com`.

## [1.1.0] - 2026-09-07

### Added
- **Privacy-First Telemetry Engine (`spark_otp/telemetry.py`)**:
  - In-memory rolling metrics tracking requests, hits, misses, hit rate %, average latency, and p95 latency.
  - Append-only local JSONL audit logging (`~/.spark_otp/telemetry.jsonl`) with masked OTPs (`52***6`).
  - Uptime Kuma push heartbeat integration via `SPARK_OTP_KUMA_URL`.
  - Optional Sentry exception monitoring via `SPARK_OTP_SENTRY_DSN`.
  - Daemon API endpoints: `/api/telemetry`, `/api/metrics`, and `/api/logs` with microsecond `duration_ms` tracking.
- **Immediate Visual Detection & Ticking Feedback**:
  - Floating pill UI badge appearing instantly on verification field detection: `"已检测到验证码输入框，后台正在静默查询/等待验证码..."`.
  - Real-time ticking elapsed timer badge (`00:01`, `00:02`) and manual refresh button.
  - Live system performance and telemetry card inside the Chrome extension popup.
- **Multilingual Expiration Parsing**:
  - Deterministic TTL extractor for expiration phrases across Chinese (`10分钟内有效`), Japanese (`有効期限10分`), and English (`valid for 5 minutes`).
- **Comprehensive Verification**:
  - Expanded test suite from 15 to 83 automated unit, contract, and adversarial tests (100% passing).

### Changed
- **Performance Optimization**: Added domain-aware pre-filtering in `spark_client.py` to prevent fetching unrelated threads for other services, reducing non-matching domain latency from 6,142ms to <200ms.
- **Spark CLI Flag Parser**: Added support for `attachment` and compound flags (e.g., `unread attachment`), preventing subject text corruption.
- **Userscript Parity**: Added manual refresh button, dismiss button, and 3-minute watching timeout to `spark-otp.user.js`.

### Fixed
- Fixed TTL override bug where explicit short lifespans were overridden by default `max_age_seconds`.
- Hardened server exception capture to return structured HTTP 500 JSON without crashing daemon.

## [1.0.0] - 2026-09-07

### Added
- **Deterministic Zero-LLM OTP Extraction Engine (`spark_otp/extractor.py`)**:
  - Pre-configured regex and proximity extraction for 25+ major services (Cloudflare, GitHub, Google, AWS, Stripe, Supabase, Vercel, Slack, Steam Guard, etc.).
  - Disqualification safeguards against transaction amounts, reference codes, phone numbers, and dictionary words.
- **Spark CLI Integration (`spark_otp/spark_client.py`)**:
  - Robust table parser interfacing with local macOS `spark` command across 7 user mailboxes.
- **Local HTTP Daemon (`spark_otp/server.py`)**:
  - REST endpoint (`/api/otp`) and SSE stream (`/api/stream`) on non-conflicting port `9428`.
- **Browser Automation Artifacts**:
  - Chrome Extension Manifest V3 with auto-fill, auto-submit, floating pill, and magic link jump.
  - Standalone Tampermonkey Userscript (`userscript/spark-otp.user.js`).
  - Chrome Native Messaging host (`spark_otp/native_messaging.py`).
- **Project Scaffolding**:
  - CLI entrypoint (`cli.py`), launchd service descriptor, and documentation suite.
