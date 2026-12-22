"""The OTP stream never leaves the page as a request to 127.0.0.1.

Chrome's Local Network Access check prompts the visitor when a public page connects to a
loopback address. content.js used to open EventSource("http://127.0.0.1:9428/api/stream") itself,
so every site with an OTP field raised the prompt; on 2026-11-30 it handed automated browser
sessions to the user at each email-code step (4 times in one session). The background service
worker now holds the stream and relays SSE frames over a port.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONTENT = (REPO / "extension" / "content.js").read_text(encoding="utf-8")
BACKGROUND = (REPO / "extension" / "background.js").read_text(encoding="utf-8")


def test_page_never_connects_to_the_daemon_from_a_public_origin():
    sse = [m.start() for m in re.finditer(r"new EventSource\(", CONTENT)]
    assert len(sse) == 1, f"expected one guarded EventSource, found {len(sse)}"
    line = CONTENT[CONTENT.rfind("\n", 0, sse[0]) : CONTENT.find("\n", sse[0])]
    assert "isLocalPage()" in line, "EventSource must only open on a local page"
    direct = [m.start() for m in re.finditer(r"\bfetch\(url\b", CONTENT)]
    assert direct, "degenerate sample: no direct daemon fetch found to grade"
    for pos in direct:
        before = CONTENT[max(0, pos - 400) : pos]
        assert "if (!isLocalPage()) return" in before, "direct daemon fetch must be guarded by isLocalPage()"
    assert "openDaemonStream(streamUrl)" in CONTENT


def _node(js: str) -> dict:
    proc = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=str(REPO), timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_background_relays_split_crlf_frames_and_refuses_other_hosts():
    js = r"""
const vm = require("vm");
const src = __BG__;
let onConnect;
const posted = [];
const sandbox = {
  console, URL, TextDecoder, AbortController, setTimeout,
  chrome: { runtime: { onMessage: { addListener() {} }, onConnect: { addListener(fn) { onConnect = fn; } } } },
  fetch: async (url) => {
    const enc = new TextEncoder();
    const chunks = ["event: otp\r\ndata: {\"code\":\"12", "34\"}\r\n\r\nevent: ping\ndata: x\n\n", "data: tail-without-blank-line"];
    let i = 0;
    return { ok: true, status: 200, body: { getReader() { return { async read() { return i < chunks.length ? { value: enc.encode(chunks[i++]), done: false } : { done: true }; } }; } } };
  },
};
vm.createContext(sandbox);
vm.runInContext(src, sandbox);
function makePort(name) {
  const p = { name, sent: [], onMessage: { addListener(fn) { p.msg = fn; } }, onDisconnect: { addListener() {} }, postMessage(m) { p.sent.push(m); } };
  return p;
}
(async () => {
  const good = makePort("spark-otp-stream"); onConnect(good); await good.msg({ url: "http://127.0.0.1:9428/api/stream?d=x" });
  const bad = makePort("spark-otp-stream"); onConnect(bad); await bad.msg({ url: "https://evil.example/api" });
  console.log(JSON.stringify({ good: good.sent, bad: bad.sent }));
})();
""".replace("__BG__", json.dumps(BACKGROUND))
    out = _node(js)
    events = [m for m in out["good"] if m["type"] == "event"]
    assert events == [
        {"type": "event", "event": "otp", "data": '{"code":"1234"}'},
        {"type": "event", "event": "ping", "data": "x"},
    ], out["good"]
    assert out["good"][-1] == {"type": "error", "reason": "closed"}
    assert out["bad"] == [{"type": "error", "reason": "forbidden_host"}]


def test_content_stream_object_dispatches_events_and_reports_disconnect():
    start = CONTENT.index("  function isLocalPage() {")
    end = CONTENT.index("  function stopListening() {")
    js = r"""
const vm = require("vm");
const fns = __FNS__;
let port;
const sandbox = {
  location: { hostname: "accounts.example.com" },
  chrome: { runtime: { connect({ name }) {
    port = { name, sent: [], onMessage: { addListener(fn) { port.msg = fn; } }, onDisconnect: { addListener(fn) { port.dis = fn; } }, postMessage(m) { port.sent.push(m); }, disconnect() { port.disconnected = true; } };
    return port;
  } } },
  EventSource: function () { throw new Error("page must not open EventSource"); },
};
vm.createContext(sandbox);
vm.runInContext(fns + "; this.openDaemonStream = openDaemonStream;", sandbox);
const got = [];
const s = sandbox.openDaemonStream("http://127.0.0.1:9428/api/stream?d=x");
s.addEventListener("otp", (e) => got.push(e.data));
s.onerror = (e) => got.push("error:" + e.reason);
port.msg({ type: "event", event: "otp", data: "{\"code\":\"9\"}" });
port.dis();
const s2 = sandbox.openDaemonStream("http://127.0.0.1:9428/api/stream?d=y");
s2.onerror = () => got.push("should-not-fire-after-close");
s2.close(); port.dis();
console.log(JSON.stringify({ got, portName: port.name, firstUrl: port.sent[0], closed: port.disconnected === true }));
""".replace("__FNS__", json.dumps(CONTENT[start:end]))
    out = _node(js)
    assert out["got"] == ['{"code":"9"}', "error:disconnected"], out
    assert out["portName"] == "spark-otp-stream"
    assert out["firstUrl"] == {"url": "http://127.0.0.1:9428/api/stream?d=y"}
    assert out["closed"] is True


def test_bfcache_port_cleanup_reads_lasterror_and_listens_pagehide():
    assert 'window.addEventListener("pagehide"' in CONTENT
    assert 'window.addEventListener("pageshow"' in CONTENT
    assert "chrome.runtime.lastError" in BACKGROUND
    assert "chrome.runtime.lastError" in CONTENT[CONTENT.index("function openDaemonStream(") : CONTENT.index("function stopListening(")]

    js = r"""
const vm = require("vm");
const src = __BG__;
let onConnect;
let lastErrorReads = 0;
const sandbox = {
  console, URL, TextDecoder, AbortController, setTimeout,
  chrome: {
    runtime: {
      get lastError() { lastErrorReads++; return { message: "The page keeping the extension port is moved into back/forward cache" }; },
      onMessage: { addListener() {} },
      onConnect: { addListener(fn) { onConnect = fn; } },
    },
  },
  fetch: async () => { throw new Error("should not fetch after disconnect"); },
};
vm.createContext(sandbox);
vm.runInContext(src, sandbox);
let onDis;
const port = {
  name: "spark-otp-stream",
  onMessage: { addListener() {} },
  onDisconnect: { addListener(fn) { onDis = fn; } },
  postMessage() { throw new Error("Attempting to use a disconnected port object"); },
};
onConnect(port);
onDis();
console.log(JSON.stringify({ lastErrorReads }));
""".replace("__BG__", json.dumps(BACKGROUND))
    out = _node(js)
    assert out["lastErrorReads"] >= 1, out
