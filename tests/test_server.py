"""
Contract tests for Spark OTP HTTP Server and Endpoints.
"""
import unittest
import threading
import time
import urllib.request
import json
from spark_otp.server import create_server
from spark_otp.models import OTPResult

class MockSparkClient:
    def __init__(self):
        self.mock_otp = OTPResult(
            code="123456",
            service="mock_service",
            domain="test.domain.com",
            callback_url="https://test.domain.com/callback",
            message_id="999",
            subject="Verification code for test.domain.com",
            sender="auth@test.domain.com",
            received_at="2026-09-07T12:00:00",
            expires_at="2026-09-07T12:10:00",
            is_expired=False,
            time_remaining_seconds=500
        )

    def is_available(self) -> bool:
        return True

    def get_accounts(self):
        return ["alex.turner@example.com", "dev.team@example.com"]

    def get_latest_otp(self, domain=None, max_age_seconds=None, account=None, exclude_codes=None, exclude_message_ids=None, since_time=None, **kwargs):
        if domain == "error.test":
            raise RuntimeError("Spark CLI timeout")
        if domain == "wrong.domain.com":
            return None
        if account == "nonexistent@example.com":
            return None
        if exclude_codes and self.mock_otp.code in exclude_codes:
            return None
        if exclude_message_ids and self.mock_otp.message_id in exclude_message_ids:
            return None
        if domain == "expired.domain.com":
            if kwargs.get("allow_expired") or kwargs.get("fallback_expired"):
                return OTPResult(
                    code="998877",
                    service="expired_service",
                    domain="expired.domain.com",
                    callback_url=None,
                    message_id="1001",
                    subject="Expired OTP",
                    sender="auth@expired.domain.com",
                    received_at="2026-09-07T12:00:00",
                    expires_at="2026-09-07T12:10:00",
                    is_expired=True,
                    time_remaining_seconds=0
                )
            return None
        self.last_account = account
        self.last_kwargs = dict(kwargs)
        return self.mock_otp

    def diagnose(self, target="", account=None, allow_expired=False, strict_account=False, **kwargs):
        return {
            "query": {
                "target": target,
                "domain": target,
                "account": account,
                "allow_expired": allow_expired,
                "strict_account": strict_account,
                "diagnosed_at": "2026-10-07T12:00:00"
            },
            "environment": {
                "spark_bin": "/usr/local/bin/spark",
                "spark_cli_available": True,
                "sqlite_available": True,
                "cache_sqlite_available": True,
                "accounts_count": 2
            },
            "candidates_count": 1,
            "candidates": [
                {
                    "message_id": "999",
                    "subject": "Verification code",
                    "sender": "auth@test.domain.com",
                    "recipient": account or "alex.turner@example.com",
                    "status": "VALID_ACTIVE",
                    "extracted_code": "123456"
                }
            ],
            "resolved_otp": self.mock_otp.to_dict(),
            "verdict": "SUCCESS: Active code resolved",
            "recommendation": "Autofill ready to proceed."
        }

