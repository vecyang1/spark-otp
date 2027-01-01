# Spark OTP Architecture

Scope: project-local

## App Summary
`spark-otp` extracts and autofills email verification codes and Cloudflare Access / 2FA one-time passcodes from macOS Spark Desktop into web browsers via a local Python CLI/daemon and Chrome Extension / Tampermonkey Userscript.

## System Diagram
```
              [Spark Desktop CoreData Mailbox]
                              │
              ┌───────────────┴───────────────┐
              ▼ (Tier 0: <3ms, mode=ro)       ▼ (Tier 1: ~7s fallback)
    [messages.sqlite Direct Read]       [spark CLI IPC Subprocess]
              │                               │
              └───────────────┬───────────────┘
                              ▼
                   [spark_otp Core Engine]
               (Extractor, Contracts, Telemetry)
                              │
                              ▼
                [spark-otp Daemon (Port 9428)]
               (REST, SSE Stream with Keepalive,
                 OpenAPI 3.0.3, JSON Schema)
                              │
                              ▼
              [Chrome Extension / Userscript]
               ┌──────────────┴──────────────┐
               ▼                             ▼
   [5-Tier Page Email Sniffer]    [Anti-Loop Protection]
  (Target Form, Sentence Context, (Page Error Detection,
   Info Cards, Emphasis Tags,     sessionStorage Blacklist,
   Single User Email Fallback)    Input Residue Sniffing,
                                  Timestamp Anti-Creeping)
                              │
                              ▼
                  [DOM Event Injection]
            (Single, Segmented, React Setter,
             Shadow DOM / ContentEditable)
                              │
                              ▼
              [Target Web Authentication Form]
```

## First Principles & Architectural Invariants

### 1. Single Source of Truth (SSOT)
- The user's Spark Desktop SQLite database (`~/Library/Application Support/Spark Mail/core-data/messages.sqlite`) is the sole authoritative state of truth.
- The HTTP daemon (`/api/otp`, `/api/stream`) is the read portal.
- The Chrome Extension / Userscript floating pill and autofill form are projections of that truth.

### 2. Unidirectional Data Flow
- **Read Path**: Spark SQLite DB -> Daemon API -> Extension/Userscript UI.
- **Write Path**: Submission action -> Target web auth endpoint -> Error/Success response -> If rejected, extension retains rejected codes in memory and rejected message IDs in `sessionStorage` and requests `/api/otp` with `exclude_codes` and `since_time` -> Autoritative API re-evaluates -> UI renders new state. Never trust optimistic local state after failure.

### 3. Derived State ("能派生的不要存")
- Do not store redundant or duplicate states. Expiration, time remaining, masking, and domain resolution are derived on-the-fly from timestamps and raw message content.

### 4. Contract-First & End-to-End Type Safety
- The SQLite table schema and `contracts.py` define the authoritative contracts.
- OpenAPI 3.0.3 specification (`/api/openapi.json`) and JSON Schema (`/api/schema`) provide machine-readable contracts consumed by clients and automated test suites.

### 5. Push-Based Realtime Sync
- Primary ingestion uses Server-Sent Events (`GET /api/stream?domain=...`) with periodic `: keepalive\n\n` packets to maintain persistent connectivity without reconnect storms.
- Resilient polling fallback (1s interval) engages automatically if SSE connection drops.

### 6. Two-Sided Verification Protocol
- "测遍了不会说谎的那一半，也要测遍会说谎的那一半":
  - **Positive Path**: Valid OTP extraction across 25+ services, sub-3ms latency, correct input selection and submit triggering.
  - **Adversarial Path**: Negative TTL rejection, future timestamp (clock skew) blocking, malformed CLI noise handling, rejected code blacklist filtering, and preventing infinite submission loops on `?incorrect=true`.

### 7. Evidence Rule
- "没人跑的检查不算证据": Every architectural invariant and code path is protected by automated tests (186/186 passing) with verifiable stdout/stderr receipts and Playwright browser E2E verification.

