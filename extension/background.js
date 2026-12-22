/**
 * Spark OTP Autofill - Manifest V3 Background Service Worker
 * Executes localhost daemon HTTP requests from the privileged extension origin,
 * bypassing page-level Content-Security-Policy (CSP) and Chrome Private Network Access (PNA)
 * loopback restrictions on HTTPS origins.
 */

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || typeof msg !== "object") return false;

  if (msg.type === "SPARK_OTP_PROXY_FETCH" && typeof msg.url === "string") {
    // Security gate: only proxy requests targeting local Spark OTP daemon (127.0.0.1 or localhost)
    try {
      const parsed = new URL(msg.url);
      if (parsed.hostname !== "127.0.0.1" && parsed.hostname !== "localhost") {
        sendResponse({ ok: false, status: 403, error: "Forbidden host" });
        return false;
      }
    } catch (e) {
      sendResponse({ ok: false, status: 400, error: "Invalid URL" });
      return false;
    }

    fetch(msg.url, { cache: "no-store" })
      .then(async (res) => {
        const data = await res.json().catch(() => null);
        sendResponse({ ok: res.ok, status: res.status, data });
      })
      .catch((err) => {
        sendResponse({ ok: false, status: 0, error: String(err) });
      });
    return true; // Keep message channel open for async response
  }

  return false;
});

// Live OTP stream relay. A content script that opens EventSource("http://127.0.0.1:9428/...") itself
// makes Chrome ask the visitor for Local Network Access on every page with an OTP field (measured
// 2026-11-30: the prompt handed automated browser sessions to the user at each email-code step).
// The service worker holds the stream instead and forwards SSE frames over a port.
function parseSseFrames(buffer) {
  const text = buffer.replace(/\r\n/g, "\n");
  const events = [];
  let rest = text;
  let idx;
  while ((idx = rest.indexOf("\n\n")) !== -1) {
    const frame = rest.slice(0, idx);
    rest = rest.slice(idx + 2);
    let event = "message";
    const data = [];
    for (const line of frame.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
    }
    if (data.length) events.push({ event, data: data.join("\n") });
  }
  return { events, rest };
}

function isDaemonUrl(url) {
  try {
    const h = new URL(url).hostname;
    return h === "127.0.0.1" || h === "localhost";
  } catch (e) {
    return false;
  }
}

chrome.runtime.onConnect.addListener((port) => {
  if (port.name !== "spark-otp-stream") return;
  const ctrl = new AbortController();
  let disconnected = false;
  const safePost = (payload) => {
    if (disconnected || ctrl.signal.aborted) return;
    try { port.postMessage(payload); } catch (_) { disconnected = true; ctrl.abort(); }
  };
  port.onDisconnect.addListener(() => {
    void (chrome.runtime && chrome.runtime.lastError);
    disconnected = true;
    ctrl.abort();
  });
  port.onMessage.addListener(async (msg) => {
    if (!msg || typeof msg.url !== "string" || !isDaemonUrl(msg.url)) {
      safePost({ type: "error", reason: "forbidden_host" });
      return;
    }
    try {
      const res = await fetch(msg.url, { signal: ctrl.signal, cache: "no-store", headers: { Accept: "text/event-stream" } });
      if (!res.ok || !res.body) {
        safePost({ type: "error", reason: "http_" + res.status });
        return;
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parsed = parseSseFrames(buffer);
        buffer = parsed.rest;
        for (const ev of parsed.events) safePost({ type: "event", event: ev.event, data: ev.data });
      }
      safePost({ type: "error", reason: "closed" });
    } catch (e) {
      if (!ctrl.signal.aborted) {
        safePost({ type: "error", reason: String(e).slice(0, 120) });
      }
    }
  });
});