class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock_client = MockSparkClient()
        cls.server = create_server(host="127.0.0.1", port=0, client=cls.mock_client)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_health_endpoint(self):
        url = f"http://127.0.0.1:{self.port}/api/health"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["spark_available"])

    def test_otp_endpoint_success(self):
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["otp"]["code"], "123456")

    def test_otp_endpoint_not_found(self):
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=wrong.domain.com"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertFalse(data["success"])
        self.assertIsNone(data.get("otp"))

    def test_cors_headers(self):
        url = f"http://127.0.0.1:{self.port}/api/health"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.headers.get("Access-Control-Allow-Origin"), "*")

    def test_accounts_endpoint(self):
        url = f"http://127.0.0.1:{self.port}/api/accounts"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["count"], 2)
        self.assertIn("alex.turner@example.com", data["accounts"])
        self.assertIn("dev.team@example.com", data["accounts"])

    def test_otp_endpoint_account_param(self):
        # Valid account
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account=alex.turner@example.com"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["otp"]["code"], "123456")

        # Nonexistent account
        url_none = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account=nonexistent@example.com"
        req_none = urllib.request.urlopen(url_none)
        self.assertEqual(req_none.status, 200)
        data_none = json.loads(req_none.read().decode("utf-8"))
        self.assertFalse(data_none["success"])

    def test_kuma_heartbeat_worker_graceful(self):
        from spark_otp.server import start_kuma_heartbeat
        # Test that start_kuma_heartbeat starts thread and handles unreachable URL gracefully
        start_kuma_heartbeat("http://127.0.0.1:19999/nonexistent", interval=1)
        time.sleep(0.1)

    def test_telemetry_endpoint(self):
        url = f"http://127.0.0.1:{self.port}/api/telemetry"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertIn("telemetry", data)
        self.assertIn("avg_latency_ms", data["telemetry"])
        self.assertIn("hit_rate_pct", data["telemetry"])

        # /api/metrics alias
        url_metrics = f"http://127.0.0.1:{self.port}/api/metrics"
        req_metrics = urllib.request.urlopen(url_metrics)
        self.assertEqual(req_metrics.status, 200)

    def test_logs_endpoint(self):
        url = f"http://127.0.0.1:{self.port}/api/logs?limit=10"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertIn("logs", data)
        self.assertIsInstance(data["logs"], list)

    def test_otp_endpoint_metrics(self):
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com"
        req = urllib.request.urlopen(url)
        data = json.loads(req.read().decode("utf-8"))
        self.assertIn("metrics", data)
        self.assertIn("duration_ms", data["metrics"])
        self.assertGreaterEqual(data["metrics"]["duration_ms"], 0.0)

    def test_telemetry_otp_specific_metrics(self):
        url = f"http://127.0.0.1:{self.port}/api/telemetry"
        req = urllib.request.urlopen(url)
        data = json.loads(req.read().decode("utf-8"))
        t = data["telemetry"]
        self.assertIn("otp_hit_rate_pct", t)
        self.assertIn("otp_avg_latency_ms", t)
        self.assertIn("otp_total", t)

    def test_stream_client_disconnect_clean_exit(self):
        """Test that client abrupt disconnect from SSE stream does not raise unhandled exception."""
        url = f"http://127.0.0.1:{self.port}/api/stream?domain=test.domain.com"
        req = urllib.request.urlopen(url)
        # Read the first event line then immediately close socket
        line = req.readline()
        self.assertTrue(len(line) > 0)
        req.close()  # abrupt socket close triggering BrokenPipeError/ConnectionResetError/OSError

    def test_otp_endpoint_exception_handling(self):
        """Test that server gracefully handles client exceptions with HTTP 500 and records error telemetry."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=error.test"
        try:
            urllib.request.urlopen(url)
            self.fail("Expected HTTPError 500")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 500)
            body = json.loads(err.read().decode("utf-8"))
            self.assertFalse(body["success"])
            self.assertIn("Spark CLI timeout", body["error"])

    def test_otp_endpoint_exclude_codes(self):
        """Test that /api/otp respects exclude_codes parameter."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&exclude_codes=123456"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertFalse(data["success"])
        self.assertIn("No valid OTP found", data["message"])

    def test_stream_endpoint_exclude_codes(self):
        """Test that /api/stream excludes bad codes and sends keepalive."""
        url = f"http://127.0.0.1:{self.port}/api/stream?domain=test.domain.com&exclude_codes=123456"
        req = urllib.request.urlopen(url, timeout=3)
        self.assertEqual(req.status, 200)
        line = req.readline().decode("utf-8")
        self.assertIn(": keepalive", line)
        req.close()

    def test_stream_endpoint_exclude_message_ids(self):
        """Test that /api/stream excludes bad message IDs and sends keepalive."""
        url = f"http://127.0.0.1:{self.port}/api/stream?domain=test.domain.com&exclude_message_ids=999"
        req = urllib.request.urlopen(url, timeout=3)
        self.assertEqual(req.status, 200)
        line = req.readline().decode("utf-8")
        self.assertIn(": keepalive", line)
        req.close()

    def test_otp_endpoint_allow_expired_fallback(self):
        """Test that /api/otp falls back to expired OTP if domain requested and no fresh OTP exists."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=expired.domain.com"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["otp"]["code"], "998877")
        self.assertTrue(data["otp"]["is_expired"])

    def test_otp_endpoint_explicit_allow_expired(self):
        """Test that /api/otp respects explicit allow_expired=true parameter."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=expired.domain.com&allow_expired=true"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["otp"]["code"], "998877")
        self.assertTrue(data["otp"]["is_expired"])

    def test_stream_endpoint_allow_expired_fallback(self):
        """Test that /api/stream streams expired OTP when domain is queried."""
        url = f"http://127.0.0.1:{self.port}/api/stream?domain=expired.domain.com"
        req = urllib.request.urlopen(url, timeout=3)
        self.assertEqual(req.status, 200)
        event_line = req.readline().decode("utf-8").strip()
        self.assertEqual(event_line, "event: otp")
        data_line = req.readline().decode("utf-8").strip()
        self.assertTrue(data_line.startswith("data: "))
        payload = json.loads(data_line[6:])
        self.assertEqual(payload["code"], "998877")
        self.assertTrue(payload["is_expired"])
        req.close()

    def test_otp_endpoint_allow_expired_zero_disables_fallback(self):
        """Test that /api/otp?domain=...&allow_expired=0 strictly suppresses expired fallback."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=expired.domain.com&allow_expired=0"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertFalse(data["success"])
        self.assertIsNone(data.get("otp"))

    def test_otp_endpoint_strict_account_forwarding(self):
        """Test that /api/otp forwards strict_account=1 to client.get_latest_otp."""
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account=alex.turner@example.com&strict_account=1"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertTrue(getattr(self.mock_client, "last_kwargs", {}).get("strict_account"))

    def test_endpoints_sanitize_glued_account_suffixes(self):
        """Malformed DOM-concatenated accounts (e.g. '.com' + 'Verification') must be sanitized across /api/otp, /api/stream, and /api/diagnose."""
        base_acc = "alex.turner@example.com"
        missing_acc = "nonexistent@example.com"

        # 1. /api/otp
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account={base_acc}Verification&strict_account=1"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(self.mock_client.last_account, base_acc)
        self.assertTrue(self.mock_client.last_kwargs.get("strict_account"))

        # Verify dot-glued suffix also sanitizes cleanly
        url_dot = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account={base_acc}.Enter&strict_account=1"
        req_dot = urllib.request.urlopen(url_dot)
        self.assertEqual(req_dot.status, 200)
        self.assertEqual(self.mock_client.last_account, base_acc)

        # Verify nonexistent glued account still resolves to nonexistent@example.com (no false match)
        url_bad = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account={missing_acc}Verification&strict_account=1"
        req_bad = urllib.request.urlopen(url_bad)
        data_bad = json.loads(req_bad.read().decode("utf-8"))
        self.assertFalse(data_bad["success"])

        # 2. /api/diagnose
        url_diag = f"http://127.0.0.1:{self.port}/api/diagnose?target=test.domain.com&account={base_acc}VERIFICATION&strict_account=1"
        req_diag = urllib.request.urlopen(url_diag)
        data_diag = json.loads(req_diag.read().decode("utf-8"))
        self.assertEqual(data_diag["query"]["account"], base_acc)
        self.assertTrue(data_diag["query"]["strict_account"])

        # 3. /api/stream
        url_stream = f"http://127.0.0.1:{self.port}/api/stream?domain=test.domain.com&account={base_acc}Enter&strict_account=1"
        req_stream = urllib.request.urlopen(url_stream, timeout=3)
        event_line = req_stream.readline().decode("utf-8").strip()
        self.assertEqual(event_line, "event: otp")
        req_stream.close()
        self.assertEqual(self.mock_client.last_account, base_acc)

    def test_diagnose_endpoint_success(self):
        """Test that /api/diagnose returns 200 with complete audit trail and metrics."""
        url = f"http://127.0.0.1:{self.port}/api/diagnose?domain=test.domain.com"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        self.assertEqual(req.headers.get("Content-Type"), "application/json")
        self.assertEqual(req.headers.get("Access-Control-Allow-Origin"), "*")
        data = json.loads(req.read().decode("utf-8"))

        self.assertIn("query", data)
        self.assertEqual(data["query"]["domain"], "test.domain.com")
        self.assertIn("environment", data)
        self.assertTrue(data["environment"]["sqlite_available"])
        self.assertIn("candidates", data)
        self.assertEqual(data["candidates_count"], 1)
        self.assertIn("verdict", data)
        self.assertIn("metrics", data)
        self.assertIn("duration_ms", data["metrics"])
        self.assertIsNotNone(data["resolved_otp"])
        self.assertEqual(data["resolved_otp"]["code"], "123456")

    def test_diagnose_endpoint_parameters(self):
        """Test that /api/diagnose handles query params (target, account, allow_expired)."""
        url = f"http://127.0.0.1:{self.port}/api/diagnose?target=test.domain.com&account=alex.turner@example.com&allow_expired=true"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))

        self.assertEqual(data["query"]["target"], "test.domain.com")
        self.assertEqual(data["query"]["account"], "alex.turner@example.com")
        self.assertTrue(data["query"]["allow_expired"])

    def test_diagnose_endpoint_strict_account_forwarding(self):
        """Test that /api/diagnose forwards strict_account=1 to client.diagnose."""
        url = f"http://127.0.0.1:{self.port}/api/diagnose?target=test.domain.com&account=alex.turner@example.com&strict_account=1"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertTrue(data["query"]["strict_account"])

    def test_diagnose_endpoint_client_without_diagnose(self):
        """Test fallback error response when client lacks diagnose capability."""
        orig_diag = MockSparkClient.diagnose
        del MockSparkClient.diagnose
        try:
            url = f"http://127.0.0.1:{self.port}/api/diagnose?domain=test.domain.com"
            req = urllib.request.urlopen(url)
            self.assertEqual(req.status, 200)
            data = json.loads(req.read().decode("utf-8"))
            self.assertFalse(data["success"])
            self.assertIn("error", data)
        finally:
            MockSparkClient.diagnose = orig_diag

    def test_endpoints_preserve_masked_account_wildcards(self):
        """Masked account hints like `1**********@g****.c**` must preserve `*` through /api/otp and /api/diagnose."""
        masked = "1**********@g****.c**"
        url = f"http://127.0.0.1:{self.port}/api/otp?domain=test.domain.com&account={masked}&strict_account=1"
        req = urllib.request.urlopen(url)
        self.assertEqual(req.status, 200)
        self.assertEqual(self.mock_client.last_account, masked)

        url_diag = f"http://127.0.0.1:{self.port}/api/diagnose?target=test.domain.com&account={masked}&strict_account=1"
        req_diag = urllib.request.urlopen(url_diag)
        data_diag = json.loads(req_diag.read().decode("utf-8"))
        self.assertEqual(data_diag["query"]["account"], masked)

    def test_stream_records_single_miss_on_close_without_hit(self):
        """When /api/stream closes without ever resolving an OTP, it records a single miss telemetry event."""
        from spark_otp.telemetry import telemetry
        before_events = list(telemetry.get_metrics()["recent_events"])
        before_misses = sum(
            1 for e in before_events if e["endpoint"] == "/api/stream" and e["status"] == "miss" and e["domain"] == "wrong.domain.com"
        )
        url = f"http://127.0.0.1:{self.port}/api/stream?domain=wrong.domain.com"
        req = urllib.request.urlopen(url, timeout=3)
        line = req.readline().decode("utf-8")
        self.assertIn(": keepalive", line)
        req.close()
        # Wait for the next keepalive write (2s poll) to observe client disconnect and execute finally block
        found = False
        for _ in range(30):
            after_events = list(telemetry.get_metrics()["recent_events"])
            after_misses = sum(
                1 for e in after_events if e["endpoint"] == "/api/stream" and e["status"] == "miss" and e["domain"] == "wrong.domain.com"
            )
            if after_misses > before_misses:
                found = True
                break
            time.sleep(0.15)
        self.assertTrue(found, "Expected /api/stream to record a single miss telemetry event after disconnect without hit")

if __name__ == "__main__":
    unittest.main()