### 8. Login-Intent Time Lower Bound (Race Guard) & Bounded Auto-Resend
- **Root cause contract**: Cloudflare Access (and similar e-mail OTP providers) invalidates every previously issued code whenever "Send login code" is clicked. A first query without `since_time` can therefore resolve a stale code and submit it after it was invalidated. The fix is contractual, not heuristic: **the first query always carries a lower bound = the current login-request instant**.
- **`loginRequestAt` capture (per domain, `sessionStorage`)**: auto-e-mail submit; document-capture clicks on `Send login code / Resend / Continue with email / 发送验证码 / 重新发送`; form submits and email-input `Enter`; email-step → OTP-step DOM transition (only if unset); conservative fallback `pageLoadAt - 300s` when the assistant is injected directly on the code page.
- **Effective lower bound** (`raceGuardSinceMs`): `max(loginRequestAt, lastResendAt, pageLoadAt - 300s)`; rendered into `since_time` (epoch seconds) on `/api/otp`, `/api/stream`, and `/api/diagnose`. Candidates received before it are `excluded_stale` and never submitted.
- **Bounded auto-resend**: on a confirmed page rejection (`__cf_access_message=unauthorized` / "That account does not have access." / incorrect-code alert) with a resend control present, the orchestrator clicks it once per distinct failure, `>= 20s` cooldown, hard cap of `2` auto-resends per page session, then escalates to `manual_required`. Dangerous buttons (`Sign out`, `Delete`, `Cancel`, ...) and the pill's own controls are never matched; repeated submission of failed codes stays blocked by `isCodeRejected` / `submissionCounts`.
- **Observability**: pill states `race_guarded` / `resend_sent` / `waiting_new_code` / `manual_required`; `diagnosePageDom().race_guard` (login request, effective bound, candidate verdicts, resend budget, last failure) powers the Popup "Login Attempt / Race Guard" inspector block; `/api/diagnose?since_time=` reports `excluded_by_since_time_count` with an explicit reason.

