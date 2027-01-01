"""Synthetic passwordless login regression through the local bridge."""
from datetime import datetime
import json
import threading
from urllib.parse import urlencode
from urllib.request import urlopen

import pytest

from spark_otp.config import config
from spark_otp.server import create_server
from spark_otp.spark_client import SparkClient
from tests.test_sqlite_backend import create_mock_spark_sqlite, insert_mock_message

ACCOUNT = "reader@example.org"
SITE = "mobbin.com"
SENDER = f"Mobbin <synthetic-fixture@{SITE}>"
CODE = "0123456789"
SUBJECT = f"Your temporary Mobbin login code is {CODE}"


@pytest.fixture
def mailbox(tmp_path, monkeypatch):
    db = tmp_path / "messages.sqlite"
    create_mock_spark_sqlite(db)
    monkeypatch.setattr(config, "apple_mail_enabled", False)
    monkeypatch.setattr(config, "telemetry_enabled", False)
    monkeypatch.setattr(config, "uptime_kuma_push_url", None)
    client = SparkClient(sqlite_path=str(db), spark_bin="/usr/bin/false")
    monkeypatch.setattr(client, "fetch_thread", lambda *_: pytest.fail("Unexpected full-thread lookup"))
    stamp = int(datetime.now().timestamp())

    def deliver(pk=1, age=1, sender=SENDER, to=ACCOUNT, subject=SUBJECT, body=""):
        insert_mock_message(db, pk, sender, to, subject, body, stamp - age)

    return client, deliver, dict(domain=SITE, account=ACCOUNT, strict_account=True,
                                 since_time=stamp - 4, allow_expired=False)