### 9. Strict Email-Only DOM Gating & UI Observability ("能读、能试、能调")
- **Priority Gates A/B/C/D in `isDisqualifiedInput(el)`**: Evaluated strictly before `maxlength="1"`, `autocomplete="one-time-code"`, or `data-input-otp="true"` shortcuts so Credit/Debit Card forms (CVV / `Security code*` on LinkedIn Checkout), Authenticator App (TOTP / Google Authenticator / 1Password / Passkey) modals, Phone/SMS login or verification prompts (`sms_only_field`, `sms_only_companion_field` when a sibling phone number input is present in the enclosing login panel such as Xiaohongshu's `手机号登录` modal, and `sms_only_context` unconditionally because Spark Mail & Apple Mail have zero phone SMS capability), graphic captchas (`图形验证码`), and `type="email"` fields never falsely trigger the Email OTP floating pill.
- **Passwordless Email-OTP Step 1 & Self-Hosted Subdomain Reconciliation**: `findEmailInput()` detects passwordless email login steps (Step 1) across SPA client-side redirects and Auth0 Lock v11 cards, while `detectPageBrandHint()` + `get_domain_tokens()` + `_expand_phonetic_brand_variants()` reconcile self-hosted subdomains (`multika.*`) with third-party SMTP relay senders and phonetic brand variants (`Multica`).
- **Auth0 Lock v11, Hosted IdP Target Resolution & Visibility/Overlay Hygiene**: `detectTargetDomain()` / `resolve_target_domain()` resolve top-level hosted OAuth/IdP login pages (`auth0.com`, `clerk.accounts.dev`, `amazoncognito.com`, `okta.com`, etc.) to their public `redirect_uri` / `document.referrer` app domain (`domain_source` reported in `diagnosePageDom()` and Popup Inspector), while stripping `<style>`/`<script>` blocks before `domain_matches()` so CDN font URLs never cross-match tenants and keeping `diagnose()` full-body fetch gating aligned with `_get_otp_from_sqlite()`. `findOtpInputs()` detects Auth0 Lock `name="vcode"` / `.auth0-lock-input-code` / `placeholder="your code"` only in email context while keeping SMS variants blocked by Gate C3; `MutationObserver` observes `style`/`class`/`hidden`/`aria-hidden` attribute flips with a 150ms throttle; `#spark-otp-pill-container` uses `z-index: 2147483647` above Auth0 Lock's `z-index: 1000000` overlay; and `background.js` / `content.js` handle `pagehide` / `pageshow` + `chrome.runtime.lastError` on BFCache disconnects.
- **Diagnostic-First SSOT (`diagnoseDomInput`, `diagnoseSyntheticSample`, `diagnosePageDom`)**: Shared across Chrome Extension Popup, Tampermonkey Userscript, Python CLI (`spark-otp diagnose --dom-sample`), and HTTP bridge (`GET /api/diagnose?dom_sample=...`).

### Strict subject rules

`RuleDefinition.strict_subject_only` reserves the configured site and full login subject for exact matching. The extractor checks the normalized site, sender and subject against the rule in `spark_otp/config.py`. Only the subject supplies the code. The shortest of the message TTL, configured maximum age and rule TTL applies. The client requires an unmasked account and positive finite `since_time`, excludes other recipients and disables expired fallback. SQLite misses for these rules skip full-thread retrieval. Diagnostics reject malformed strict-site addresses before opening a mailbox. A failed strict lookup cannot retry with fewer filters.

Local telemetry records time, duration, result, known endpoint and configured site and service labels. Unknown domains and services are omitted or null. Legacy account, masked code and error fields stay null. Metrics omit the log path. The optional error sink receives a fixed message without request context or exceptions.

The extension and userscript route SSE and JSON hits to the shared `acceptCandidate`. It checks page and account binding, requires a unique visible field or segmented row and reads the value back before reporting success. An unmounted field leaves a later render free to retry. The extension checks settings again before delayed submission. Both clients keep code values in memory and save a bounded list of completed message IDs in tab session storage, including when auto-submit is off. Run `python3 -B scripts/sync_engine.py` after shared engine changes and verify with `--check`.

## Module Map
- `spark_otp/extractor.py`: Zero-LLM deterministic regex parsing engine with TTL validation and future timestamp rejection.
- `spark_otp/spark_client.py`: Dual-engine client combining Tier 0 SQLite direct read with Tier 1 CLI fallback, recency-aware account sorting, and query exclusion.
- `spark_otp/server.py`: Standard library HTTP & SSE bridge daemon on port 9428 exposing REST, SSE stream, OpenAPI, and JSON Schema.
- `spark_otp/contracts.py`: OpenAPI 3.0.3 and JSON Schema contract definitions.
- `spark_otp/telemetry.py`: Privacy-masked latency percentiles, hit rates, and rotating audit logging.
- `spark_otp/config.py`: Service detection rules, regex patterns, and environment configuration (`SPARK_OTP_SQLITE_PATH`, `SPARK_OTP_PORT`).
- `spark_otp/cli.py`: Unified CLI (`get`, `serve`, `watch`, `accounts`, `health`, `diagnose --since-time`, `sync`).
- `extension/`: Chrome Extension (Manifest V3) content script, floating pill UI, and popup with reactive storage sync.
- `userscript/`: Standalone Violentmonkey / Tampermonkey userscript maintaining 100% feature parity with the extension.

## Data And Storage
- **Source of Truth**: macOS Spark Desktop local mailbox CoreData cache (`messages.sqlite`).
- **Local Bridge**: In-memory ephemeral evaluation, zero disk persistence of credentials.
- **Session Blacklist + Race Guard State**: Domain-scoped `sessionStorage` (`spark_otp_auth_<domain>`) tracking `failedCodes`, `failedMessageIds`, `lastFailedAt` to prevent submission loops, plus the login-attempt timeline `loginRequestAt` / `loginRequestSource` / `lastResendAt` / `resendCount` / `resendForFailedAt` / `lastResendReason` / `lastFailedReason` that derives the `since_time` lower bound.
- **Chrome Storage**: Port and auto-submit preferences in `chrome.storage.sync`.

## Runtime And Deployment
- Python 3.10+ standard library (zero external pip dependencies for daemon core).
- Managed via `./scripts/manage_daemon.sh {start|stop|restart|status}`.
- Default port 9428 (localhost only).