def test_mobbin_bridge(mailbox):
    client, deliver, query = mailbox
    deliver(age=5)
    server = create_server(port=0, client=client)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def lookup(**extra):
        url = f"http://127.0.0.1:{server.server_port}/api/otp?" + urlencode(query | extra)
        with urlopen(url, timeout=3) as response:
            return json.load(response)

    try:
        assert not lookup()["success"]
        deliver(pk=2)
        deliver(pk=3, age=0, to="other@example.org", subject=SUBJECT.replace(CODE, "1111122222"))
        result = lookup()
        assert result["success"]
        otp = result["otp"]
        assert (otp["code"], otp["message_id"], otp["service"]) == (CODE, "2", "mobbin_login")
        assert not otp["is_expired"] and not otp["callback_url"]
        assert not lookup(exclude_codes=CODE)["success"]
        assert not lookup(exclude_message_ids="2")["success"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize("message,query", [
    ({"sender": f"Mobbin <synthetic-fixture@{SITE}.example.org>"}, {}),
    ({"sender": f"synthetic-fixture@{SITE} <login@example.org>"}, {}),
    ({"to": "other@example.org"}, {}),
    ({"to": "other@example.org"}, {"strict_account": False}),
    ({}, {"since_time": None}),
    ({}, {"since_time": float("nan")}),
    ({}, {"account": "r***@example.org"}),
    ({}, {"domain": "mobbin.example.org", "brand_hint": "Mobbin"}),
    ({}, {"domain": "mobbin.com.example.org"}),
    ({}, {"account": None}),
    ({"age": 601}, {"since_time": 1}),
    ({"age": 61, "body": "This code expires in 1 minute."}, {"since_time": 1}),
    ({"age": 31}, {"since_time": 1, "max_age_seconds": 30}),
    ({"subject": f"Your Mobbin order is {CODE}"}, {}),
    ({"subject": SUBJECT + "0"}, {}),
    ({"subject": "Your temporary Mobbin login code is pending", "body": f"Order: {CODE}"}, {}),
    ({"subject": "Order", "sender": "shop@example.org",
      "body": f"From: {SENDER}\nSubject: {SUBJECT}"}, {}),
])
def test_mobbin_rejects(mailbox, message, query):
    client, deliver, defaults = mailbox
    deliver(**message)
    assert client.get_latest_otp(**(defaults | query)) is None


def test_mobbin_diagnosis_uses_same_scope(mailbox):
    client, deliver, query = mailbox
    deliver()
    deliver(pk=2, to="other@example.org")
    report = client.diagnose(target=SITE, account=ACCOUNT, since_time=query["since_time"])
    assert report["query"]["strict_account"]
    assert report["candidates_count"] == 1
    assert report["candidates"][0]["rule_matched"] == "mobbin_login"
    assert report["resolved_otp"]["message_id"] == "1"


def test_mobbin_logs_omit_private_fields(tmp_path):
    from spark_otp.telemetry import TelemetryManager

    manager = TelemetryManager(log_file_path=str(tmp_path / "test.jsonl"))
    for endpoint in ("/api/stream", "/api/otp"):
        event = manager.record(endpoint, 1, "hit", domain=SITE, account=ACCOUNT,
                               service="mobbin_login", code=CODE)
        assert event.status == "hit" and event.service == "mobbin_login"
        assert event.account is None and event.code_masked is None


@pytest.mark.parametrize("mode", [
    "early", "late", "gap", "ambiguous", "hidden", "partial", "full", "reject", "noop",
    "mixed", "transparent", "inert", "toggle", "same", "switch", "reload",
    "overlay", "focus", "delayed", "disable", "user-early", "user-partial", "user-switch", "user-reject",
])
def test_mobbin_webview(mailbox, mode):
    """Load both release scripts in disposable WebKit. Stub only Chrome messaging/storage."""
    import os
    from pathlib import Path
    import time

    if os.environ.get("SPARK_OTP_WEBKIT_TEST") != "1":
        pytest.skip("opt in on macOS with PyObjC using SPARK_OTP_WEBKIT_TEST=1")
    import AppKit
    import Foundation
    import objc

    objc.loadBundle("WebKit", globals(), bundle_path="/System/Library/Frameworks/WebKit.framework",
                    scan_classes=False)
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(2)
    cfg = objc.lookUpClass("WKWebViewConfiguration").new()
    cfg.setWebsiteDataStore_(objc.lookUpClass("WKWebsiteDataStore").nonPersistentDataStore())
    cfg.preferences().setInactiveSchedulingPolicy_(2)  # WKInactiveSchedulingPolicyNone (offscreen timers)
    view = objc.lookUpClass("WKWebView").alloc().initWithFrame_configuration_(((0, 0), (680, 540)), cfg)
    client, _, _ = mailbox
    server = create_server(port=0, client=client)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    userscript = mode.startswith("user-")
    mode = mode.removeprefix("user-")
    root = Path(__file__).resolve().parents[1] / "extension"
    template = Path(__file__).with_name("mobbin_login.html").read_text()
    options = dict(serverPort=server.server_port, defaultEmail=ACCOUNT)
    if mode in ("late", "reload"):
        options["autoSubmit"] = False
    release = root.parent / "userscript/spark-otp.user.js" if userscript else root / "content.js"
    html = (template.replace("IS_USER", json.dumps(userscript)).replace("PORT_NUMBER", str(server.server_port))
            .replace("TEST_OPTIONS", json.dumps(options)).replace("TEST_MODE", json.dumps(mode))
            .replace("BACKGROUND_JS", (root / "background.js").read_text())
            .replace("CONTENT_JS", release.read_text()))

    def run_loop(seconds):
        # Keep the nonpersistent, offscreen document active during the render cycle.
        view.evaluateJavaScript_completionHandler_("void 0", None)
        Foundation.NSRunLoop.currentRunLoop().runUntilDate_(
            Foundation.NSDate.dateWithTimeIntervalSinceNow_(seconds))

    try:
        # Local bytes with a synthetic base URL, never navigate to a live site.
        view.loadHTMLString_baseURL_(html, Foundation.NSURL.URLWithString_("http://mobbin.com/login"))
        deadline = time.monotonic() + 12
        phase = "waiting" if mode == "late" else "requested"
        while view.title() not in (phase, "broken") and time.monotonic() < deadline:
            run_loop(0.05)
        assert view.title() == phase
        insert_mock_message(client.sqlite_path, 5, SENDER, ACCOUNT, SUBJECT, "", int(time.time()))
        if mode != "late":
            view.evaluateJavaScript_completionHandler_("render()", None)
        while not str(view.title()).startswith("{") and time.monotonic() < deadline:
            run_loop(0.1)
        assert str(view.title()).startswith("{"), view.title()
        result = json.loads(str(view.title()))
        expected = int(mode in ("early", "late", "gap", "inert", "same", "toggle", "delayed", "reload"))
        assert not result["persisted"] and result["sameRequest"], result
        assert result["found"] == bool(expected) and not result["offersFill"], result
        if mode in ("switch", "reject", "noop", "focus", "disable"):
            assert result["hits"], result
        assert result["writes"] == (1 if mode in ("reject", "noop") else expected), result
        assert result["correct"] == bool(expected), result
        assert result["submits"] == (expected if mode not in ("late", "toggle", "delayed", "reload") else 0), result
        assert result["unsafe"] == 0, result
        if expected:
            assert result["bound"] and result["hits"], result
            assert result["refreshed"] or userscript, result
        else:
            assert not result["refreshed"] and not result["submitted"], result
        if mode == "reload":
            again = html.replace("const secondLoad = false", "const secondLoad = true")
            view.loadHTMLString_baseURL_(again, Foundation.NSURL.URLWithString_("http://mobbin.com/login"))
            run_loop(0.3)
            while not str(view.title()).startswith("{") and time.monotonic() < deadline:
                run_loop(0.1)
            replay = json.loads(str(view.title()))
            assert replay["hits"] and not replay["writes"] and not replay["submits"], replay
        if mode == "late":
            assert result["event"], result
    finally:
        view.stopLoading()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize("account", [None, "reader", "reader@", "@example.org", "reader@@example.org",
                                      "reader@example", "r***@example.org", "reader@example.org extra"])
def test_invalid_account_stops_before_lookup(mailbox, monkeypatch, account):
    client, _, query = mailbox
    for method in ("_find_sqlite_db", "_find_cache_sqlite_db", "get_accounts", "get_latest_otp"):
        monkeypatch.setattr(client, method, lambda *a, **kw: pytest.fail("Mailbox opened"))
    report = client.diagnose(target=SITE, account=account, since_time=query["since_time"])
    assert report["verdict"].startswith("INVALID_ACCOUNT")
    assert not report["candidates"] and not report["resolved_otp"]


def test_private_telemetry_allowlist(tmp_path, monkeypatch):
    from spark_otp.telemetry import TelemetryManager

    manager = TelemetryManager(log_file_path=str(tmp_path / "events.jsonl"))
    sink = []
    monkeypatch.setattr(manager, "_append_to_disk", lambda event: sink.append(event.to_dict()))
    marker = "fixture-private"
    nested = "https://tenant.auth0.com/login?" + urlencode({
        "redirect_uri": "https://mobbin.com/login?state=" + marker})
    for site in [nested, "https://mobbin.com/login?" + urlencode({"next": nested}), SITE]:
        manager.record("/api/stream", 1, "error", domain=site, account=ACCOUNT,
                       service="mobbin_login", code=CODE, error=nested)
    manager.record(nested, 1, marker, service=nested)
    serialized = json.dumps([sink, manager.get_metrics(), manager.get_recent_logs()])
    for unsafe in [marker, ACCOUNT, "redirect_uri", "01***9", str(tmp_path)]:
        assert unsafe not in serialized
    assert sink[0]["service"] == "mobbin_login" and sink[0]["status"] == "error"


def test_bridge_private_failure_is_not_retried_or_logged(mailbox, monkeypatch, capsys):
    from urllib.error import HTTPError
    from spark_otp.telemetry import telemetry

    client, _, query = mailbox
    calls = []
    marker = "fixture-private"
    target = "https://tenant.auth0.com/login?" + urlencode({
        "redirect_uri": f"https://{SITE}/login?state={marker}"})

    def fail(**kwargs):
        calls.append(True)
        raise TypeError(target)

    monkeypatch.setattr(client, "diagnose", fail)
    monkeypatch.setattr(client, "get_latest_otp", fail)
    server = create_server(port=0, client=client)
    monkeypatch.setattr(telemetry, "enabled", True)
    monkeypatch.setattr(telemetry, "_append_to_disk", lambda event: None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for endpoint in ("otp", "diagnose"):
            calls.clear()
            url = f"http://127.0.0.1:{server.server_port}/api/{endpoint}?" + urlencode(query | {"domain": target})
            with pytest.raises(HTTPError) as raised:
                urlopen(url, timeout=3)
            assert raised.value.code == 500
            assert marker not in raised.value.read().decode()
            assert len(calls) == 1
        logs = telemetry.get_recent_logs(2)
        assert all(event["status"] == "error" for event in logs)
        assert marker not in json.dumps(logs) + str(capsys.readouterr())
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_hosted_diagnosis_does_not_echo_redirect(mailbox):
    client, _, query = mailbox
    target = "https://tenant.auth0.com/login?" + urlencode({
        "redirect_uri": f"https://{SITE}/login?state=fixture-private"})
    report = client.diagnose(target=target, account=ACCOUNT, since_time=query["since_time"])
    assert report["query"]["domain"] == SITE
    assert "fixture-private" not in json.dumps(report)


@pytest.mark.parametrize("invalid", ["reader", "reader@", "reader@@example.org", "reader@example"])
def test_malformed_account_cannot_start_a_diagnostic_scan(mailbox, monkeypatch, invalid):
    client, _, _ = mailbox
    monkeypatch.setattr(client, "_find_sqlite_db", lambda: pytest.fail("Mailbox opened"))
    report = client.diagnose(target="example.org", account=invalid)
    assert report["verdict"].startswith("INVALID_ACCOUNT")
