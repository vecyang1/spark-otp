/**
 * Spark OTP Autofill - Universal Content Script
 * Automatically connects to local spark-otp daemon (http://127.0.0.1:9428)
 * and detects/autofills verification codes across any website, service, or auth provider.
 */

(function () {
  const DEFAULT_PORT = 9428;
  const DEFAULT_EMAIL = "";

  let serverPort = DEFAULT_PORT;
  let autoSubmit = true;
  let autoEmail = false;
  let defaultEmail = DEFAULT_EMAIL;
  let selectedAccount = ""; // Empty = Unified Inbox
  let autoDirectJump = false;
  let currentLang = "auto";
  let disabledDomains = [];

  function isDomainDisabled(domain) {
    if (!domain) return false;
    const d = domain.toLowerCase();
    const href = (typeof window !== "undefined" && window.location && window.location.href ? window.location.href : "").toLowerCase();
    if (disabledDomains && Array.isArray(disabledDomains)) {
      return disabledDomains.some(disabled => {
        if (!disabled) return false;
        const norm = disabled.trim().toLowerCase();
        return norm && (d === norm || d.endsWith("." + norm) || href.includes(norm));
      });
    }
    return false;
  }

  const I18N = {
    en: {
      watchingTitle: "Verification field detected",
      watchingSubtitle: "Searching for verification code in background...",
      allMailboxes: "All Mailboxes",
      refresh: "Refresh",
      codeFound: "Code retrieved: ",
      autoFilled: "Code filled",
      remainingMin: " · {n}m left",
      copy: "Copy",
      copied: "Copied!",
      refreshNew: "Fetch New",
      directJump: "Direct Link",
      codeFailedTitle: "Verification code <span class=\"spark-otp-code-highlight\">{code}</span> rejected, waiting for new email...",
      codeFailedTitleGeneric: "Verification code rejected, waiting for new email...",
      codeFailedSubtitle: "Prevented duplicate submit · Listening for fresh code",
      failedBadge: "Rejected",
      excludedOldCode: "Excluded old code",
      notFound: "Not found",
      offline: "Offline",
      readyToSend: "Ready to send code to {email}",
      emailStepDetected: "Passwordless email login detected — enter email or click Send Code",
      sendCode: "Send Code",
      watchOtp: "Watch OTP",
      sparkLogin: "Spark Login",
      forceFill: "Force Fill",
      disableSite: "Disable on this site",
      raceGuardedTitle: "Race guard active · only accepting codes requested after login",
      raceGuardedSubtitle: "Code requested at {time} · older emails are excluded",
      resendSentTitle: "Rejected code · requested a new login code",
      resendSentSubtitle: "Attempt {attempt}/{max} · waiting for the fresh email to arrive",
      waitingNewCodeTitle: "Old code excluded · waiting for the new email",
      waitingNewCodeSubtitle: "Candidate received at {time} is older than the login request bound",
      manualRequiredTitle: "Verification rejected · manual action required",
      manualRequiredSubtitle: "{reason} · please click Send login code yourself",
      manualRequiredNoControl: "No resend control found",
      manualRequiredLimit: "Auto-resend limit reached",
      manualRequiredEmailUnknown: "No email available to fill on the email step",
      manualRequiredResendUnconfirmed: "Resend not confirmed (no new code arrived)",
    },
    zh: {
      watchingTitle: "已检测到验证码输入框",
      watchingSubtitle: "后台正在静默查询/等待验证码...",
      allMailboxes: "全域邮箱",
      refresh: "刷新",
      codeFound: "验证码获取成功: ",
      autoFilled: "已填入验证码",
      remainingMin: " · 剩余 {n} 分钟",
      copy: "复制",
      copied: "已复制!",
      refreshNew: "重新获取",
      directJump: "直达",
      codeFailedTitle: "验证码 <span class=\"spark-otp-code-highlight\">{code}</span> 校验失败，等待新邮件...",
      codeFailedTitleGeneric: "验证码校验失败，等待新邮件...",
      codeFailedSubtitle: "已阻止重复提交 · 后台正在监听最新验证码",
      failedBadge: "校验失败",
      excludedOldCode: "已排除旧码",
      notFound: "未找到",
      offline: "离线",
      readyToSend: "准备发送验证码到 {email}",
      emailStepDetected: "已检测到邮箱验证码登录步骤 — 请输入邮箱或点击发送",
      sendCode: "发送验证码",
      watchOtp: "监听验证码",
      sparkLogin: "Spark 登录",
      forceFill: "强制填充",
      disableSite: "在此网站禁用",
      raceGuardedTitle: "竞态守卫已生效 · 只接受本次登录之后收到的验证码",
      raceGuardedSubtitle: "验证码请求于 {time} · 更早的邮件已被排除",
      resendSentTitle: "验证码被拒 · 已请求发送新的登录验证码",
      resendSentSubtitle: "第 {attempt}/{max} 次请求 · 等待新邮件送达确认",
      waitingNewCodeTitle: "已排除旧验证码 · 正在等待新邮件",
      waitingNewCodeSubtitle: "候选邮件收取于 {time}，早于本次登录请求时间下界",
      manualRequiredTitle: "验证被拒 · 需人工操作",
      manualRequiredSubtitle: "{reason} · 请手动点击「发送登录验证码」",
      manualRequiredNoControl: "未找到重发控件",
      manualRequiredLimit: "自动重发次数已达上限",
      manualRequiredEmailUnknown: "email 步骤没有可填写的邮箱",
      manualRequiredResendUnconfirmed: "重发未确认（尚未收到新验证码）",
    }
  };

  function t(key, vars = {}) {
    let lang = currentLang;
    if (lang === "auto") {
      const navLang = (typeof navigator !== "undefined" && (navigator.language || navigator.userLanguage) || "").toLowerCase();
      lang = navLang.startsWith("zh") ? "zh" : "en";
    }
    const dict = I18N[lang] || I18N.en;
    let text = dict[key] || I18N.en[key] || key;
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, v);
    }
    return text;
  }

  let eventSource = null;
  let pollInterval = null;
  let activeCode = null;
  let isListening = false;
  let watchingTimer = null;
  let watchingSeconds = 0;

  // Premium SVG Icons (Lucide-style, zero emojis)
  const ICONS = {
    key: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21 2-2 2m-1.5 1.5L14 9l-2-2-4 4a5.5 5.5 0 0 0 7.78 7.78l4-4-2-2 1.5-1.5M7 17l.01.01"/></svg>`,
    mail: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>`,
    check: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`,
    link: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
    loader: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"/><line x1="12" y1="18" x2="12" y2="22"/><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"/><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"/><line x1="2" y1="12" x2="6" y2="12"/><line x1="18" y1="12" x2="22" y2="12"/><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"/><line x1="16.24" y1="7.76" x2="19.07" y2="4.93"/></svg>`,
    alert: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`
  };

  // === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===

  let emailOnlyMode = true;
  let customBlockedTerms = [];

  function setDomDetectionConfig(cfg = {}) {
    if (cfg && typeof cfg === "object") {
      if (typeof cfg.emailOnlyMode === "boolean") {
        emailOnlyMode = cfg.emailOnlyMode;
      }
      if (Array.isArray(cfg.customBlockedTerms)) {
        customBlockedTerms = cfg.customBlockedTerms
          .map(t => String(t || "").trim())
          .filter(Boolean);
      }
    }
    return { emailOnlyMode, customBlockedTerms };
  }

  function getDomDetectionConfig() {
    return {
      emailOnlyMode: typeof emailOnlyMode === "boolean" ? emailOnlyMode : true,
      customBlockedTerms: Array.isArray(customBlockedTerms) ? customBlockedTerms.slice() : []
    };
  }

  // Determine target domain cleanly
  function detectTargetDomain() {
    const HOSTED_IDP_SUFFIXES = [
      "auth0.com",
      "clerk.accounts.dev",
      "clerk.dev",
      "amazoncognito.com",
      "okta.com",
      "oktapreview.com",
      "okta-emea.com",
      "authkit.app",
      "kinde.com",
      "supabase.co",
      "firebaseapp.com",
      "b2clogin.com",
      "onelogin.com",
      "frontegg.com",
      "descope.com",
      "stytch.com",
      "propelauth.com",
      "logto.app"
    ];
    const REDIRECT_PARAM_KEYS = [
      "redirect_uri",
      "redirect_url",
      "callback",
      "callback_url",
      "returnTo",
      "return_to",
      "post_login_redirect_uri",
      "continue",
      "next",
      "client_url"
    ];
    const isHostedIdpHost = (h) => {
      const clean = String(h || "").toLowerCase().replace(/^www\./, "");
      if (!clean) return false;
      return HOSTED_IDP_SUFFIXES.some(sfx => clean === sfx || clean.endsWith("." + sfx));
    };
    const isGenericReferrerHost = (h) => {
      const clean = String(h || "").toLowerCase().replace(/^www\./, "");
      return /^(?:google\.[a-z.]+|bing\.com|duckduckgo\.com|yahoo\.com|gmail\.com|mail\.google\.com|outlook\.[a-z.]+|mail\.[a-z0-9.-]+)$/i.test(clean);
    };
    const extractPublicHost = (rawUrl) => {
      if (!rawUrl || typeof rawUrl !== "string") return "";
      let trimmed = rawUrl.trim();
      if (!/^https?:\/\//i.test(trimmed)) return "";
      try {
        const parsed = new URL(trimmed);
        const h = (parsed.hostname || "").toLowerCase().replace(/^www\./, "");
        if (!h || !h.includes(".")) return "";
        if (h === "localhost" || h === "127.0.0.1" || /^\d{1,3}(?:\.\d{1,3}){3}$/.test(h) || h.includes(":")) return "";
        if (isHostedIdpHost(h)) return "";
        return h;
      } catch (e) {
        return "";
      }
    };

    try {
      if (window.top && window.top !== window.self && window.top.location.hostname) {
        const topHost = window.top.location.hostname.replace(/^www\./, "");
        if (topHost && topHost !== "localhost" && topHost !== "127.0.0.1") {
          // If frame domain is generic auth widget, prefer topHost
          if (["auth0.com", "clerk.dev", "supabase.co", "firebaseapp.com"].some(d => window.location.hostname.includes(d)) || isHostedIdpHost(window.location.hostname)) {
            return topHost;
          }
        }
      }
    } catch (e) {}

    const host = (typeof window !== "undefined" && window.location && window.location.hostname ? window.location.hostname : "").replace(/^www\./, "");

    // Hosted OAuth / IdP Universal Login redirect_uri & referrer target resolution
    if (isHostedIdpHost(host) && typeof window !== "undefined" && window.location) {
      const searchStr = window.location.search || "";
      const hashStr = window.location.hash || "";
      const hashQueryIdx = hashStr.indexOf("?");
      const querySources = [searchStr];
      if (hashQueryIdx !== -1) querySources.push(hashStr.slice(hashQueryIdx));

      for (const qs of querySources) {
        if (!qs) continue;
        if (typeof URLSearchParams === "function") {
          try {
            const sp = new URLSearchParams(qs);
            for (const key of REDIRECT_PARAM_KEYS) {
              const val = sp.get(key);
              const candidate = extractPublicHost(val);
              if (candidate) return candidate;
            }
          } catch (e) {}
        } else {
          for (const key of REDIRECT_PARAM_KEYS) {
            const re = new RegExp("[?&]" + key + "=([^&#]+)", "i");
            const m = qs.match(re);
            if (m && m[1]) {
              try {
                const candidate = extractPublicHost(decodeURIComponent(m[1]));
                if (candidate) return candidate;
              } catch (e) {}
            }
          }
        }
      }

      if (typeof document !== "undefined" && document.referrer) {
        const refHost = extractPublicHost(document.referrer);
        if (refHost && !isGenericReferrerHost(refHost)) {
          return refHost;
        }
      }
    }

    // Cloudflare Access domain sniffing: on *.cloudflareaccess.com or /cdn-cgi/access/, check for target service domain in DOM
    if (host.endsWith("cloudflareaccess.com") || (typeof window !== "undefined" && window.location && window.location.pathname && window.location.pathname.startsWith("/cdn-cgi/access/"))) {
      try {
        if (typeof document !== "undefined") {
          // 1. Look in document.title
          const docTitle = document.title || "";
          const titleDomainMatch = docTitle.match(/\b([a-zA-Z0-9\-]+\.[a-zA-Z0-9\-]+\.[a-zA-Z]{2,})\b/);
          if (titleDomainMatch && !titleDomainMatch[1].endsWith("cloudflareaccess.com") && !titleDomainMatch[1].endsWith("cloudflare.com")) {
            return titleDomainMatch[1];
          }

          // 2. Look in headline/heading/app name elements
          const headings = document.querySelectorAll("h1, h2, h3, .Headline, [class*='title' i], [class*='app' i], [class*='header' i], a");
          for (const el of headings) {
            const txt = (el.textContent || "").trim();
            const m = txt.match(/\b([a-zA-Z0-9\-]+\.[a-zA-Z0-9\-]+\.[a-zA-Z]{2,})\b/);
            if (m && !m[1].endsWith("cloudflareaccess.com") && !m[1].endsWith("cloudflare.com")) {
              return m[1];
            }
          }
        }
      } catch (e) {}
    }

    const url = (typeof window !== "undefined" && window.location && window.location.href) ? window.location.href : "";
    // Only match if token looks like a real domain containing a dot
    const match = url.match(/(?:login|verify-code)\/([a-zA-Z0-9\-]+\.[a-zA-Z0-9\.\-]+)/i);
    if (match && match[1]) {
      return match[1];
    }
    return host || "localhost";
  }

  function detectTargetDomainInfo() {
    const domain = detectTargetDomain();
    const frameHost = (typeof window !== "undefined" && window.location && window.location.hostname ? window.location.hostname : "").replace(/^www\./, "") || domain;
    let domainSource = "page_host";
    const hostedSuffixes = [
      "auth0.com", "clerk.accounts.dev", "clerk.dev", "amazoncognito.com",
      "okta.com", "oktapreview.com", "okta-emea.com", "authkit.app",
      "kinde.com", "supabase.co", "firebaseapp.com", "b2clogin.com",
      "onelogin.com", "frontegg.com", "descope.com", "stytch.com",
      "propelauth.com", "logto.app"
    ];
    const isIdp = hostedSuffixes.some(sfx => frameHost.toLowerCase() === sfx || frameHost.toLowerCase().endsWith("." + sfx));
    try {
      if (window.top && window.top !== window.self && window.top.location.hostname) {
        const topHost = window.top.location.hostname.replace(/^www\./, "");
        if (topHost && topHost === domain && topHost !== frameHost) {
          return { domain, frame_host: frameHost, domain_source: "top_frame" };
        }
      }
    } catch (e) {}
    const pathname = (typeof window !== "undefined" && window.location && window.location.pathname) || "";
    const url = (typeof window !== "undefined" && window.location && window.location.href) || "";
    if (domain !== frameHost) {
      if (isIdp) {
        const searchAndHash = `${(window.location && window.location.search) || ""}&${(window.location && window.location.hash) || ""}`;
        const hasRedirectParam = /(?:redirect_uri|redirect_url|callback|callback_url|returnTo|return_to|post_login_redirect_uri|continue|next|client_url)=/i.test(searchAndHash);
        if (hasRedirectParam && decodeURIComponentSafe(searchAndHash).toLowerCase().includes(domain.toLowerCase())) {
          domainSource = "oauth_redirect_uri";
        } else if (typeof document !== "undefined" && document.referrer && document.referrer.toLowerCase().includes(domain.toLowerCase())) {
          domainSource = "oauth_referrer";
        } else {
          domainSource = "oauth_redirect_uri";
        }
      } else if (frameHost.endsWith("cloudflareaccess.com") || pathname.startsWith("/cdn-cgi/access/")) {
        domainSource = "cloudflare_access_dom";
      } else if (/(?:login|verify-code)\/[a-zA-Z0-9\-]+\.[a-zA-Z0-9\.\-]+/i.test(url)) {
        domainSource = "url_path";
      }
    }
    return { domain, frame_host: frameHost, domain_source: domainSource };

    function decodeURIComponentSafe(s) {
      try { return decodeURIComponent(s); } catch (e) { return s; }
    }
  }

  // Extract concise brand/title context hint from page DOM (helps reconcile custom/self-hosted domains with brand emails)
  function detectPageBrandHint() {
    try {
      if (typeof document === "undefined") return "";
      const host = (typeof window !== "undefined" && window.location && window.location.hostname ? window.location.hostname : "").toLowerCase().replace(/^www\./, "");
      const pathname = (typeof window !== "undefined" && window.location && window.location.pathname ? window.location.pathname : "").toLowerCase();
      const isCloudflareAccess = host.endsWith("cloudflareaccess.com") || pathname.startsWith("/cdn-cgi/access/");
      const hostedSuffixes = [
        "auth0.com", "clerk.accounts.dev", "clerk.dev", "amazoncognito.com",
        "okta.com", "oktapreview.com", "okta-emea.com", "authkit.app",
        "kinde.com", "supabase.co", "firebaseapp.com", "b2clogin.com",
        "onelogin.com", "frontegg.com", "descope.com", "stytch.com",
        "propelauth.com", "logto.app"
      ];
      const matchedIdpSuffix = hostedSuffixes.find(sfx => host === sfx || host.endsWith("." + sfx)) || "";
      const isGenericIdpTitle = (txt) => (
        (isCloudflareAccess && /\bcloudflare\s*access\b/i.test(txt)) ||
        (Boolean(matchedIdpSuffix) && (/\b(?:sign\s*in|log\s*in)\s+with\s+auth0\b/i.test(txt) || /^auth0$/i.test(txt)))
      );
      const parts = [];
      if (document.title && typeof document.title === "string") {
        const cleanTitle = document.title.trim();
        if (cleanTitle && !isGenericIdpTitle(cleanTitle)) {
          parts.push(cleanTitle);
        }
      }
      if (typeof document.querySelectorAll === "function") {
        const headings = document.querySelectorAll('h1, h2, h3, [data-slot="card-title"], [class*="card-title" i], .Headline');
        for (const el of headings) {
          const txt = (el.textContent || "").trim().replace(/\s+/g, " ");
          if (isGenericIdpTitle(txt)) continue;
          if (txt && txt.length >= 2 && txt.length <= 80 && !parts.includes(txt)) {
            parts.push(txt);
            if (parts.length >= 3) break;
          }
        }
      }
      // Include hosted-IdP tenant slug when detectTargetDomain() resolved to an external app domain
      if (matchedIdpSuffix && typeof detectTargetDomain === "function") {
        const resolved = String(detectTargetDomain() || "").toLowerCase().replace(/^www\./, "");
        if (resolved && resolved !== host) {
          const skipLabels = new Set(["us", "eu", "au", "jp", "uk", "ca", "ap", "login", "auth", "accounts", "idp", "sso", "www", "dev", "prod", "staging", "app"]);
          const prefix = host.slice(0, host.length - matchedIdpSuffix.length).replace(/\.$/, "");
          for (const lbl of prefix.split(".")) {
            const cleanLbl = lbl.trim().toLowerCase();
            if (cleanLbl.length >= 3 && !skipLabels.has(cleanLbl) && !parts.includes(cleanLbl)) {
              parts.push(cleanLbl);
            }
          }
        }
      }
      return parts.join(" | ").slice(0, 120);
    } catch (e) {
      return "";
    }
  }

  // Storage helper using sessionStorage (with in-memory fallback)
  const inMemoryStorage = {};
  function getStorageItem(key) {
    try {
      if (typeof window !== "undefined" && window.sessionStorage) {
        return window.sessionStorage.getItem(key);
      }
    } catch (e) {}
    return inMemoryStorage[key] || null;
  }

  function setStorageItem(key, value) {
    try {
      if (typeof window !== "undefined" && window.sessionStorage) {
        window.sessionStorage.setItem(key, value);
        return;
      }
    } catch (e) {}
    inMemoryStorage[key] = value;
  }

  function getAuthState(domain) {
    const d = domain || detectTargetDomain();
    try {
      const raw = getStorageItem(`spark_otp_auth_${d}`);
      if (raw) {
        const parsed = JSON.parse(raw);
        const volatile = getAuthState.privateState?.get(d) || {};
        parsed.lastSubmittedCode = volatile.lastSubmittedCode;
        parsed.failedCodes = volatile.failedCodes;
        parsed.submissionCounts = volatile.submissionCounts;
        return {
          filledIds: Array.isArray(parsed.filledIds) ? parsed.filledIds : [],
          lastSubmittedCode: parsed.lastSubmittedCode || null,
          lastSubmittedMsgId: parsed.lastSubmittedMsgId || null,
          lastSubmittedAt: parsed.lastSubmittedAt || 0,
          failedCodes: Array.isArray(parsed.failedCodes) ? parsed.failedCodes : [],
          failedMessageIds: Array.isArray(parsed.failedMessageIds) ? parsed.failedMessageIds : [],
          submissionCounts: parsed.submissionCounts || {},
          lastFailedAt: parsed.lastFailedAt || 0,
          // --- Race guard fields (A/B): per-domain login-request timeline ---
          loginRequestAt: Number(parsed.loginRequestAt) || 0,
          loginRequestSource: parsed.loginRequestSource || null,
          lastResendAt: Number(parsed.lastResendAt) || 0,
          resendCount: Number(parsed.resendCount) || 0,
          resendForFailedAt: Number(parsed.resendForFailedAt) || 0,
          lastResendReason: parsed.lastResendReason || null,
          lastResendResult: parsed.lastResendResult || null,
          lastFailedReason: parsed.lastFailedReason || null
        };
      }
    } catch (e) {}
    return {
      lastSubmittedCode: null,
      lastSubmittedMsgId: null,
      lastSubmittedAt: 0,
      failedCodes: [],
      failedMessageIds: [],
      submissionCounts: {},
      lastFailedAt: 0,
      loginRequestAt: 0,
      loginRequestSource: null,
      lastResendAt: 0,
      resendCount: 0,
      resendForFailedAt: 0,
      lastResendReason: null,
      lastResendResult: null,
      lastFailedReason: null
    };
  }

  function saveAuthState(stateOrDomain, domainOrState) {
    let state, domain;
    if (stateOrDomain && typeof stateOrDomain === "object") {
      state = stateOrDomain;
      domain = domainOrState;
    } else {
      state = domainOrState;
      domain = stateOrDomain;
    }
    const d = domain || detectTargetDomain();
    try {
      // Only message IDs and timing survive a reload. Never serialize code-keyed maps.
      const { lastSubmittedCode, failedCodes, submissionCounts, ...receipt } = state || {};
      if (!getAuthState.privateState) getAuthState.privateState = new Map();
      getAuthState.privateState.set(d, { lastSubmittedCode, failedCodes, submissionCounts });
      setStorageItem(`spark_otp_auth_${d}`, JSON.stringify(receipt));
    } catch (e) {}
  }

  function recordCodeSubmitted(code, messageId, domain) {
    if (!code) return;
    const c = String(code).trim();
    const upper = c.toUpperCase();
    const state = getAuthState(domain);
    state.lastSubmittedCode = c;
    state.lastSubmittedMsgId = messageId ? String(messageId).trim() : null;
    state.lastSubmittedAt = Date.now();
    const prevCount = state.submissionCounts[c] || state.submissionCounts[upper] || 0;
    state.submissionCounts[c] = prevCount + 1;
    if (upper !== c) {
      state.submissionCounts[upper] = prevCount + 1;
    }
    saveAuthState(state, domain);
  }

  function recordCodeFailed(code, messageId, domain, reason) {
    const state = getAuthState(domain);
    const c = code ? String(code).trim() : (state.lastSubmittedCode || null);
    const m = messageId ? String(messageId).trim() : (state.lastSubmittedMsgId || null);
    let isNewFailure = false;
    if (c && !state.failedCodes.includes(c)) {
      state.failedCodes.push(c);
      isNewFailure = true;
    }
    if (m && !state.failedMessageIds.includes(m)) {
      state.failedMessageIds.push(m);
      isNewFailure = true;
    }
    if (isNewFailure || !state.lastFailedAt) {
      state.lastFailedAt = Date.now();
    }
    if (reason) {
      state.lastFailedReason = String(reason);
    }
    saveAuthState(state, domain);
    return state;
  }

  // === Race Guard (A/B): first-query time lower bound + bounded auto-resend ===
  // Root cause: Cloudflare Access invalidates every previously issued code each time
  // "Send login code" is clicked. A first query without since_time can therefore
  // submit a stale code. The engine below records the exact login-request instant
  // per domain, derives a since_time lower bound from it, and — after an explicit
  // page rejection — re-triggers one resend with a hard cap so no loop can form.
  const RACE_GUARD_FALLBACK_LOOKBACK_MS = 300 * 1000; // 5 min conservative fallback
  const RACE_RESEND_COOLDOWN_MS = 20 * 1000;          // >= 20s between auto resends
  const RACE_RESEND_MAX = 2;                          // hard cap per page session
  // F-OTP-2 defence: tolerate <=5s of timestamp granularity between the login-request
  // bound and the mail store. Deliberately NOT minute-level — that would re-open the
  // 36s stale-code race the guard exists to close. The primary fix is DB-authoritative
  // `received_at` stamping in SparkClient.
  const RACE_STALE_TOLERANCE_MS = 5 * 1000;
  const RESEND_CONFIRM_WINDOW_MS = 45 * 1000;         // one-shot honesty window after a resend request
  let resendConfirmationState = null;                 // {domain, attempt, startedAt, deadline, confirmed}
  const pageLoadAtMs = Date.now();                    // assistant injected on code page fallback anchor
  let lastRaceObservation = null;
  let raceGuardCandidates = [];
  let programmaticResendClickActive = false;

  // A programmatic `.click()` on a resend control bubbles through the document-capture
  // login-request listener below exactly like a real user click. Without this guard it
  // would be misread as a *new* login attempt and reset the auto-resend budget
  // (resendCount / lastResendAt / resendForFailedAt), re-opening the loop the hard cap
  // exists to prevent. DOM `.click()` dispatch is synchronous, so a flag held only for
  // the duration of the call is exact — and it cannot swallow a real user click.
  function isProgrammaticResendClickActive() {
    return programmaticResendClickActive === true;
  }

  function runProgrammaticClick(control) {
    if (!control || typeof control.click !== "function") return false;
    programmaticResendClickActive = true;
    try {
      control.click();
    } catch (e) {
    } finally {
      programmaticResendClickActive = false;
    }
    return true;
  }

  function recordLoginRequest(domain, source, nowMs, options = {}) {
    const d = domain || detectTargetDomain();
    const now = Number(nowMs) || Date.now();
    const state = getAuthState(d);
    if (options && options.onlyIfUnset && state.loginRequestAt > 0) {
      return state;
    }
    state.loginRequestAt = now;
    state.loginRequestSource = source || "unknown";
    // A brand-new login request resets the auto-resend budget of the previous attempt.
    state.resendCount = 0;
    state.lastResendAt = 0;
    state.resendForFailedAt = 0;
    state.lastResendResult = null;
    resendConfirmationState = null;
    saveAuthState(state, d);
    return state;
  }

  function recordResend(domain, reason, nowMs, result) {
    const d = domain || detectTargetDomain();
    const now = Number(nowMs) || Date.now();
    const state = getAuthState(d);
    state.lastResendAt = now;
    state.resendCount = (Number(state.resendCount) || 0) + 1;
    state.resendForFailedAt = Number(state.lastFailedAt) || 0;
    state.lastResendReason = reason || "auto";
    state.lastResendResult = result || "requested";
    saveAuthState(state, d);
    return state;
  }

  // Record only the *honesty* verdict of a resend attempt (no budget change).
  function recordResendResult(domain, result, options) {
    const d = domain || detectTargetDomain();
    const state = getAuthState(d);
    state.lastResendResult = result || null;
    if (options && options.markFailureHandled) {
      state.resendForFailedAt = Number(state.lastFailedAt) || 0;
    }
    saveAuthState(state, d);
    return state;
  }

  function getRaceGuardSinceMs(domain, nowMs) {
    const d = domain || detectTargetDomain();
    const state = getAuthState(d);
    const loginAt = Number(state.loginRequestAt) || 0;
    const resendAt = Number(state.lastResendAt) || 0;
    const fallback = pageLoadAtMs - RACE_GUARD_FALLBACK_LOOKBACK_MS;
    return Math.max(loginAt, resendAt, fallback);
  }

  function getRaceGuardSource(domain, nowMs) {
    const d = domain || detectTargetDomain();
    const state = getAuthState(d);
    const loginAt = Number(state.loginRequestAt) || 0;
    const resendAt = Number(state.lastResendAt) || 0;
    const since = Math.max(loginAt, resendAt, pageLoadAtMs - RACE_GUARD_FALLBACK_LOOKBACK_MS);
    if (resendAt > 0 && resendAt >= since) return "resend";
    if (loginAt > 0 && loginAt >= since) return "login_request";
    return "page_fallback";
  }

  function resetRaceGuard(domain) {
    const d = domain || detectTargetDomain();
    const state = getAuthState(d);
    state.loginRequestAt = 0;
    state.loginRequestSource = null;
    state.lastResendAt = 0;
    state.resendCount = 0;
    state.resendForFailedAt = 0;
    state.lastResendReason = null;
    saveAuthState(state, d);
    return state;
  }

  function recordRaceCandidate(domain, candidate) {
    const d = domain || detectTargetDomain();
    const c = candidate && typeof candidate === "object" ? candidate : {};
    const receivedMs = Number(c.received_at_ms) || 0;
    const sinceMs = getRaceGuardSinceMs(d);
    let verdict = c.verdict;
    if (!verdict) {
      if (receivedMs > 0 && receivedMs < sinceMs - RACE_STALE_TOLERANCE_MS) {
        verdict = "excluded_stale";
      } else if (c.rejected) {
        verdict = "rejected";
      } else {
        verdict = "accepted";
      }
    }
    const record = {
      code: c.code ? String(c.code) : null,
      message_id: c.message_id ? String(c.message_id) : null,
      received_at: receivedMs > 0 ? new Date(receivedMs).toISOString() : (c.received_at || null),
      received_at_ms: receivedMs,
      received_at_human: receivedMs > 0 ? new Date(receivedMs).toISOString().replace("T", " ").slice(0, 19) : null,
      verdict,
      reason: c.reason || null,
      since_time_ms: sinceMs,
      since_time: Math.floor(sinceMs / 1000),
      observed_at: Date.now()
    };
    if (verdict === "accepted") {
      markResendConfirmed(d);
    }
    lastRaceObservation = record;
    raceGuardCandidates.unshift(record);
    if (raceGuardCandidates.length > 5) {
      raceGuardCandidates = raceGuardCandidates.slice(0, 5);
    }
    return record;
  }

  function getRaceGuardReport(domain) {
    const d = domain || detectTargetDomain();
    const state = getAuthState(d);
    const sinceMs = getRaceGuardSinceMs(d);
    const iso = (ms) => (Number(ms) > 0 ? new Date(Number(ms)).toISOString() : null);
    const email = typeof resolveDetectedPageEmail === "function"
      ? (resolveDetectedPageEmail(d) || null)
      : ((typeof findEmailOnPage === "function" ? (findEmailOnPage() || null) : null) || getStorageItem("spark_otp_last_email_" + d) || null);
    const resendCount = Number(state.resendCount) || 0;
    const lastResendAt = Number(state.lastResendAt) || 0;
    const cooldownRemainingMs = lastResendAt > 0 ? Math.max(0, RACE_RESEND_COOLDOWN_MS - (Date.now() - lastResendAt)) : 0;
    return {
      domain: d,
      email: email || null,
      login_request_at: Number(state.loginRequestAt) || 0,
      login_request_at_iso: iso(state.loginRequestAt),
      login_request_source: state.loginRequestSource || null,
      last_resend_at: lastResendAt,
      last_resend_at_iso: iso(lastResendAt),
      last_resend_reason: state.lastResendReason || null,
      resend_count: resendCount,
      resend_limit: RACE_RESEND_MAX,
      resend_cooldown_ms: RACE_RESEND_COOLDOWN_MS,
      resend_cooldown_remaining_ms: cooldownRemainingMs,
      last_failed_at: Number(state.lastFailedAt) || 0,
      last_failed_at_iso: iso(state.lastFailedAt),
      last_failed_reason: state.lastFailedReason || null,
      page_load_at_ms: pageLoadAtMs,
      page_fallback_ms: pageLoadAtMs - RACE_GUARD_FALLBACK_LOOKBACK_MS,
      since_time_ms: sinceMs,
      since_time: Math.floor(sinceMs / 1000),
      since_source: getRaceGuardSource(d),
      stale_tolerance_ms: RACE_STALE_TOLERANCE_MS,
      resend: {
        count: resendCount,
        last_resend_at: lastResendAt,
        last_resend_at_iso: iso(lastResendAt),
        last_resend_result: state.lastResendResult || null,
        confirm_window_ms: RESEND_CONFIRM_WINDOW_MS,
        confirm_started_at: resendConfirmationState ? resendConfirmationState.startedAt : null,
        confirm_deadline: resendConfirmationState ? resendConfirmationState.deadline : null,
        confirmed: resendConfirmationState ? Boolean(resendConfirmationState.confirmed) : null
      },
      failed_codes: (state.failedCodes || []).slice(-5),
      last_observation: lastRaceObservation,
      candidates: raceGuardCandidates.slice(0, 5)
    };
  }

  function isAuthRejectionError(pageErr) {
    const e = pageErr && typeof pageErr === "object" ? pageErr : {};
    if (!e.hasError) return false;
    const blob = [e.reason, e.text].filter(Boolean).join(" ");
    if (/unauthorized|does\s+not\s+have\s+access|access_denied|__cf_access_message|incorrect|invalid|expired/i.test(blob)) {
      return true;
    }
    try {
      const search = (typeof window !== "undefined" && window.location && window.location.search) || "";
      const hash = (typeof window !== "undefined" && window.location && window.location.hash) || "";
      if (/unauthorized|__cf_access_message|access_denied/i.test(search + " " + hash)) return true;
    } catch (err) {}
    return false;
  }

  function findResendControl() {
    if (typeof document === "undefined" || !document.querySelectorAll) return null;
    const selectors = 'button, a[href], [role="button"], input[type="button"], input[type="submit"]';
    const positive = /(?:re-?send|send\s+(?:a\s+)?(?:new\s+|login\s+)?(?:code|passcode|verification\s+code)|send\s+code|new\s+(?:login\s+)?code|send\s+again|request\s+(?:a\s+)?new\s+code|重新发送|再发送|重发|发送验证码|再次发送|获取验证码|发送新验证码)/i;
    const negative = /(?:log\s*out|sign\s*out|delete|remove|cancel|back|close|dismiss|disable|revoke|deny|block|report|pay|purchase|buy|subscribe|upgrade|sign\s*up|register|返回|取消|关闭|删除|移除|禁用|退出|注销|支付|购买|订阅|升级|注册)/i;
    let nodes = [];
    try {
      nodes = Array.from(document.querySelectorAll(selectors));
      const hreflessLinks = Array.from(document.querySelectorAll('a:not([href])') || []);
      if (hreflessLinks.length > 0) nodes = nodes.concat(hreflessLinks);
    } catch (e) {
      return null;
    }
    for (const el of nodes) {
      if (!el || el.disabled) continue;
      if (el.closest && el.closest("#spark-otp-pill-container")) continue;
      let label = "";
      try {
        label = ((el.textContent || "") + " " + (el.value || "")).replace(/\s+/g, " ").trim();
        if (typeof el.getAttribute === "function") {
          const aria = el.getAttribute("aria-label") || el.getAttribute("title") || "";
          if (aria) label = (label + " " + aria).replace(/\s+/g, " ").trim();
        }
      } catch (e) {
        continue;
      }
      if (!label || label.length > 100) continue;
      if (negative.test(label)) continue;
      if (positive.test(label)) return el;
      const clsStr = typeof el.className === "string" ? el.className : ((typeof el.getAttribute === "function" ? el.getAttribute("class") : "") || "");
      const isAuth0AltLink = /(?:^|\s)auth0-lock-alternative-link(?:\s|$)/i.test(clsStr) || (typeof el.matches === "function" && (() => { try { return el.matches(".auth0-lock-alternative-link"); } catch (e) { return false; } })());
      if (isAuth0AltLink && /(?:did\s+not|didn['’]?t)\s+(?:get|receive)\s+(?:the|a)\s+code/i.test(label)) return el;
    }
    return null;
  }

  function planAutoResend(domain, pageErr, nowMs) {
    const d = domain || detectTargetDomain();
    const now = Number(nowMs) || Date.now();
    const state = getAuthState(d);
    if (!isAuthRejectionError(pageErr)) {
      return { action: "none", reason: "not_auth_rejection" };
    }
    const resendCount = Number(state.resendCount) || 0;
    const lastResendAt = Number(state.lastResendAt) || 0;
    const lastFailedAt = Number(state.lastFailedAt) || 0;
    const resendForFailedAt = Number(state.resendForFailedAt) || 0;
    if (lastFailedAt > 0 && resendForFailedAt === lastFailedAt) {
      return {
        action: "wait",
        reason: "already_resent_for_this_failure",
        resend_count: resendCount,
        resend_limit: RACE_RESEND_MAX,
        last_resend_at: lastResendAt
      };
    }
    if (resendCount >= RACE_RESEND_MAX) {
      return {
        action: "manual_required",
        reason: "resend_limit",
        resend_count: resendCount,
        resend_limit: RACE_RESEND_MAX
      };
    }
    if (lastResendAt > 0 && now - lastResendAt < RACE_RESEND_COOLDOWN_MS) {
      return {
        action: "wait",
        reason: "cooldown",
        resend_count: resendCount,
        resend_limit: RACE_RESEND_MAX,
        cooldown_remaining_ms: RACE_RESEND_COOLDOWN_MS - (now - lastResendAt)
      };
    }
    const control = findResendControl();
    if (!control) {
      return {
        action: "manual_required",
        reason: "no_resend_control",
        resend_count: resendCount,
        resend_limit: RACE_RESEND_MAX
      };
    }
    return {
      action: "resend",
      reason: "auth_rejection",
      control,
      resend_count: resendCount + 1,
      resend_limit: RACE_RESEND_MAX
    };
  }

  // === Resend honesty (F-OTP-1): fill the email step before clicking, and never
  // claim "re-sent" without a confirmation window. All decisions are pure/injectable-clock
  // so they can be tested without sleeping. ===
  function maskedSegmentMatches(value, maskedPattern, disallowChar) {
    if (!value || !maskedPattern) return false;
    if (!maskedPattern.includes("*")) return value === maskedPattern;
    const parts = maskedPattern.split(/\*+/);
    const nonStarLen = parts.reduce((acc, p) => acc + p.length, 0);
    // Require at least one masked char when only a single literal anchor char is visible
    if (nonStarLen <= 1 && value.length <= nonStarLen) return false;
    const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const wildcard = `[^${esc(disallowChar)}]*`;
    const regex = new RegExp("^" + parts.map(esc).join(wildcard) + "$");
    return regex.test(value);
  }

  function maskedEmailMatches(unmaskedEmail, maskedEmail) {
    if (!unmaskedEmail || !maskedEmail) return false;
    const u = String(unmaskedEmail).trim().toLowerCase();
    const m = String(maskedEmail).trim().toLowerCase().replace(/[•●∗]/g, "*");
    if (!u.includes("@") || !m.includes("@") || u.includes("*")) return false;
    const uAt = u.lastIndexOf("@");
    const mAt = m.lastIndexOf("@");
    const uLocal = u.slice(0, uAt);
    const uDomain = u.slice(uAt + 1);
    const mLocal = m.slice(0, mAt);
    const mDomain = m.slice(mAt + 1);
    if (!uLocal || !uDomain || !mLocal || !mDomain) return false;
    if (!/[a-z0-9]/.test(mLocal) || !/[a-z0-9]/.test(mDomain)) return false;
    if (!maskedSegmentMatches(uLocal, mLocal, "@")) return false;
    const uLabels = uDomain.split(".").filter(Boolean);
    const mLabels = mDomain.split(".").filter(Boolean);
    if (mLabels.length < 2 || uLabels.length !== mLabels.length) return false;
    return mLabels.every((ml, idx) => maskedSegmentMatches(uLabels[idx], ml, "."));
  }

  function resolveDetectedPageEmail(domain) {
    const d = domain || detectTargetDomain();
    let pageEmail = "";
    try {
      pageEmail = (typeof findEmailOnPage === "function" && findEmailOnPage()) || "";
    } catch (e) {}
    const remembered = d ? (getStorageItem("spark_otp_last_email_" + d) || "") : "";
    if (pageEmail) {
      if (pageEmail.includes("*")) {
        // Prefer exact unmasked sessionStorage email ONLY when it matches the current page's masked email;
        // if the user switched accounts on the same domain, prefer the current page's masked email.
        if (remembered && maskedEmailMatches(remembered, pageEmail)) {
          return String(remembered);
        }
        return pageEmail;
      }
      return pageEmail;
    }
    return remembered ? String(remembered) : "";
  }

  function resolveResendEmail(domain, extras) {
    const d = domain || detectTargetDomain();
    let found = "";
    try {
      found = (typeof findEmailOnPage === "function" && findEmailOnPage()) || "";
    } catch (e) {}
    if (found && !found.includes("*")) return found;
    const remembered = d ? getStorageItem("spark_otp_last_email_" + d) : null;
    if (remembered && (!found || maskedEmailMatches(remembered, found))) return String(remembered);
    for (const candidate of (extras || [])) {
      if (candidate && typeof candidate === "string" && candidate.includes("@") && !candidate.includes("*")) {
        if (!found || maskedEmailMatches(candidate, found)) return candidate;
      }
    }
    return "";
  }

  function fillEmailForResend(domain, extras) {
    const emailInput = typeof findEmailInput === "function" ? findEmailInput() : null;
    if (!emailInput) {
      // OTP / verify-code step: nothing to fill.
      return { ok: true, step: "otp", email: null };
    }
    const email = resolveResendEmail(domain, extras);
    if (!email) {
      return { ok: false, step: "email", email: null, reason: "email_unknown" };
    }
    let usedSetter = false;
    try {
      if (typeof setInputValueWithReactSupport === "function") {
        usedSetter = true;
        setInputValueWithReactSupport(emailInput, email);
      } else if (typeof setInputValue === "function") {
        usedSetter = true;
        setInputValue(emailInput, email);
      }
      // Exotic/DOM-mocked inputs may reject the prototype setter; guarantee the value lands.
      if (emailInput && emailInput.value !== email) {
        emailInput.value = email;
      }
      // The shared setter already dispatches input/change; only add them on the fallback path.
      if (!usedSetter && typeof emailInput.dispatchEvent === "function" && typeof Event === "function") {
        emailInput.dispatchEvent(new Event("input", { bubbles: true }));
        emailInput.dispatchEvent(new Event("change", { bubbles: true }));
      }
    } catch (e) {}
    return { ok: true, step: "email", email };
  }

  function startResendConfirmation(domain, attempt, nowMs) {
    const d = domain || detectTargetDomain();
    const now = Number(nowMs) || Date.now();
    resendConfirmationState = {
      domain: d,
      attempt: Number(attempt) || 0,
      startedAt: now,
      deadline: now + RESEND_CONFIRM_WINDOW_MS,
      confirmed: false,
      result: "pending"
    };
    return resendConfirmationState;
  }

  function markResendConfirmed(domain) {
    const d = domain || detectTargetDomain();
    if (resendConfirmationState && resendConfirmationState.domain === d) {
      resendConfirmationState.confirmed = true;
      resendConfirmationState.result = "confirmed";
    }
    return resendConfirmationState;
  }

  function clearResendConfirmation(domain) {
    if (!domain || !resendConfirmationState || resendConfirmationState.domain === domain) {
      resendConfirmationState = null;
    }
  }

  // Pure decision (injectable clock): "confirmed" | "wait" | "manual_required" | "none".
  // At deadline with no fresh candidate and the page still showing a rejection, the
  // resend is downgraded to `resend_unconfirmed` + manual_required — never clicked again.
  function evaluateResendConfirmation(domain, pageErr, nowMs) {
    const d = domain || detectTargetDomain();
    const now = Number(nowMs) || Date.now();
    if (!resendConfirmationState || resendConfirmationState.domain !== d) {
      return { action: "none" };
    }
    if (resendConfirmationState.confirmed) {
      return { action: "confirmed", attempt: resendConfirmationState.attempt };
    }
    if (now < resendConfirmationState.deadline) {
      return {
        action: "wait",
        deadline: resendConfirmationState.deadline,
        remaining_ms: resendConfirmationState.deadline - now
      };
    }
    const stillRejected = Boolean(pageErr && pageErr.hasError);
    resendConfirmationState.result = "unconfirmed";
    const st = getAuthState(d);
    st.lastResendResult = "unconfirmed";
    saveAuthState(st, d);
    if (stillRejected) {
      return { action: "manual_required", reason: "resend_unconfirmed", attempt: resendConfirmationState.attempt };
    }
    return { action: "none", reason: "window_elapsed_without_rejection" };
  }

  function installLoginRequestCapture(domain, onCaptured) {
    if (typeof document === "undefined" || !document.addEventListener) return false;
    if (typeof onCaptured === "function") {
      try {
        document.__sparkOtpLoginCaptureCallback = onCaptured;
      } catch (e) {}
    }
    if (document.__sparkOtpLoginCaptureInstalled === true) return true;
    Object.defineProperty(document, "__sparkOtpLoginCaptureInstalled", { value: true, configurable: true });
    const resolveDomain = () => domain || detectTargetDomain();
    const notifyCaptured = (d, source) => {
      try {
        const cb = document.__sparkOtpLoginCaptureCallback;
        if (typeof cb === "function") cb(d, source);
      } catch (e) {}
    };
    const rememberEmailValue = (d, rawVal) => {
      try {
        const val = String(rawVal || "").trim();
        if (val && val.includes("@") && d) {
          setStorageItem("spark_otp_last_email_" + d, val);
        }
      } catch (e) {}
    };
    const positive = /(?:send\s+(?:a\s+)?(?:new\s+|login\s+)?(?:code|passcode)|send\s+code|resend|re-send|send\s+again|request\s+(?:a\s+)?(?:new\s+)?code|continue\s+with\s+email|email\s+me\s+(?:a\s+)?(?:login\s+)?code|get\s+code|发送(?:登录)?验证码|重新发送|再发送|重发|获取验证码|用邮箱登录|邮箱登录)/i;
    const negative = /(?:log\s*out|sign\s*out|delete|remove|cancel|back|close|返回|取消|关闭|删除|移除|退出|注销)/i;
    const emailStepActionRegex = /^(?:create\s+account|continue|next|sign\s+in|log\s+in|sign\s+up|get\s+started|continue\s+with\s+email|下一步|继续|登录|注册|创建账号)$/i;
    const oauthOrSsoRegex = /(?:google|apple|github|microsoft|facebook|linkedin|sso|single\s+sign[- ]?on|passkey|saml)/i;
    const getButtonLabel = (el) => {
      if (!el) return "";
      return ((el.textContent || "") + " " + (el.value || "") + " " + (typeof el.getAttribute === "function" ? (el.getAttribute("aria-label") || el.getAttribute("title") || "") : "")).replace(/\s+/g, " ").trim();
    };
    const isLoginRequestTrigger = (el) => {
      if (!el) return false;
      if (el.closest && el.closest("#spark-otp-pill-container")) return false;
      try {
        const label = getButtonLabel(el);
        if (!label || label.length > 120) return false;
        if (negative.test(label)) return false;
        return positive.test(label);
      } catch (e) {
        return false;
      }
    };
    const findVisibleFilledEmailForPasswordlessAction = (btn) => {
      if (!btn || (btn.closest && btn.closest("#spark-otp-pill-container"))) return null;
      try {
        const label = getButtonLabel(btn);
        if (!label || label.length > 60 || negative.test(label) || oauthOrSsoRegex.test(label)) return null;
        if (!emailStepActionRegex.test(label)) return null;
        const scope = (btn.closest && btn.closest('form, [role="dialog"], .card, main, section')) || document.body;
        if (!scope || typeof scope.querySelectorAll !== "function") return null;
        const visibleCheck = (inp) => (typeof isInteractiveElement === "function" ? isInteractiveElement(inp) : (inp.offsetParent !== null));
        const pwdInputs = Array.from(scope.querySelectorAll('input[type="password"]'));
        if (pwdInputs.some(visibleCheck)) return null;
        const emailInputs = Array.from(scope.querySelectorAll('input[type="email"], input[name*="email" i], input[autocomplete="email"]'));
        for (const inp of emailInputs) {
          const val = String(inp.value || "").trim();
          if (val && val.includes("@") && visibleCheck(inp)) {
            return val;
          }
        }
      } catch (e) {}
      return null;
    };
    document.addEventListener("click", (evt) => {
      if (programmaticResendClickActive) return;
      try {
        const target = evt && evt.target;
        if (!target) return;
        const btn = (target.closest && target.closest('button, a[href], [role="button"], input[type="button"], input[type="submit"]')) || target;
        const d = resolveDomain();
        if (isLoginRequestTrigger(btn)) {
          recordLoginRequest(d, "button_click");
          notifyCaptured(d, "button_click");
          return;
        }
        // A confirmation button can share a screen with the address input.
        const form = btn.closest && btn.closest("form");
        if (typeof findOtpInputs === "function" &&
            findOtpInputs().some(el => !form || form.contains(el))) return;
        const passwordlessEmail = findVisibleFilledEmailForPasswordlessAction(btn);
        if (passwordlessEmail) {
          rememberEmailValue(d, passwordlessEmail);
          recordLoginRequest(d, "button_click");
          notifyCaptured(d, "button_click");
        }
      } catch (e) {}
    }, true);
    document.addEventListener("keydown", (evt) => {
      try {
        if (!evt || evt.key !== "Enter") return;
        const target = evt.target;
        if (!target || !target.tagName) return;
        const type = String(target.type || "").toLowerCase();
        if (type === "email") {
          const d = resolveDomain();
          rememberEmailValue(d, target.value);
          recordLoginRequest(d, "email_enter");
          notifyCaptured(d, "email_enter");
        }
      } catch (e) {}
    }, true);
    document.addEventListener("submit", (evt) => {
      if (programmaticResendClickActive) return;
      try {
        const form = evt && evt.target;
        if (!form) return;
        // Confirming a code is not a new request, even when the page still shows the address.
        if (form.contains && findOtpInputs().some(input => form.contains(input))) return;
        const emailInput = form.querySelector ? form.querySelector('input[type="email"], input[name*="email" i], input[autocomplete="email"]') : null;
        const d = resolveDomain();
        if (emailInput && emailInput.value) {
          rememberEmailValue(d, emailInput.value);
        }
        if (emailInput || (typeof findEmailOnPage === "function" && findEmailOnPage())) {
          recordLoginRequest(d, "form_submit");
          notifyCaptured(d, "form_submit");
        }
      } catch (e) {}
    }, true);
    return true;
  }

  function detectPageError() {
    // 1. URL search or hash param indicating failure (e.g. ?incorrect=true, ?error=..., ?failed=..., Cloudflare Access unauthorized)
    try {
      const search = (typeof window !== "undefined" && window.location && window.location.search) || "";
      const hash = (typeof window !== "undefined" && window.location && window.location.hash) || "";
      if (/(?:incorrect|error|failed|invalid|bad_code|bad-code|__cf_access_message|unauthorized|access_denied)/i.test(search + " " + hash)) {
        return { hasError: true, reason: "url_param" };
      }
    } catch (e) {}

    // 2. Look for error containers and messages in DOM
    if (typeof document !== "undefined" && document.body) {
      const errorSelectors = [
        '[role="alert"]',
        '.alert-danger',
        '.alert-error',
        '.alert-warning',
        '.alert',
        '.error',
        '.error-message',
        '.notification-error',
        '.text-danger',
        '.text-destructive',
        '.invalid-feedback',
        '.auth0-global-message-error',
        '.auth0-lock-error-msg',
        '#error',
        '#login-error',
        '.login-error'
      ];
      const errorTextRegex = /(?:incorrect|invalid|wrong|expired|failed|not\s*valid|has\s*expired)\s*(?:or\s+expired\s+)?(?:verification\s*|security\s*|auth\s*|login\s*|one-time\s*)?(?:code|passcode|token|pin|otp)?|wrong\s+email\s+or\s+verification\s+code|(?:code|passcode|token|pin|otp)\s*(?:is\s*)?(?:incorrect|invalid|wrong|expired|not\s*valid|has\s*expired)|(?:that\s+account\s+)?does\s+not\s+have\s+access|unauthorized|验证码.*?(?:错误|不正确|有误|已过期|无效)|認証コード.*?(?:正しくありません|無効|切れています)/i;
      const isStaticResendOrHelpHint = (text, el) => {
        if (!text) return false;
        // Static resend/help prompts on normal OTP forms (e.g. "您的验证码已过期或您没有收到？ 重新发送验证码",
        // "Code expired or didn't receive it? Resend code") must never be misclassified as active auth errors.
        if (/[?？]/.test(text) && /(?:没收到|没有收到|未收到|重新发送|重发|did\s+not\s+(?:get|receive)|didn['’]?t\s+(?:receive|get)|not\s+received?|haven['’]?t\s+received|re-?send|或您没有|或未收到)/i.test(text)) {
          return true;
        }
        if (/^(?:did\s+your|has\s+your|haven['’]?t\s+received|did\s+not\s+(?:get|receive)|didn['’]?t\s+(?:receive|get)|如果.*?(?:过期|没收到)|您的验证码已过期或)/i.test(text)) {
          return true;
        }
        if (el && typeof el.querySelector === "function") {
          const actionChild = el.querySelector("a, button");
          if (actionChild) {
            const childTxt = (actionChild.textContent || "").trim();
            if (/(?:re-?send|重新发送|重发|再次发送|send\s+again)/i.test(childTxt)) {
              return true;
            }
          }
        }
        return false;
      };

      for (const sel of errorSelectors) {
        const els = document.querySelectorAll(sel);
        for (const el of els) {
          const text = (el.textContent || "").trim();
          if (text.length > 0 && text.length < 300 && !isStaticResendOrHelpHint(text, el) && errorTextRegex.test(text)) {
            return { hasError: true, reason: "dom_alert", text };
          }
        }
      }

      // Check general elements for exact Bandwagon "Incorrect code, please try again", Cloudflare Access "That account does not have access.", or similar
      const paragraphs = document.querySelectorAll("p, div, span, label");
      for (const el of paragraphs) {
        if (el.children.length > 2) continue;
        const text = (el.textContent || "").trim();
        if (text.length > 0 && text.length < 150 && !isStaticResendOrHelpHint(text, el)) {
          if (/incorrect\s*code(?:,\s*please\s*try\s*again)?/i.test(text) ||
              /wrong\s+email\s+or\s+verification\s+code/i.test(text) ||
              /invalid\s*(?:or\s+expired\s+)?(?:two-factor|verification|login|authentication|security)?\s*(?:code|otp)/i.test(text) ||
              /(?:code|otp)\s+(?:is\s+)?(?:invalid|incorrect|expired)/i.test(text) ||
              /(?:that\s+account\s+)?does\s+not\s+have\s+access/i.test(text) ||
              /验证码.*?(?:错误|不正确|有误|已过期|无效)|(?:无效|过期|错误)的?验证码/i.test(text)) {
            return { hasError: true, reason: "dom_text", text };
          }
        }
      }
    }

    return { hasError: false };
  }

  function isCodeRejected(code, messageId, receivedAtMs, domain, options) {
    const opts = options || {};
    if (!code) return true;
    const cleanCode = String(code).trim();
    const upperCode = cleanCode.toUpperCase();
    const cleanMsgId = messageId ? String(messageId).trim() : null;
    const state = getAuthState(domain);
    const pageErr = detectPageError();

    // 0. Race guard (A): a candidate received before this login attempt's lower bound
    // is stale by definition — a later "Send login code" invalidated it server-side.
    const recMs = Number(receivedAtMs) || 0;
    const staleToleranceMs = typeof RACE_STALE_TOLERANCE_MS === "number" ? RACE_STALE_TOLERANCE_MS : 5000;
    let guardSinceMs = 0;
    if (opts.sinceTimeMs !== undefined) {
      guardSinceMs = Number(opts.sinceTimeMs) || 0;
    } else if (typeof getRaceGuardSinceMs === "function") {
      guardSinceMs = getRaceGuardSinceMs(domain);
    } else if (state.lastFailedAt) {
      guardSinceMs = state.lastFailedAt; // legacy isolated-harness fallback
    }
    if (recMs > 0 && guardSinceMs > 0 && recMs < guardSinceMs - staleToleranceMs) {
      return true;
    }

    // 1. Explicitly rejected/failed code (case-insensitive)
    if (state.failedCodes && state.failedCodes.some(fc => fc.toUpperCase() === upperCode)) {
      return true;
    }

    // 2. Explicitly rejected/failed message ID
    if (cleanMsgId && state.failedMessageIds && state.failedMessageIds.includes(cleanMsgId)) {
      return true;
    }

    const submitCount = (state.submissionCounts && (state.submissionCounts[cleanCode] || state.submissionCounts[upperCode])) || 0;

    // 3. Current code matches last submitted code and page has error or code was submitted
    if (state.lastSubmittedCode && upperCode === state.lastSubmittedCode.toUpperCase()) {
      if (pageErr.hasError || submitCount >= 1) {
        return true;
      }
    }

    // 4. Max submit limit: if code was submitted >= 1 time already
    if (submitCount >= 1) {
      return true;
    }

    // 5. Error banner guardrail: if error is on page, reject any code received before or at failure time
    if (pageErr.hasError) {
      const failureTime = state.lastFailedAt || Date.now();
      if (recMs > 0 && recMs <= failureTime) {
        return true;
      }
    }

    // 6. Timestamp check against lastFailedAt
    if (state.lastFailedAt && state.lastFailedAt > 0) {
      if (recMs > 0 && recMs <= state.lastFailedAt) {
        return true;
      }
    }

    return false;
  }

  function buildApiQuery(domain, account, options = {}) {
    let q = `domain=${encodeURIComponent(domain)}`;
    let safeAccount = account ? String(account).trim() : "";
    if (safeAccount && safeAccount.includes("@")) {
      // Normalize bullet/asterisk masking characters used by MFA pages (e.g. `1••••@g••••.c••`)
      safeAccount = safeAccount.replace(/[•●∗]/g, "*");
      // Defensive TLD-boundary sanitization against glued DOM text (e.g. 'user@example.org' + 'Verification')
      const atIdx = safeAccount.lastIndexOf("@");
      const local = safeAccount.slice(0, atIdx).replace(/^[<(\['"]+/, "");
      const domRaw = safeAccount.slice(atIdx + 1).replace(/[>'\])".,;:!?]+$/, "");
      const labels = domRaw.split(".").filter(Boolean);
      if (labels.length >= 2) {
        const commonTlds = new Set(["com", "org", "net", "edu", "gov", "mil", "int", "info", "biz", "pro", "xyz", "io", "ai", "co", "me", "us", "uk", "ca", "au", "de", "fr", "jp", "cn", "sg", "hk", "tw", "kr", "eu", "app", "dev", "cloud", "tech"]);
        while (labels.length >= 3) {
          const prev = labels[labels.length - 2];
          const last = labels[labels.length - 1];
          if ((commonTlds.has(prev.toLowerCase()) || prev.includes("*")) && /^[a-z*]+$/.test(prev) && /^[A-Z]/.test(last)) {
            labels.pop();
          } else {
            break;
          }
        }
        let tld = labels[labels.length - 1];
        if (tld.includes("*")) {
          // Preserve `*` wildcards in masked TLDs (e.g. `c**`), stripping only non-email noise or glued UI suffixes
          tld = tld.replace(/[^a-zA-Z*]+.*$/, "");
          const maskedGlue = tld.match(/^([a-zA-Z]*\*+)([A-Z][a-zA-Z]*)$/);
          if (maskedGlue && /^(?:verification|verify|code|enter|check|inbox|didn|resend|submit|continue|login|signin|signup|back|next|please|confirm|passcode|otp|token|expires|valid|security|auth|account|email|click|step|your|sent)/i.test(maskedGlue[2])) {
            tld = maskedGlue[1];
          }
          labels[labels.length - 1] = tld;
        } else if (!/^xn--/i.test(tld)) {
          const alphaPrefix = tld.match(/^([a-zA-Z]{2,})(?=[^a-zA-Z])/);
          if (alphaPrefix) tld = alphaPrefix[1];
          const camelGlue = tld.match(/^([a-z]{2,10}|[A-Z][a-z]{1,9})([A-Z][a-zA-Z]*)$/);
          if (camelGlue) tld = camelGlue[1];
          else if ((/^[A-Z]+$/.test(tld) || /^[a-z]+$/.test(tld)) && !commonTlds.has(tld.toLowerCase()) && tld.length >= 6) {
            const sameCaseGlue = tld.match(/^(com|org|net|edu|gov|mil|info|biz|pro|xyz|app|dev|cloud|tech|io|ai|co|me|us|uk|ca|au|de|fr|jp|cn|sg|hk|tw|kr|gg|so|sh|eu)(verification|verify|code|enter|check|inbox|didn|resend|submit|continue|login|signin|signup|back|next|please|confirm|passcode|otp|token|expires|valid|security|auth|account|email|click|step|your|sent)[a-z]*$/i);
            if (sameCaseGlue) tld = sameCaseGlue[1];
          }
          labels[labels.length - 1] = tld;
        }
        safeAccount = `${local}@${labels.join(".")}`;
      }
    }
    if (safeAccount) {
      q += `&account=${encodeURIComponent(safeAccount)}`;
    }
    if (options && options.allowExpired !== true) {
      q += `&allow_expired=0`;
    }
    if (options && options.strictAccount && safeAccount) {
      q += `&strict_account=1`;
    }
    if (typeof detectPageBrandHint === "function") {
      const hint = detectPageBrandHint();
      if (hint) {
        q += `&hint=${encodeURIComponent(hint)}`;
      }
    }
    const state = getAuthState(domain);
    if (state.failedCodes && state.failedCodes.length > 0) {
      q += `&exclude_codes=${encodeURIComponent(state.failedCodes.join(","))}`;
    }
    if (state.failedMessageIds && state.failedMessageIds.length > 0) {
      q += `&exclude_message_ids=${encodeURIComponent(state.failedMessageIds.join(","))}`;
    }
    // First query MUST carry a lower bound: the next code only exists after the
    // login request / resend click (Cloudflare Access invalidates older codes).
    let sinceMs = 0;
    if (options && options.sinceTimeMs !== undefined) {
      sinceMs = Number(options.sinceTimeMs) || 0;
    } else if (typeof getRaceGuardSinceMs === "function") {
      sinceMs = getRaceGuardSinceMs(domain);
    } else if (state.lastFailedAt) {
      sinceMs = state.lastFailedAt; // legacy isolated-harness fallback
    }
    if (sinceMs > 0) {
      const sinceSec = Math.floor(sinceMs / 1000);
      q += `&since_time=${encodeURIComponent(sinceSec)}`;
    }
    return q;
  }

  function isInteractiveElement(el) {
    if (!el || el.disabled || el.readOnly) return false;
    if (el.type === "hidden" || el.isConnected === false || el.inert) return false;
    if (el.matches && el.matches(":disabled")) return false;
    if (typeof el.getAttribute === "function") {
      if (el.getAttribute("aria-readonly") === "true" || el.getAttribute("aria-hidden") === "true" || el.getAttribute("aria-disabled") === "true") {
        return false;
      }
    }
    const style = typeof window !== "undefined" && window.getComputedStyle ? window.getComputedStyle(el) : { display: "block", visibility: "visible", opacity: "1" };
    if (style.display === "none" || style.visibility === "hidden") return false;
    if (el.getClientRects && !el.getClientRects().length) return false;
    // Transparent inputs are legitimate only for a rendered input-otp overlay.
    const overlay = el.getAttribute && el.getAttribute("data-input-otp") === "true" &&
      el.closest && el.closest("[data-input-otp-container]");
    if (overlay && (!overlay.getClientRects().length ||
        (overlay.checkVisibility && !overlay.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })))) return false;
    if (!overlay && parseFloat(style.opacity) === 0) return false;
    if (el.checkVisibility && !el.checkVisibility({ checkOpacity: !overlay, checkVisibilityCSS: true })) return false;
    if (typeof el.getBoundingClientRect === "function") {
      const rect = el.getBoundingClientRect();
      if (rect && (rect.width === 0 || rect.height === 0)) {
        return false;
      }
    }
    // OTP inputs are never placed inside navigation bars, sidebars, headers, footers, or cookie consent banners
    if (el.closest) {
      if (el.closest('nav, aside, header, footer, [hidden], [inert], [role="navigation"], [role="tablist"], [aria-hidden="true"], [id*="cookie" i], [class*="cookie" i], [id*="consent" i], [class*="consent" i]')) {
        return false;
      }
    }
    return true;
  }

  function isUnambiguousVerificationInput(el) {
    if (!el) return false;
    const maxLenVal = typeof el.getAttribute === "function" ? el.getAttribute("maxlength") : el.maxLength;
    const sizeVal = typeof el.getAttribute === "function" ? el.getAttribute("size") : el.size;
    const name = (el.name || "").toLowerCase();
    const id = (el.id || "").toLowerCase();
    const className = typeof el.className === "string" ? el.className.toLowerCase() : (typeof el.getAttribute === "function" ? (el.getAttribute("class") || "") : "").toLowerCase();

    const parsedMaxLen = parseInt(maxLenVal, 10);
    const parsedSize = parseInt(sizeVal, 10);
    const isShortCodeLen = (isNaN(parsedMaxLen) || (parsedMaxLen > 0 && parsedMaxLen <= 8)) && (isNaN(parsedSize) || (parsedSize > 0 && parsedSize <= 8));
    const isUnambiguousCodeIdOrName = /^(?:code|vcode|pin)$/i.test(name) || /^(?:code|vcode|pin)$/i.test(id) || /(?:^|[\W_])(?:code|vcode|pin)(?:[\W_]|$)/i.test(name) || /(?:^|[\W_])(?:code|vcode|pin)(?:[\W_]|$)/i.test(id) || /(?:^|[\W_]|(?<=[a-z])(?=[A-Z]))(?:(?:code|pin|otp)[-_ ]*input|input[-_ ]*code)/i.test(className);

    let isInAuthOrVerificationContext = false;
    try {
      const formEl = el.form || (el.closest ? el.closest("form") : null);
      if (formEl) {
        const formMeta = `${formEl.id || ""} ${typeof formEl.className === "string" ? formEl.className : ""} ${formEl.action || ""}`.toLowerCase();
        if (/(?:verify|verification|auth0[-_ ]*lock|auth|login|otp|two[-_ ]*factor|2fa|totp|security|code|cloudflare|access)/i.test(formMeta)) {
          isInAuthOrVerificationContext = true;
        }
      }
      if (!isInAuthOrVerificationContext && el.closest) {
        const containerEl = el.closest("[class*='verify' i], [class*='auth0-lock' i], [class*='auth' i], [class*='login' i], [class*='otp' i], [class*='2fa' i], [class*='code' i], [id*='verify' i], [id*='auth' i]");
        if (containerEl) {
          isInAuthOrVerificationContext = true;
        }
      }
      if (!isInAuthOrVerificationContext && typeof window !== "undefined" && window.location) {
        const loc = `${window.location.hostname || ""} ${window.location.pathname || ""} ${window.location.search || ""}`.toLowerCase();
        if (/(?:cloudflareaccess|cloudflare|access|login|auth|verify|verification)/i.test(loc)) {
          isInAuthOrVerificationContext = true;
        }
      }
    } catch (e) {}

    return isShortCodeLen && isUnambiguousCodeIdOrName && (isInAuthOrVerificationContext || /(?:code|pin|otp)/i.test(className));
  }

  function isDisqualifiedInput(el) {
    const options = (arguments.length > 1 && arguments[1] && typeof arguments[1] === "object") ? arguments[1] : {};
    const wantDiag = Boolean(options.returnDiagnostic);
    const effectiveEmailOnly = typeof options.emailOnlyMode === "boolean"
      ? options.emailOnlyMode
      : (typeof emailOnlyMode === "boolean" ? emailOnlyMode : true);
    const effectiveBlockedTerms = Array.isArray(options.customBlockedTerms)
      ? options.customBlockedTerms
      : (typeof customBlockedTerms !== "undefined" && Array.isArray(customBlockedTerms) ? customBlockedTerms : []);

    let name = "";
    let id = "";
    let placeholder = "";
    let aria = "";
    let labelText = (options.label || "").toLowerCase().trim();

    const finish = (disqualified, rule_id, reason, channel) => {
      if (!wantDiag) return Boolean(disqualified);
      return {
        disqualified: Boolean(disqualified),
        qualified: !disqualified,
        rule_id: rule_id || (disqualified ? "disqualified" : "qualified_email_otp"),
        reason: reason || "",
        channel: channel || (disqualified ? "blocked" : "email_otp"),
        label: labelText || placeholder || aria || name || id || "input",
        input_summary: `${(el && el.tagName ? el.tagName : "INPUT").toLowerCase()}[name="${name}" id="${id}" placeholder="${placeholder}"]`
      };
    };

    if (!el) return finish(true, "null_element", "Element is null or undefined", "none");
    const type = (el.type || "").toLowerCase();
    if (["hidden", "checkbox", "radio", "file", "submit", "button", "reset", "image", "date", "time", "datetime-local", "month", "week", "color", "range", "url", "search"].includes(type)) {
      return finish(true, "non_otp_input_type", `Input type '${type}' is not a verification code field`, "none");
    }
    if (typeof el.getAttribute === "function") {
      const role = (el.getAttribute("role") || "").toLowerCase();
      if (["button", "tab", "menuitem", "link", "checkbox", "radio", "progressbar", "navigation"].includes(role)) {
        return finish(true, "non_otp_aria_role", `ARIA role '${role}' is not an input field`, "none");
      }
    }

    name = (el.name || "").toLowerCase();
    id = (el.id || "").toLowerCase();
    placeholder = (el.placeholder || "").toLowerCase();
    aria = (typeof el.getAttribute === "function" ? (el.getAttribute("aria-label") || "") : "").toLowerCase();
    const auto = (typeof el.getAttribute === "function" ? (el.getAttribute("autocomplete") || "") : (el.autocomplete || "")).toLowerCase();
    const testId = (typeof el.getAttribute === "function" ? (el.getAttribute("data-testid") || "") : "").toLowerCase();
    const titleAttr = (typeof el.getAttribute === "function" ? (el.getAttribute("title") || "") : (el.title || "")).toLowerCase();
    const className = typeof el.className === "string" ? el.className.toLowerCase() : (typeof el.getAttribute === "function" ? (el.getAttribute("class") || "") : "").toLowerCase();

    // Check associated label text
    try {
      if (!labelText && typeof document !== "undefined") {
        if (el.id) {
          const lbl = document.querySelector(`label[for="${el.id}"]`);
          if (lbl) labelText = (lbl.textContent || "").toLowerCase().trim();
        }
        if (!labelText && el.closest) {
          const parentLabel = el.closest("label");
          if (parentLabel) labelText = (parentLabel.textContent || "").toLowerCase().trim();
        }
        if (!labelText && typeof el.getAttribute === "function") {
          const ariaId = el.getAttribute("aria-labelledby");
          if (ariaId) {
            const al = document.getElementById(ariaId);
            if (al) labelText = (al.textContent || "").toLowerCase().trim();
          }
        }
        if (!labelText && el.parentElement) {
          const wrapper = el.closest ? el.closest(".form-group, .field, .form-item, .form-row, .control-group, .input-group, [class*='form-group' i], [class*='form-item' i], [class*='form-field' i], [class*='field' i], [class*='control' i], fieldset, tr") : null;
          const container = wrapper || el.parentElement;
          const groupLabel = container ? container.querySelector("label, [role='label'], .control-label, .form-label, .field-label, [class*='label' i]") : null;
          if (groupLabel && groupLabel !== el) {
            labelText = (groupLabel.textContent || "").toLowerCase().trim();
          }
        }
        if (!labelText && el.previousElementSibling) {
          const prev = el.previousElementSibling;
          if (prev.tagName === "LABEL" || (prev.className && typeof prev.className === "string" && /label|title/i.test(prev.className))) {
            labelText = (prev.textContent || "").toLowerCase().trim();
          }
        }
      }
    } catch (e) {}

    const combined = `${name} ${id} ${placeholder} ${aria} ${testId} ${auto} ${titleAttr} ${className} ${labelText}`;

    // Wizard / Stepper / Navigation / Section / Toggle elements (e.g. step-2fa, nav-2fa, tab-2fa, sidebar-2fa)
    const stepperRegex = /(?:^|[\W_])(?:step|stepper|nav|navbar|sidebar|tab|tabs|section|menu|wizard|progress|stage|status|toggle|switch|enable|disable|breadcrumb)(?:[\W_]|$)/i;
    if (stepperRegex.test(name) || stepperRegex.test(id) || stepperRegex.test(testId) || stepperRegex.test(className)) {
      if (!/(?:code|passcode|pin\b|token)/i.test(combined)) {
        return finish(true, "navigation_or_stepper", "Stepper, tab, or navigation control", "none");
      }
    }

    // Disqualify elements inside navigation, sidebar, header, footer, tabs, or cookie/consent banners
    if (el.closest) {
      if (el.closest('nav, aside, header, footer, [role="navigation"], [role="tablist"], [role="tab"], [aria-hidden="true"], [id*="cookie" i], [class*="cookie" i], [id*="consent" i], [class*="consent" i]')) {
        return finish(true, "structural_chrome_container", "Inside navigation, header, footer, or consent banner", "none");
      }
    }

    // Existing filled value check (URL, email, persona links, long text > 12 chars)
    if (typeof el.value === "string" && el.value.trim().length > 0) {
      const v = el.value.trim();
      if (/^https?:\/\/|^www\./i.test(v) || v.includes("://") || v.includes("perso.na") || v.length > 12) {
        return finish(true, "existing_non_otp_value", "Existing value is a URL or long text (>12 chars)", "none");
      }
    }

    const maxLenVal = typeof el.getAttribute === "function" ? el.getAttribute("maxlength") : el.maxLength;
    const sizeVal = typeof el.getAttribute === "function" ? el.getAttribute("size") : el.size;
    const maxLenAttr = parseInt(maxLenVal, 10);
    const sizeAttr = parseInt(sizeVal, 10);

    // Location & surrounding container context inspection
    let locHost = (options.hostname || "").toLowerCase();
    let locPath = (options.pathname || "").toLowerCase();
    try {
      if (typeof window !== "undefined" && window.location) {
        if (!locHost) locHost = (window.location.hostname || "").toLowerCase();
        if (!locPath) locPath = (window.location.pathname || "").toLowerCase();
      }
    } catch (e) {}

    const isCloudflareAccess = /(?:cloudflareaccess\.com)/i.test(locHost) || /\/cdn-cgi\/access\//i.test(locPath);

    let containerPrimaryText = (options.contextText || "").toLowerCase();
    let hasSiblingCardFields = false;
    let hasSiblingPhoneFields = false;
    let formMetaText = "";

    try {
      const formEl = el.form || (el.closest ? el.closest("form") : null);
      if (formEl) {
        const fAction = (typeof formEl.getAttribute === "function" ? formEl.getAttribute("action") : formEl.action) || "";
        const fId = formEl.id || "";
        const fName = formEl.name || "";
        const fCls = typeof formEl.className === "string" ? formEl.className : (typeof formEl.getAttribute === "function" ? formEl.getAttribute("class") : "") || "";
        formMetaText = `${fAction} ${fId} ${fName} ${fCls}`.toLowerCase();
      }

      const dialogOrCardEl = (el.closest && el.closest('form, fieldset, [role="dialog"], [role="alertdialog"], [class*="modal" i], [class*="dialog" i], [class*="popup" i], [class*="drawer" i], .card, .checkout')) || formEl;
      const authWrapEl = el.closest && el.closest('[class*="payment" i], [class*="checkout" i], [class*="billing" i], [class*="auth" i], [class*="verify" i], [class*="login" i], [class*="sign" i], [class*="passport" i], [class*="mfa" i], [class*="2fa" i]');

      // Climb up local ancestors (up to 6 levels, stopping before BODY/HTML/MAIN) so single-row wrappers
      // (e.g. div.code-row inside div.login-container on Xiaohongshu) expand to the full login/verification panel
      let localPanelEl = el.parentElement || null;
      let steps = 0;
      while (localPanelEl && localPanelEl.parentElement && steps < 6) {
        const parent = localPanelEl.parentElement;
        const pTag = (parent.tagName || "").toUpperCase();
        if (pTag === "BODY" || pTag === "HTML" || pTag === "MAIN") break;
        const pTextLen = (parent.textContent || "").length;
        if (pTextLen > 2400) break;
        const currInputs = typeof localPanelEl.querySelectorAll === "function" ? localPanelEl.querySelectorAll("input").length : 0;
        const pClsAndId = `${typeof parent.className === "string" ? parent.className : ""} ${parent.id || ""}`;
        if (currInputs <= 1 || /(?:login|auth|verify|sign|modal|dialog|form|card|panel|box|container|right|content|passport|sms|phone|mobile|account)/i.test(pClsAndId)) {
          localPanelEl = parent;
          steps++;
        } else {
          break;
        }
      }

      const primaryScopeEl = dialogOrCardEl || localPanelEl || authWrapEl || el.parentElement || (!options.isSyntheticSample && typeof document !== "undefined" ? document.body : null);
      const scopeSet = [];
      for (const candidate of [primaryScopeEl, localPanelEl, authWrapEl, formEl]) {
        if (candidate && !scopeSet.includes(candidate)) {
          scopeSet.push(candidate);
        }
      }

      const switcherPhraseRegex = /(?:instead|another\s+way|other\s+method|other\s+options?|try\s+another|switch\s+to|use\s+(?:authenticator|authentication\s+app|2fa\s+app|sms|phone|mobile|text|passkey|security\s+key|backup|recovery)|verify\s+(?:via|with|by|using)\s+(?:sms|phone|authenticator)|其他(?:验证)?方式|换一种方式|切换验证方式|使用(?:身份)?验证器|使用短信验证|使用手机验证)/i;
      let cardSignals = 0;
      let phoneSignals = 0;
      const siblingInputHints = [];

      for (const scopeEl of scopeSet) {
        if (typeof scopeEl.querySelectorAll === "function") {
          const siblingNodes = scopeEl.querySelectorAll("input, select, label, legend, h1, h2, h3, h4, [class*='label' i], [class*='title' i], [class*='header' i], [class*='tab' i], [class*='prefix' i], [class*='country' i], [class*='area' i]");
          for (const node of siblingNodes) {
            if (node === el) continue;
            const nTag = (node.tagName || "").toUpperCase();
            const nType = (node.type || "").toLowerCase();
            const nAuto = (typeof node.getAttribute === "function" ? (node.getAttribute("autocomplete") || "") : (node.autocomplete || "")).toLowerCase();
            const nName = (node.name || "").toLowerCase();
            const nId = (node.id || "").toLowerCase();
            const nPh = (node.placeholder || "").toLowerCase();
            const nAria = (typeof node.getAttribute === "function" ? (node.getAttribute("aria-label") || "") : "").toLowerCase();
            const nTestId = (typeof node.getAttribute === "function" ? (node.getAttribute("data-testid") || "") : "").toLowerCase();
            const nCls = typeof node.className === "string" ? node.className.toLowerCase() : (typeof node.getAttribute === "function" ? (node.getAttribute("class") || "") : "").toLowerCase();
            const nTxt = (nTag !== "INPUT" && nTag !== "SELECT" ? (node.textContent || "") : "").toLowerCase();
            const nMeta = `${nAuto} ${nName} ${nId} ${nPh} ${nAria} ${nTestId} ${nCls} ${nTxt}`;

            if (nTag === "INPUT" || nTag === "SELECT") {
              if (nPh) siblingInputHints.push(nPh);
              if (nAria) siblingInputHints.push(nAria);
              const nMaxLenVal = typeof node.getAttribute === "function" ? node.getAttribute("maxlength") : node.maxLength;
              const nMaxLen = parseInt(nMaxLenVal, 10);
              const isSiblingOtpBox = (!isNaN(nMaxLen) && nMaxLen <= 8)
                || /(?:code|otp|pin|token|verify|passcode|验证码|校验码|动态码|認証コード)/i.test(`${nName} ${nId} ${nPh} ${nAria}`);

              if (!isSiblingOtpBox && nType !== "hidden" && nType !== "checkbox" && nType !== "radio" && nType !== "submit" && nType !== "button") {
                if (/(?:^|[\s_-])(?:tel|tel-national|tel-local|tel-country-code|mobile)(?:$|[\s_-])/i.test(nAuto)
                    || /(?:phone[-_ ]*num(?:ber)?|mobile[-_ ]*num(?:ber)?|tel[-_ ]*num(?:ber)?|cell[-_ ]*phone|telephone|手机号|手机号码|输入手机号|请输入手机号|填写手机号|电话号码|联系电话|本机号码|電話番号|携帯番号|携帯電話番号|휴대폰\s*번호|전화번호|số\s*điện\s*thoại|เบอร์โทรศัพท์|เบอร์มือถือ)/i.test(nMeta)
                    || ((/(?:^|[\W_])(?:phone|mobile|tel|cellphone|phonenumber|mobilenumber|user_phone|user_mobile|login_phone)(?:[\W_]|$)/i.test(`${nName} ${nId}`)) && !/(?:email|mail)/i.test(`${nName} ${nId}`))
                    || (nType === "tel" && (isNaN(nMaxLen) || nMaxLen >= 10))) {
                  phoneSignals++;
                }
              }
            }

            if (/(?:^|[\s_-])cc-(?:number|exp|exp-month|exp-year|name|type|csc)(?:$|[\s_-])/i.test(nAuto)
                || /(?:credit\s*\/?\s*debit\s*card|credit\s+or\s+debit\s+card|select\s+your\s+payment\s+method|saved\s+payment\s+methods|card\s*number|cardholder|name\s+on\s+card|expiration\s*date|expiry\s*date|mm\s*\/\s*yy|信用卡|借记卡|银行卡号)/i.test(nMeta)) {
              cardSignals++;
            }
          }
        }

        let rawScope = (scopeEl.textContent || "").slice(0, 1600).toLowerCase();
        if (typeof scopeEl.querySelectorAll === "function") {
          const switchers = scopeEl.querySelectorAll('a, button, [role="button"], [role="link"], nav, footer, [class*="switch" i], [class*="alternate" i], [class*="another-way" i], [class*="try-another" i]');
          for (const sw of switchers) {
            const swTxt = (sw.textContent || "").trim().toLowerCase();
            const swCls = typeof sw.className === "string" ? sw.className : "";
            const isExplicitSwitcherContainer = /(?:switch|alternate|another-way|try-another)/i.test(swCls);
            if (swTxt && swTxt.length > 0 && swTxt.length < 200 && (isExplicitSwitcherContainer || switcherPhraseRegex.test(swTxt))) {
              rawScope = rawScope.split(swTxt).join(" ");
            }
          }
        }
        if (rawScope.trim()) {
          containerPrimaryText = `${containerPrimaryText} ${rawScope}`.trim();
        }
      }

      if (siblingInputHints.length > 0) {
        containerPrimaryText = `${containerPrimaryText} ${siblingInputHints.join(" ")}`.trim();
      }
      if (cardSignals >= 1) {
        hasSiblingCardFields = true;
      }
      if (phoneSignals >= 1) {
        hasSiblingPhoneFields = true;
      }
    } catch (e) {}

    if (/(?:credit\s*\/?\s*debit\s*card|credit\s+or\s+debit\s+card|select\s+your\s+payment\s+method|saved\s+payment\s+methods|card\s*number[\s\S]{0,120}(?:expiration|expiry|mm\s*\/\s*yy))/i.test(containerPrimaryText)) {
      hasSiblingCardFields = true;
    }

    // Custom user-configured blocked keywords ("能调")
    if (effectiveBlockedTerms && effectiveBlockedTerms.length > 0) {
      for (const rawTerm of effectiveBlockedTerms) {
        const term = String(rawTerm || "").trim().toLowerCase();
        if (term && (combined.includes(term) || containerPrimaryText.includes(term))) {
          return finish(true, "custom_blocked_term", `Blocked by custom keyword '${rawTerm}'`, "custom_blocked");
        }
      }
    }

    const hasPhoneOrSmsSignalInContext = hasSiblingPhoneFields
      || /(?:sms|text\s+message|phone\s+number|mobile\s+number|whatsapp|手机号|手机号码|短信|手机验证|手机登录|语音验证码|電話番号|携帯番号|휴대폰|문자\s*인증|số\s*điện\s*thoại|เบอร์โทรศัพท์)/i.test(`${combined} ${containerPrimaryText} ${formMetaText}`);

    const hasExplicitEmailContext = isCloudflareAccess
      || /(?:email[-_ ]*(?:verification[-_ ]*|auth(?:entication)?[-_ ]*|login[-_ ]*|security[-_ ]*)?(?:code|otp|pin|token|passcode)|code[-_ ]*sent[-_ ]*to[-_ ]*email|邮箱验证码|邮件验证码|邮箱校验码|邮件校验码|メールアドレス認証)/i.test(combined)
      || /(?:check\s+your\s+email(?:\s+inbox)?|sent\s+(?:it\s+|a\s+code\s+|the\s+code\s+)?to\s+your\s+email|we\s+(?:just\s+|have\s+)?emailed\s+(?:you|(?:the\s+|a\s+|your\s+)?(?:\d+[- ]*(?:digit|char(?:acter)?|letter)\s+)?(?:verification\s+|authentication\s+|security\s+|login\s+|one[-_ ]*time\s+)?(?:code|passcode|pin|otp)(?:\s+to)?)|email\s+with\s+(?:a|the)\s+(?:verification\s+|authentication\s+|security\s+|login\s+|one[-_ ]*time\s+)?(?:code|passcode|pin|otp)|enter\s+the\s+code\s+(?:sent|emailed)\s+to\s+your\s+email|发送(?:至|到).*?邮箱|已向.*?邮箱.*?发送|邮箱中的验证码|查收.*?邮件|查收.*?邮箱|メール(?:アドレス)?に.*?送信|メールに記載された)/i.test(containerPrimaryText)
      || /(?:(?:sent|emailed)\s+(?:the\s+|a\s+|your\s+)?(?:\d+[- ]*(?:digit|char(?:acter)?|letter)\s+)?(?:verification\s+|authentication\s+|security\s+|login\s+|device\s+|auth\s+|one[-_ ]*time\s+)?(?:code|passcode|pin|otp|email)\s+to|(?:verification|authentication|security|confirmation)\s+code\s+(?:sent|emailed)\s+to|email\s+with\s+(?:a|the)\s+[\w\s-]{0,30}(?:code|passcode|pin|otp)\s+(?:was|has\s+been)\s+sent\s+to|(?:code|passcode|pin|otp)\s+(?:was|has\s+been)\s+(?:sent|emailed)\s+to|已(?:将.*?验证码)?发送(?:至|到)|已向)\s*:?\s*[^\s,;:]{1,64}@[^\s,;:]{1,64}/i.test(containerPrimaryText)
      || (!hasPhoneOrSmsSignalInContext && /(?:check\s+your\s+inbox|enter\s+the\s+(?:authentication|verification|security|login|confirmation)\s+code\s+you\s+have\s+received)/i.test(containerPrimaryText));

    // =========================================================================
    // PRIORITY GATE A: Credit / Debit Card & Payment Checkout Disqualification
    // =========================================================================
    // A1. W3C autocomplete="cc-*" or explicit CVV/CVC/CSC/Card attributes
    if (/(?:^|[\s_-])cc-(?:csc|number|exp|exp-month|exp-year|name|given-name|additional-name|family-name|type)(?:$|[\s_-])/i.test(auto)
        || /(?:^|[\W_])(?:cvv\d?|cvc\d?|cid|csc|card[-_ ]*csc|card[-_ ]*cvv|card[-_ ]*cvc|card[-_ ]*security[-_ ]*code|security[-_ ]*code[-_ ]*on[-_ ]*(?:the\s*)?(?:back|front)|back[-_ ]*of[-_ ]*(?:your[-_ ]*)?card|3[-_ ]*digit[-_ ]*security[-_ ]*code|4[-_ ]*digit[-_ ]*security[-_ ]*code|card[-_ ]*verification[-_ ]*value|card[-_ ]*pin)(?:[\W_]|$)/i.test(combined)
        || /(?:credit[-_ ]*card|debit[-_ ]*card|card[-_ ]*num(?:ber)?|cardnumber|name[-_ ]*on[-_ ]*card|cardholder|card[-_ ]*holder|expir(?:y|ation)[-_ ]*(?:date|month|year)?|mm\s*\/\s*yy|iban|routing[-_ ]*num(?:ber)?|bank[-_ ]*account[-_ ]*num)/i.test(combined)) {
      return finish(true, "card_payment_field", "Credit/Debit card or CVV/CVC/CSC payment field detected", "card_payment_blocked");
    }

    // A2. 3-digit maxlength/size or "123" CVV placeholder (Email OTPs are 4-10 chars, never 3-digit CVV)
    if (maxLenAttr === 3 || sizeAttr === 3 || (placeholder === "123" && /(?:security|cvv|cvc|csc|card|安全码)/i.test(combined + " " + containerPrimaryText))) {
      return finish(true, "card_cvv_3digit", "3-digit length or CVV placeholder indicates Credit/Debit card security code", "card_payment_blocked");
    }

    // A3. Payment gateway iframe host, checkout URL path, or enclosing form with sibling card fields
    const isPaymentGatewayFrame = /(?:^|\.)(?:payment\.www\.linkedin\.com|payment\.linkedin\.com|js\.stripe\.com|hooks\.stripe\.com|checkout\.stripe\.com|m\.stripe\.network|checkoutshopper[-a-z0-9]*\.adyen\.com|adyen\.com|assets\.braintreegateway\.com|braintreegateway\.com|pci-connect\.squareup\.com|checkout\.shopify\.com|pay\.google\.com|paypalobjects\.com|recurly\.com|chargebee\.com|paddle\.com)$/i.test(locHost)
      || /(?:\/self-serve-checkout\/|\/payment-method|\/credit-card|\/card-fields|\/hosted-fields|\/checkout\/payment)/i.test(locPath);

    if ((isPaymentGatewayFrame || hasSiblingCardFields || /(?:payment|checkout|credit[-_ ]*card|billing[-_ ]*card)/i.test(formMetaText)) && !hasExplicitEmailContext) {
      return finish(true, "card_payment_context", "Input is inside a Credit/Debit card or payment checkout form/iframe", "card_payment_blocked");
    }

    // =========================================================================
    // PRIORITY GATE B: Authenticator App (TOTP) / Hardware Key / Passkey Gate
    // =========================================================================
    // B1. Explicit Authenticator App / Hardware Key / Recovery Code attributes on input/label
    if (/(?:authenticator[-_ ]*(?:app|code)?|google[-_ ]*authenticator|microsoft[-_ ]*authenticator|authy|1password|bitwarden|duo[-_ ]*mobile|passkey|webauthn|security[-_ ]*key|yubikey|hardware[-_ ]*(?:key|token)|recovery[-_ ]*code|backup[-_ ]*code|app[-_ ]*generated[-_ ]*code|two[-_ ]*factor[-_ ]*app|2fa[-_ ]*app|mfa[-_ ]*app|otp[-_ ]*app|app[-_ ]*otp|app[-_ ]*totp|身份验证器|验证器应用|谷歌验证器|动态口令卡|动态口令应用|恢复代码|备用安全码|認証システム|認証アプリ)/i.test(combined)) {
      return finish(true, "authenticator_app_field", "Authenticator app / TOTP / security key field or label detected", "authenticator_app_blocked");
    }

    // B2. TOTP attribute on input/label/form (except Cloudflare Access legacy #totp-form or explicit email prompt)
    if (/(?:^|[\W_]|(?<=[a-z])(?=[A-Z]))(?:totp|time[-_ ]*based[-_ ]*otp)(?:[\W_]|$|(?=[A-Z]))/i.test(combined) && !hasExplicitEmailContext) {
      return finish(true, "authenticator_totp_field", "TOTP (Time-based Authenticator App) input detected", "authenticator_app_blocked");
    }

    // B3. Enclosing modal/form primary instructions prompt for Authenticator App / TOTP / Hardware Key
    if (/(?:authenticator\s+app|authentication\s+app|two[-_ ]*factor\s+auth(?:entication)?\s+app|2fa\s+app|google\s+authenticator|microsoft\s+authenticator|open\s+your\s+authenticator|code\s+from\s+your\s+authenticator|generated\s+by\s+your\s+(?:authenticator|authentication|2fa|security)\s+app|enter\s+the\s+(?:\d+[- ]*digit\s+)?code\s+from\s+your\s+(?:app|authenticator)|use\s+your\s+authenticator\s+app\s+to\s+generate|hardware\s+security\s+key|insert\s+your\s+security\s+key|enter\s+a\s+(?:recovery|backup)\s+code|身份验证器|请打开.*?验证器|输入验证器中的|谷歌身份验证器|認証アプリ)/i.test(containerPrimaryText) && !hasExplicitEmailContext) {
      return finish(true, "authenticator_app_context", "Modal or form prompts for an Authenticator App / TOTP code", "authenticator_app_blocked");
    }

    // =========================================================================
    // PRIORITY GATE C: Unconditional Phone / SMS / Voice OTP Disqualification
    // (Spark Mail & Apple Mail are email clients with zero phone SMS capability)
    // =========================================================================
    // C1. Explicit SMS / Phone / Mobile / Voice / WhatsApp OTP attributes on input or label
    if (/(?:(?:^|[\W_])sms(?:[-_ ]*(?:verification[-_ ]*|verify[-_ ]*|auth(?:entication)?[-_ ]*|login[-_ ]*|security[-_ ]*)?(?:code|otp|pin|token|passcode|input|field|num(?:ber)?))?(?:[\W_]|$)|(?:phone|mobile|tel|cellphone|whatsapp|voice)[-_ ]*(?:verification[-_ ]*|verify[-_ ]*|auth(?:entication)?[-_ ]*|login[-_ ]*|security[-_ ]*)?(?:code|otp|pin|token|passcode)|(?:smscode|smsotp|phonecode|phoneotp|mobilecode|mobileotp|telcode|verify_sms|sms_verify|phone_verify)|text[-_ ]*message[-_ ]*(?:verification[-_ ]*)?(?:code|otp|pin)|短信验证码|手机验证码|短信校验码|手机校验码|短信动态码|手机动态码|语音验证码|短信码|手机码|手机号验证码|手机短信验证码|SMS認証|SMS確認コード|SMSコード|電話番号認証|문자\s*인증|휴대폰\s*인증|mã\s*(?:xác\s*thực\s*|xác\s*minh\s*|otp\s*)?sms|รหัส\s*(?:ยืนยัน\s*|otp\s*)?sms)/i.test(combined)
        && !/(?:email|e-mail|邮箱|邮件|メール)/i.test(combined)) {
      return finish(true, "sms_only_field", "SMS/Phone verification field blocked (Spark Mail has no phone SMS capability)", "sms_only_blocked");
    }

    // C2. Companion Phone / Mobile Number input in the same login/verification form or modal (e.g. Xiaohongshu "+86 输入手机号" + "输入验证码")
    if (hasSiblingPhoneFields && !hasExplicitEmailContext) {
      return finish(true, "sms_only_companion_field", "Phone/SMS login or verification form detected (sibling phone number input present; Spark Mail has no phone SMS capability)", "sms_only_blocked");
    }

    // C3. Enclosing modal/form/container prompts for Phone login or SMS verification
    if ((/(?:(?:an?\s+)?(?:sms|text\s+message)\s+with\s+(?:a|the)\s+(?:verification\s+|authentication\s+|security\s+|login\s+|one[-_ ]*time\s+)?(?:code|passcode|pin|otp)|(?:sms|text\s+message)\s+(?:with\s+[^\n.]{0,40}\s+)?(?:was|has\s+been)\s+sent\s+to|sent\s+(?:a\s+)?(?:\d+[- ]*(?:digit|char)\s+)?(?:verification\s+|security\s+|login\s+|one[-_ ]*time\s+)?(?:code|otp|pin|passcode)\s+(?:via\s+sms|by\s+sms|via\s+text|by\s+text|to\s+your\s+(?:phone|mobile|cell)|via\s+whatsapp)|(?:verification|security|login|confirmation)\s+code\s+sent\s+(?:via\s+sms|by\s+sms|to\s+your\s+(?:phone|mobile))|we\s+(?:just\s+)?texted\s+(?:a\s+code|you)|we\s+sent\s+(?:an\s+sms|a\s+text\s+message)|text\s+message\s+sent\s+to|sms\s+sent\s+to|enter\s+the\s+(?:\d+[- ]*digit\s+)?code\s+sent\s+to\s+your\s+(?:phone|mobile|number)|check\s+your\s+(?:phone|mobile|text\s+messages|sms)\s+for\s+(?:a\s+|the\s+)?(?:verification\s+|security\s+|login\s+)?code|(?:phone|mobile|sms)\s+(?:number\s+)?(?:login|sign\s*in|verification|verify)|(?:log\s*in|sign\s*in|continue)\s+with\s+(?:your\s+)?(?:phone|mobile|sms)|verify\s+your\s+(?:phone|mobile)(?:\s+number)?|enter\s+your\s+(?:phone|mobile)\s+number|send\s+(?:code\s+via\s+|via\s+)?sms|get\s+sms\s+code|whatsapp\s+(?:verification|code|otp)|手机号登录|手机登录|手机号码登录|手机快捷登录|手机号快捷登录|短信登录|短信验证码登录|手机验证码登录|手机号一键登录|手机号注册|手机注册|手机安全验证|手机验证|短信验证|验证手机号|验证手机号码|绑定手机|绑定手机号|更换手机|更换手机号|修改手机号|输入手机号|请输入手机号|请填写手机号|请输入手机号码|输入手机号码|获取短信验证码|发送短信验证码|重新获取短信|短信验证码|手机验证码|短信校验码|手机校验码|语音验证码|已将(?:短信)?验证码发送至|短信验证码已发送|验证码已发送至手机|已发送(?:短信)?至\s*(?:\+\d|\d{3})|已向(?:您的)?手机|发送(?:至|到)(?:您的)?手机|手机收到的验证码|查收短信|短信中的验证码|電話番号でログイン|電話番号認証|携帯電話番号を入力|SMSで(?:認証|送信)|ショートメッセージ|전화번호\s*로그인|휴대폰\s*(?:번호\s*)?(?:로그인|인증)|문자\s*인증|휴대폰\s*번호를\s*입력|đăng\s*nhập\s*bằng\s*số\s*điện\s*thoại|xác\s*thực\s*số\s*điện\s*thoại|nhập\s*số\s*điện\s*thoại|gửi\s*mã\s*qua\s*sms|เข้าสู่ระบบด้วยเบอร์โทรศัพท์|ยืนยันเบอร์โทรศัพท์|กรอกเบอร์โทรศัพท์)/i.test(`${containerPrimaryText} ${formMetaText}`)
        || /(?:sent\s+(?:a\s+)?(?:[\w-]+\s+){0,4}(?:code|otp|pin|passcode)\s+to|code\s+sent\s+to|发送(?:至|到)|已发送(?:至|到)?|已向)\s*:?\s*(?:\+\d{1,4}[\s-]*)?(?:\d{2,4}[\s-]*\*{3,}[\s-]*\d{2,4}|\*{3,}[\s-]*\*{3,}[\s-]*\d{3,4}|1[3-9]\d\*{4}\d{4})/i.test(containerPrimaryText)
        || /(?:^|[\s(])(?:\+86|\+852|\+853|\+886)(?:[\s)]|$)[\s\S]{0,120}(?:验证码|获取验证码)/i.test(containerPrimaryText))
        && !hasExplicitEmailContext) {
      return finish(true, "sms_only_context", "SMS/Phone verification prompt blocked (Spark Mail has no phone SMS capability)", "sms_only_blocked");
    }

    // =========================================================================
    // PRIORITY GATE D: Negative Semantic Patterns (Promo, Search, Zip, URLs)
    // =========================================================================
    // 1. Promo, coupon, discounts, search, captcha, referral, invitation, affiliate, voucher, rewards, redemption
    const promoAndSearch = /(?:promo|coupon|discount|voucher|referral|affiliate|invite|invitation|gift[-_ ]*(?:card|code|cert)|reward[-_ ]*code|bonus[-_ ]*code|redeem|redemption|claim[-_ ]*code|search|captcha|turnstile|recaptcha|hcaptcha|query|keyword|图形验证码|图片验证码|字符验证码|算术验证码|计算结果)/i;
    if (promoAndSearch.test(combined)) {
      return finish(true, "promo_or_search_field", "Promo, coupon, captcha, or search input", "none");
    }

    // 2. Non-auth codes: country code, area code, postal/zip code, currency, tax, tracking, source, order, booking, tickets, etc.
    const nonAuthCodes = /(?:postal|zip[-_ ]*code|country[-_ ]*code|area[-_ ]*code|currency[-_ ]*code|tax[-_ ]*code|sort[-_ ]*code|bank[-_ ]*code|branch[-_ ]*code|tracking[-_ ]*(?:code|num(?:ber)?)|source[-_ ]*code|product[-_ ]*code|item[-_ ]*code|sku|barcode|qr[-_ ]*code|reference[-_ ]*code|airport[-_ ]*code|language[-_ ]*code|swift[-_ ]*code|bic[-_ ]*code|billing[-_ ]*code|order[-_ ]*(?:code|num(?:ber)?|id)|shipment[-_ ]*(?:code|id)|booking[-_ ]*code|ticket[-_ ]*(?:code|num(?:ber)?|id)|pnr)/i;
    if (nonAuthCodes.test(combined)) {
      return finish(true, "non_auth_code_field", "Non-authentication code (postal, zip, country, tracking, SKU, or order code)", "none");
    }

    // 3. Web, URLs, links, handoff, persona links, copy links
    const webUrls = /(?:website|web[-_ ]*url|domain|homepage|site[-_ ]*url|company[-_ ]*url|company[-_ ]*website|\burl\b|repo|github|handoff|persona|switch[-_ ]*device|continue[-_ ]*on|send[-_ ]*email|\blink\b|copy[-_ ]*link|share[-_ ]*link)/i;
    if (webUrls.test(combined) || /^https?:\/\/|^www\./i.test(placeholder) || (el.value && (/^https?:\/\/|^www\./i.test(el.value.trim()) || webUrls.test(el.value)))) {
      return finish(true, "web_url_or_handoff", "Website, URL, or device handoff link input", "none");
    }

    // Email address or username input fields (HTML5 type="email" or autocomplete="email"/"username") are never OTP code inputs
    if (type === "email" || auto === "email" || auto === "username") {
      return finish(true, "email_address_field", "Email address or username input field", "none");
    }

    // Segmented 1-char input (already passed Card, Authenticator App, SMS, and Promo/Zip gates above)
    if (String(maxLenVal) === "1" || String(sizeVal) === "1") {
      return finish(false, "segmented_single_char_box", "Segmented 1-character verification code box in valid email/auth context", "email_otp");
    }

    // Standard one-time-code / data-input-otp (already passed Card, Authenticator App, and SMS gates above)
    if (auto === "one-time-code" || (typeof el.getAttribute === "function" && el.getAttribute("data-input-otp") === "true")) {
      return finish(false, "standard_one_time_code_attr", "Standard autocomplete=one-time-code or data-input-otp in valid email/auth context", "email_otp");
    }

    // Check for unambiguous short-code input in verification/auth context
    const isUnambig = (typeof isUnambiguousVerificationInput === "function") ? isUnambiguousVerificationInput(el) : false;

    // Explicit Positive OTP markers that override ambiguous keywords (must be specific code/passcode/pin/token)
    const isExplicitOtpMarker = /(?:two[-_ ]*factor|twofa|second[-_ ]*factor|one[-_ ]*time|mfa)[-_ ]*(?:code|passcode|pin\b|token)/i.test(combined)
      || /(?:verification|verify|auth(?:entication)?|login|device|email|confirm(?:ation)?)[-_ ]*(?:verification[-_ ]*|authentication[-_ ]*)?(?:code|passcode|pin\b|token)/i.test(combined)
      || /(?:devicecode|device_code|twofactorauthcode|twofactorcode|twofacode|otpcode|email_code|authenticationcode|authentication_code|confirmationcode|confirmation_code)/i.test(combined)
      || /(?:^|[\W_])(?:otp|passcode|vcode)(?:[\W_]|$)/i.test(name)
      || /(?:^|[\W_])(?:otp|passcode|vcode)(?:[\W_]|$)/i.test(id)
      || /(?:验证码|校验码|动态码|授权码|認証コード|確認コード|ワンタイム|mã\s*xác\s*thực|mã\s*xác\s*minh|mã\s*otp|รหัส\s*otp|รหัสยืนยัน)/i.test(combined)
      || isUnambig;

    // 4. Software license & developer tokens/keys
    const licenseAndTokens = /(?:license[-_ ]*(?:key|code)|product[-_ ]*key|serial[-_ ]*(?:num(?:ber)?|key|code)|api[-_ ]*(?:token|key|secret)|secret[-_ ]*key|access[-_ ]*token|bearer[-_ ]*token|private[-_ ]*key|public[-_ ]*key)/i;
    if (licenseAndTokens.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "license_or_api_token", "Software license or API key/token input", "none");
    }

    // 4b. QR codes, cameras, photo uploads, document scanning (KYC handoff)
    const mediaAndHandoff = /(?:camera|webcam|photo|selfie|qr[-_ ]*(?:code)?|scan|barcode|upload|document|id[-_ ]*doc|passport[-_ ]*photo|driver[-_ ]*license[-_ ]*photo|identity[-_ ]*check)/i;
    if (mediaAndHandoff.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "media_or_kyc_handoff", "QR scan, camera, or document upload field", "none");
    }

    // 5. Business, company, occupation, organization info
    const businessPatterns = /(?:company[-_ ]*name|business[-_ ]*name|business[-_ ]*activity|company[-_ ]*description|organization|organisation|industry|occupation|job[-_ ]*title|employer|department|workspace|team[-_ ]*name|legal[-_ ]*name|trading[-_ ]*name|brand[-_ ]*name|incorporation|beneficial[-_ ]*owner|shareholder|director|revenue|turnover|source[-_ ]*of[-_ ]*(?:funds|wealth))/i;
    if (businessPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "business_profile_field", "Business or organization profile field", "none");
    }

    // 6. Personal names & user identities
    const namePatterns = /(?:first[-_ ]*name|last[-_ ]*name|full[-_ ]*name|surname|family[-_ ]*name|given[-_ ]*name|middle[-_ ]*name|username|user[-_ ]*id|login[-_ ]*id|user[-_ ]*login|user[-_ ]*name|nickname|display[-_ ]*name|profile[-_ ]*name|handle|screen[-_ ]*name|real[-_ ]*name)/i;
    if (namePatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "personal_name_or_username", "Personal name or username field", "none");
    }

    // 7. Address & geography
    const addressPatterns = /(?:street|address|city|state|province|region|apt|apartment|suite|building|floor|zip\b|postal\b)/i;
    if (addressPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "address_or_geography", "Street address, city, or postal field", "none");
    }

    // 8. KYC & Identity documents
    const kycPatterns = /(?:tax[-_ ]*id|\bein\b|\bssn\b|social[-_ ]*security|vat[-_ ]*num|vat[-_ ]*id|passport|national[-_ ]*id|id[-_ ]*num|identity[-_ ]*card|driver[-_ ]*licen[sc]e|doc[-_ ]*num|company[-_ ]*reg(?:istration)?|business[-_ ]*reg(?:istration)?|registration[-_ ]*num(?:ber)?|reg[-_ ]*num(?:ber)?|\bcrn\b|company[-_ ]*id|business[-_ ]*id|\btin\b|tax[-_ ]*identification)/i;
    if (kycPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "kyc_identity_document", "KYC, tax ID, SSN, EIN, or identity document field", "none");
    }

    // 9. Crypto wallet & blockchain addresses
    const cryptoPatterns = /(?:wallet[-_ ]*address|deposit[-_ ]*address|withdraw(?:al)?[-_ ]*address|crypto[-_ ]*address|destination[-_ ]*address|txid|tx[-_ ]*hash)/i;
    if (cryptoPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "crypto_wallet_address", "Crypto wallet or transaction hash field", "none");
    }

    // 10. Payment & financial amounts/accounts
    const paymentPatterns = /(?:credit[-_ ]*card|card[-_ ]*num|debit[-_ ]*card|expir(?:y|ation)|routing[-_ ]*num|iban|account[-_ ]*num|bank[-_ ]*name|bank[-_ ]*account|amount|price|balance)/i;
    if (paymentPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "payment_or_financial_field", "Financial account, balance, or payment field", "card_payment_blocked");
    }

    // 11. Long descriptions, notes, comments, channels
    const descriptionPatterns = /(?:description|details|summary|bio|about|notes?|comments?|messages?|feedback|review|reason|inquiry|channel)/i;
    if (descriptionPatterns.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "free_text_description", "Description, comment, or notes field", "none");
    }

    // 12. Device non-code attributes (e.g. device_name, device_id, device_model)
    const deviceNonCode = /(?:device[-_ ]*name|device[-_ ]*alias|device[-_ ]*id|device[-_ ]*model|device[-_ ]*type)/i;
    if (deviceNonCode.test(combined) && !isExplicitOtpMarker) {
      return finish(true, "device_metadata_field", "Device name or metadata field", "none");
    }

    // 13. Telecom / phone numbers (e.g. phone_number, mobile) unless it is phone_code / sms_code
    if (/(?:phone[-_ ]*num(?:ber)?|mobile[-_ ]*num(?:ber)?|telephone|fax)/i.test(combined)) {
      return finish(true, "phone_number_field", "Telephone or mobile number field", "none");
    }
    if ((/(?:^|[\W_])(?:phone|mobile)(?:[\W_]|$)/i.test(name) || /(?:^|[\W_])(?:phone|mobile)(?:[\W_]|$)/i.test(id)) && !isExplicitOtpMarker) {
      return finish(true, "phone_attribute_field", "Phone or mobile attribute field", "none");
    }

    // If it matched an explicit OTP marker, it qualifies!
    if (isExplicitOtpMarker) {
      return finish(false, "explicit_email_otp_marker", "Matched explicit Email/Login OTP verification code marker", "email_otp");
    }

    // Length sanity: typical OTP codes are 4-10 characters. Inputs with maxlength > 20 are general text
    if (!isNaN(maxLenAttr) && maxLenAttr > 20) {
      return finish(true, "maxlength_exceeds_otp_limit", `maxlength=${maxLenAttr} exceeds OTP limit (20)`, "none");
    }

    // Plain passwords and emails (not matching isExplicitOtpMarker above) are disqualified
    if (type === "password" || type === "email") {
      return finish(true, "plain_password_or_email_type", `Input type='${type}' without OTP marker`, "none");
    }

    if (/(?:^|[\W_])(?:email)(?:[\W_]|$)/i.test(name) || /(?:^|[\W_])(?:email)(?:[\W_]|$)/i.test(id)) {
      return finish(true, "email_address_field", "Email address input field", "none");
    }

    // Generic code or pin attribute matching: only qualify if not disqualified above AND maxlength reasonable
    if (/(?:^|[\W_])(?:code|pin)(?:[\W_]|$)/i.test(name) || /(?:^|[\W_])(?:code|pin)(?:[\W_]|$)/i.test(id) || id === "code") {
      if (!isNaN(maxLenAttr) && maxLenAttr > 12) {
        return finish(true, "generic_code_maxlength_too_long", `Generic code field maxlength=${maxLenAttr} > 12`, "none");
      }
      return finish(false, "generic_code_or_pin_field", "Generic code/pin input in valid non-payment, non-authenticator context", "email_otp");
    }

    return finish(false, "candidate_passed_disqualification", "Passed negative disqualification gates", "email_otp");
  }

  function diagnoseDomInput(el, options = {}) {
    return isDisqualifiedInput(el, Object.assign({}, options, { returnDiagnostic: true }));
  }

  function isDisqualified(el) {
    return isDisqualifiedInput(el);
  }

  function sortInputsByVisualOrder(inputs) {
    return inputs.slice().sort((a, b) => {
      const idxA = typeof a.getAttribute === "function" ? (a.getAttribute("data-index") || a.getAttribute("tabindex")) : null;
      const idxB = typeof b.getAttribute === "function" ? (b.getAttribute("data-index") || b.getAttribute("tabindex")) : null;
      if (idxA !== null && idxB !== null && !isNaN(idxA) && !isNaN(idxB)) {
        return parseInt(idxA, 10) - parseInt(idxB, 10);
      }
      if (typeof a.getBoundingClientRect === "function" && typeof b.getBoundingClientRect === "function") {
        const rectA = a.getBoundingClientRect();
        const rectB = b.getBoundingClientRect();
        if (rectA && rectB) {
          if (Math.abs(rectA.top - rectB.top) > 15) {
            return rectA.top - rectB.top;
          }
          return rectA.left - rectB.left;
        }
      }
      return 0;
    });
  }

  function sortInputs(inputs) {
    return sortInputsByVisualOrder(inputs);
  }

  // Universal OTP input finder
  function findOtpInputs() {
    if (!document.body) return [];

    function hasVerificationAffinity(el) {
      if (!el) return false;
      if (el.closest && el.closest('nav, aside, header, footer, [role="navigation"], [role="tablist"], [aria-hidden="true"], [id*="cookie" i], [class*="cookie" i], [id*="consent" i], [class*="consent" i]')) {
        return false;
      }
      if (typeof isUnambiguousVerificationInput === "function" && isUnambiguousVerificationInput(el)) {
        return true;
      }
      const auto = (typeof el.getAttribute === "function" ? el.getAttribute("autocomplete") : el.autocomplete) || "";
      if (auto.toLowerCase() === "one-time-code" || (typeof el.getAttribute === "function" && el.getAttribute("data-input-otp") === "true")) return true;
      const maxLen = typeof el.getAttribute === "function" ? el.getAttribute("maxlength") : el.maxLength;
      const size = typeof el.getAttribute === "function" ? el.getAttribute("size") : el.size;
      if (String(maxLen) === "1" || String(size) === "1") return true;

      const name = (el.name || "").toLowerCase();
      const id = (el.id || "").toLowerCase();
      const placeholder = (el.placeholder || "").toLowerCase();
      const aria = (typeof el.getAttribute === "function" ? (el.getAttribute("aria-label") || "") : "").toLowerCase();
      const title = (typeof el.getAttribute === "function" ? (el.getAttribute("title") || "") : "").toLowerCase();
      const className = typeof el.className === "string" ? el.className.toLowerCase() : (typeof el.getAttribute === "function" ? (el.getAttribute("class") || "") : "").toLowerCase();

      let labelText = "";
      try {
        if (typeof document !== "undefined") {
          if (el.id) {
            const lbl = document.querySelector(`label[for="${el.id}"]`);
            if (lbl) labelText = (lbl.textContent || "").toLowerCase().trim();
          }
          if (!labelText && el.closest) {
            const parentLabel = el.closest("label");
            if (parentLabel) labelText = (parentLabel.textContent || "").toLowerCase().trim();
          }
          if (!labelText && typeof el.getAttribute === "function") {
            const ariaId = el.getAttribute("aria-labelledby");
            if (ariaId) {
              const al = document.getElementById(ariaId);
              if (al) labelText = (al.textContent || "").toLowerCase().trim();
            }
          }
          if (!labelText && el.parentElement) {
            const wrapper = el.closest ? el.closest(".form-group, .field, .form-item, .form-row, .control-group, .input-group, [class*='form-group' i], [class*='form-item' i], [class*='form-field' i], [class*='field' i], [class*='control' i], fieldset, tr") : null;
            const container = wrapper || el.parentElement;
            const groupLabel = container ? container.querySelector("label, [role='label'], .control-label, .form-label, .field-label, [class*='label' i]") : null;
            if (groupLabel && groupLabel !== el) {
              labelText = (groupLabel.textContent || "").toLowerCase().trim();
            }
          }
          if (!labelText && el.previousElementSibling) {
            const prev = el.previousElementSibling;
            if (prev.tagName === "LABEL" || (prev.className && typeof prev.className === "string" && /label|title/i.test(prev.className))) {
              labelText = (prev.textContent || "").toLowerCase().trim();
            }
          }
        }
      } catch (e) {}

      const textSample = `${name} ${id} ${placeholder} ${aria} ${title} ${className} ${labelText}`;
      if (/(?:verification|verify|two[-_ ]*factor|twofa|2fa|\bmfa\b|totp|otp|\bvcode\b|passcode|one[-_ ]*time|6-digit|4-digit|8-digit|6-char(?:acter)?|6-letter|4-char(?:acter)?|8-char(?:acter)?|alphanumeric[-_ ]*code|email[-_ ]*code|security[-_ ]*code|auth(?:entication)?[-_ ]*code|confirm(?:ation)?[-_ ]*code|login[-_ ]*code|device[-_ ]*code|your\s+code|auth0[-_ ]*lock[-_ ]*input[-_ ]*code|input[-_ ]*code|code[-_ ]*input|pin[-_ ]*input|otp[-_ ]*input|codeinput|验证码|校验码|动态码|安全码|驗證碼|校驗碼|動態碼|安全碼|ワンタイム|認証コード|確認コード|セキュリティコード|인증번호|인증코드|확인코드|보안코드|código|codigo|verificación|verificacion|seguridad|confirmación|vérification|sécurité|verifizierung|bestätigung|sicherheit|einmalpasswort|подтверждения|верификации|безопасности|mã\s*xác\s*thực|mã\s*otp|รหัส\s*otp|รหัสยืนยัน|kode\s*verifikasi|رمز\s*التحقق|सत्यापन)/i.test(textSample) || /(?:(?:sent|emailed)\s+(?:the\s+|a\s+)?(?:code\s+)?to\s*(?:your\s*)?(?:email|device)|check\s*your\s*(?:email|inbox)|enter\s*the\s*(?:authentication|verification|security|login)\s*code\s*you\s*have\s*received|보낸|전송|enviado|envoyé|gesendet|отправлен)/i.test(textSample)) {
        return true;
      }

      // Check form context
      try {
        const form = el.form || (el.closest ? el.closest("form") : null);
        if (form) {
          const action = (typeof form.getAttribute === "function" ? form.getAttribute("action") : form.action) || "";
          const fId = form.id || "";
          const fCls = typeof form.className === "string" ? form.className : (typeof form.getAttribute === "function" ? form.getAttribute("class") : "") || "";
          if (/(?:^|[\W_])(?:browser_auth|two[-_ ]*factor[-_ ]*code|totp[-_ ]*code|verify[-_ ]*code|verification[-_ ]*code|code[-_ ]*auth(?:entication)?|auth(?:entication)?[-_ ]*code|enter[-_ ]*otp|mfa|2fa|cloudflare|access|login|signin)(?:[\W_]|$)/i.test(`${action} ${fId} ${fCls}`)) {
            return true;
          }
          const formText = (form.textContent || "").slice(0, 1200);
          if (/(?:auth0[-_ ]*lock)/i.test(fCls) && /(?:an?\s+)?email\s+with\s+(?:a|the)\s+(?:[\w-]+\s+){0,2}code\s+(?:was|has\s+been)\s+sent/i.test(formText)) {
            return true;
          }
        }
        const widget = el.closest ? el.closest(".auth0-lock-widget") : null;
        if (widget && /(?:an?\s+)?email\s+with\s+(?:a|the)\s+(?:[\w-]+\s+){0,2}code\s+(?:was|has\s+been)\s+sent/i.test((widget.textContent || "").slice(0, 1200))) {
          return true;
        }
      } catch (e) {}

      // Check page URL / title auth context (must specifically target OTP/2FA/MFA code, never generic onboarding /verify/flow)
      try {
        if (typeof window !== "undefined" && window.location) {
          const path = (window.location.pathname || "").toLowerCase();
          const search = (window.location.search || "").toLowerCase();
          const host = (window.location.hostname || "").toLowerCase();
          const docTitle = (typeof document !== "undefined" && document.title ? document.title : "").toLowerCase();
          if (/(?:browser_auth|two[-_ ]*factor[-_ ]*code|second[-_ ]?factor|totp[-_ ]*code|verify[-_ ]*code|verification[-_ ]*code|code[-_ ]*auth(?:entication)?|auth(?:entication)?[-_ ]*code|cdn-cgi\/access|(?:^|[\/?&_-])(?:mfa|2fa)(?:$|[\/?&_-]))/i.test(path + " " + search) || /(?:cloudflareaccess\.com)/i.test(host) || /(?:two[-_ ]*factor|2fa|mfa|totp|authentication|verification)\s*(?:code|passcode|verification)/i.test(docTitle)) {
            return true;
          }
        }
      } catch (e) {}

      return false;
    }

    // Union evidence by element identity. Selector order must not break ties.
    const targets = new Set();
    const collect = nodes => nodes.forEach(node => {
      if (!node.tagName || node.tagName === "INPUT" || node.isContentEditable) targets.add(node);
    });
    const segments = [];
    // 1. Standard autocomplete="one-time-code"
    const standard = Array.from(document.querySelectorAll('input[autocomplete="one-time-code"]'))
      .filter(isInteractiveElement)
      .filter(el => !isDisqualifiedInput(el));
    collect(standard);
    collect(Array.from(document.querySelectorAll('input[data-input-otp="true"]'))
      .filter(isInteractiveElement).filter(el => !isDisqualifiedInput(el)));

    // 3. Multi-box segmented inputs (4, 6, 8 inputs with maxlength="1")
    const singleChar = Array.from(document.querySelectorAll(
      'input[maxlength="1"]:not([type="hidden"])'
    )).filter(isInteractiveElement).filter(el => !isDisqualifiedInput(el));

    if (singleChar.length >= 4 && singleChar.length <= 8) {
      collect(singleChar);
      if (singleChar.every(el => el.parentElement === singleChar[0].parentElement)) {
        segments.push(singleChar);
      }
    }

    // 4. Targeted OTP Attribute / Name / ID / Placeholder matching
    const targetedSelectors = [
      'input[name*="twofactor" i]',
      'input[name*="two-factor" i]',
      'input[name*="two_factor" i]',
      'input[name*="twofacode" i]',
      'input[name*="twofa_code" i]',
      'input[name*="2fa_code" i]',
      'input[name*="2fa-code" i]',
      'input[name*="2facode" i]',
      'input[name*="mfa" i]',
      'input[name*="devicecode" i]',
      'input[name*="device-code" i]',
      'input[name*="device_code" i]',
      'input[name*="otp" i]',
      'input[name="vcode" i]',
      'input[name*="vcode" i]',
      'input[name*="passcode" i]',
      'input[name*="verification_code" i]',
      'input[name*="verification-code" i]',
      'input[name*="verificationcode" i]',
      'input[name*="verification_token" i]',
      'input[name*="verification_pin" i]',
      'input[name*="verify_code" i]',
      'input[name*="verify-code" i]',
      'input[name*="verifycode" i]',
      'input[name*="auth_code" i]',
      'input[name*="auth-code" i]',
      'input[name*="authcode" i]',
      'input[name*="authentication_code" i]',
      'input[name*="authentication-code" i]',
      'input[name*="authenticationcode" i]',
      'input[name*="confirmation_code" i]',
      'input[name*="confirmation-code" i]',
      'input[name*="confirmationcode" i]',
      'input[name*="security_code" i]',
      'input[name*="security-code" i]',
      'input[name*="login_code" i]',
      'input[name*="login-code" i]',
      'input[name*="email_code" i]',
      'input[name*="email-code" i]',
      'input[id*="twofactor" i]',
      'input[id*="two-factor" i]',
      'input[id*="two_factor" i]',
      'input[id*="twofacode" i]',
      'input[id*="twofa_code" i]',
      'input[id*="2fa_code" i]',
      'input[id*="2fa-code" i]',
      'input[id*="2facode" i]',
      'input[id*="mfa" i]',
      'input[id*="devicecode" i]',
      'input[id*="device-code" i]',
      'input[id*="device_code" i]',
      'input[id*="otp" i]',
      'input[id*="vcode" i]',
      'input[id*="passcode" i]',
      'input[id*="verification_code" i]',
      'input[id*="verification-code" i]',
      'input[id*="verificationcode" i]',
      'input[id*="verificationCode" i]',
      'input[id="inputVerificationCode"]',
      'input[id*="verify-code" i]',
      'input[id*="verify_code" i]',
      'input[id*="auth-code" i]',
      'input[id*="auth_code" i]',
      'input[id*="authcode" i]',
      'input[id*="authentication-code" i]',
      'input[id*="authentication_code" i]',
      'input[id*="authenticationcode" i]',
      'input[id*="confirmation-code" i]',
      'input[id*="confirmation_code" i]',
      'input[id*="confirmationcode" i]',
      'input[id*="security-code" i]',
      'input[id*="security_code" i]',
      'input[placeholder*="verification code" i]',
      'input[placeholder*="verification-code" i]',
      'input[placeholder*="verify code" i]',
      'input[placeholder*="authentication code" i]',
      'input[placeholder*="authentication-code" i]',
      'input[placeholder*="confirmation code" i]',
      'input[placeholder*="device code" i]',
      'input[placeholder*="device verification code" i]',
      'input[placeholder*="two-factor code" i]',
      'input[placeholder*="two-factor passcode" i]',
      'input[placeholder*="two factor code" i]',
      'input[placeholder*="2fa code" i]',
      'input[placeholder*="security code" i]',
      'input[placeholder*="login code" i]',
      'input[placeholder*="6-digit" i]',
      'input[placeholder*="4-digit" i]',
      'input[placeholder*="8-digit" i]',
      'input[placeholder*="6-char" i]',
      'input[placeholder*="6-letter" i]',
      'input[placeholder*="one-time code" i]',
      'input[placeholder*="one-time password" i]',
      'input[placeholder*="one-time passcode" i]',
      'input[placeholder*="one-time pin" i]',
      'input[placeholder*="验证码" i]',
      'input[placeholder*="校验码" i]',
      'input[placeholder*="动态码" i]',
      'input[placeholder*="安全码" i]',
      'input[placeholder*="認証コード" i]',
      'input[placeholder*="確認コード" i]',
      'input[placeholder*="ワンタイム" i]',
      'input[placeholder*="mã xác thực" i]',
      'input[placeholder*="mã xác minh" i]',
      'input[placeholder*="mã otp" i]',
      'input[placeholder*="รหัส otp" i]',
      'input[placeholder*="รหัสยืนยัน" i]',
      'input[aria-label*="verification code" i]',
      'input[aria-label*="verify code" i]',
      'input[aria-label*="authentication code" i]',
      'input[aria-label*="confirmation code" i]',
      'input[aria-label*="device code" i]',
      'input[aria-label*="two-factor code" i]',
      'input[aria-label*="2fa code" i]',
      'input[aria-label*="one-time code" i]',
      'input[aria-label*="one-time password" i]',
      'input[aria-label*="security code" i]',
      'input[aria-label*="验证码" i]',
      'input[aria-label*="認証コード" i]',
      'input[aria-label*="ワンタイム" i]',
      'input[aria-label*="mã xác thực" i]',
      'input[aria-label*="รหัส otp" i]',
      'input[data-testid*="otp" i]',
      'input[data-testid*="mfa" i]',
      'input[data-testid*="verification-code" i]',
      'input[data-testid*="verification_code" i]',
      'input[data-testid*="verify-code" i]',
      'input[data-testid*="authentication-code" i]',
      'input[data-testid*="authentication_code" i]',
      'input[class*="CodeInput" i]',
      'input[class*="code-input" i]',
      'input[class*="code_input" i]',
      'input[class*="auth0-lock-input-code" i]',
      'input[class*="mfa-code" i]',
      'input[class*="mfa_code" i]'
    ];

    for (const sel of targetedSelectors) {
      const matches = Array.from(document.querySelectorAll(sel))
        .filter(isInteractiveElement)
        .filter(el => !isDisqualifiedInput(el))
        .filter(el => {
          let val = "";
          if (sel.includes('name*')) val = el.name || "";
          else if (sel.includes('data-testid*')) val = (typeof el.getAttribute === "function" ? el.getAttribute("data-testid") : "") || "";
          else if (sel.includes('id*')) val = el.id || "";
          else if (sel.includes('placeholder*')) val = el.placeholder || "";
          else if (sel.includes('aria-label*')) val = (typeof el.getAttribute === "function" ? el.getAttribute("aria-label") : "") || "";
          else if (sel.includes('class*')) val = typeof el.className === "string" ? el.className : ((typeof el.getAttribute === "function" ? el.getAttribute("class") : "") || "");
          else val = el.id || el.name || "";
          if (/(?:step|nav|tab|section|menu|wizard|sidebar|status|toggle|indicator|breadcrumb)/i.test(val)) return false;
          if (sel.includes('*="otp"') || sel.includes('*="2fa"') || sel.includes('*="mfa"') || sel.includes('*="twofactor"') || sel.includes('*="two-factor"')) {
            return /(?:^|[\W_]|(?<=[a-z])(?=[A-Z]))(?:otp|2fa|mfa|two[-_ ]*factor)(?:[\W_]|$|(?=[A-Z]))/i.test(val);
          }
          return true;
        });
      collect(matches);
    }

    // Context-sensitive generic selectors: only match if element has verification affinity
    const genericSelectors = [
      'input[name="code" i]',
      'input[name="pin" i]',
      'input#code',
      'input#pin',
      'input[placeholder="your code" i]',
      'input[class*="input-code" i]'
    ];
    for (const sel of genericSelectors) {
      const matches = Array.from(document.querySelectorAll(sel))
        .filter(isInteractiveElement)
        .filter(el => !isDisqualifiedInput(el))
        .filter(hasVerificationAffinity);
      collect(matches);
    }

    // 5. Label-based matching (handles WHMCS, SiteGround & custom forms where input has generic name/id but label has OTP text)
    const labelElements = Array.from(document.querySelectorAll("label, [role='label'], .control-label, .form-label, .field-label, [data-e2e*='label' i], [class*='label' i]"));
    for (const lbl of labelElements) {
      if (lbl.children && lbl.children.length > 4) continue;
      const labelText = (lbl.textContent || "").trim();
      if (labelText.length > 80) continue;
      if (/(?:security\s*notice|security\s*tips|will\s*send|will\s*be\s*sent|will\s*be\s*required|learn\s*more|terms|privacy|policy|guidelines?|faq)/i.test(labelText)) continue;
      if (/(?:verification|security|login|device|two[-_ ]*factor|auth(?:entication)?|confirm(?:ation)?|one[-_ ]*time|email)\s*(?:verification\s*|authentication\s*)?(?:code|passcode|pin|token)|验证码|校验码|动态码|ワンタイム|認証コード/i.test(labelText)) {
        // 5a. Explicit label[for="id"]
        const forId = (typeof lbl.getAttribute === "function" ? lbl.getAttribute("for") : lbl.htmlFor) || "";
        if (forId) {
          const targetInput = document.getElementById(forId);
          if (targetInput && isInteractiveElement(targetInput) && !isDisqualifiedInput(targetInput)) {
            targets.add(targetInput); continue;
          }
        }
        // 5b. Nested input inside label element
        const nested = lbl.querySelector && lbl.querySelector('input[type="text"], input[type="tel"], input[type="number"], input[type="password"], input:not([type])');
        if (nested && isInteractiveElement(nested) && !isDisqualifiedInput(nested)) {
          targets.add(nested); continue;
        }
        // 5c. Form-group / control-group / field-label wrapper (standard in WHMCS / SiteGround / Bootstrap / Tailwind)
        const container = lbl.closest ? lbl.closest('.control-group, .form-group, .field, .form-item, .form-row, .input-group, .sg-field-label, [data-e2e*="field-label" i], [class*="field-label" i], fieldset, tr') : null;
        if (container) {
          const inputSel = 'input[type="text"], input[type="tel"], input[type="number"], input[type="password"], input:not([type])';
          if (typeof container.querySelectorAll === "function") {
            const groupInputs = Array.from(container.querySelectorAll(inputSel))
              .filter(isInteractiveElement)
              .filter(el => !isDisqualifiedInput(el));
            if (groupInputs.length) {
              collect(groupInputs);
              continue;
            }
          }
          const groupInput = container.querySelector && container.querySelector(inputSel);
          if (groupInput && isInteractiveElement(groupInput) && !isDisqualifiedInput(groupInput)) {
            targets.add(groupInput); continue;
          }
        }
        // 5d. Immediate Sibling input (within 2 hops)
        let nextEl = lbl.nextElementSibling;
        let hops = 0;
        while (nextEl && hops < 2) {
          if (nextEl.tagName === "INPUT" && isInteractiveElement(nextEl) && !isDisqualifiedInput(nextEl)) {
            targets.add(nextEl); break;
          }
          const inputSel = 'input[type="text"], input[type="tel"], input[type="number"], input[type="password"], input:not([type])';
          if (typeof nextEl.querySelectorAll === "function") {
            const nextInputs = Array.from(nextEl.querySelectorAll(inputSel))
              .filter(isInteractiveElement)
              .filter(el => !isDisqualifiedInput(el));
            if (nextInputs.length) {
              collect(nextInputs);
              break;
            }
          }
          const nextInput = nextEl.querySelector && nextEl.querySelector(inputSel);
          if (nextInput && isInteractiveElement(nextInput) && !isDisqualifiedInput(nextInput)) {
            targets.add(nextInput); break;
          }
          nextEl = nextEl.nextElementSibling;
          hops++;
        }
      }
    }

    // 6. Dedicated 2FA / MFA / OTP Form Context (e.g. WHMCS browser_auth.php, SiteGround /code-authentication, Fiverr /mfa/generate)
    const allForms = Array.from(document.querySelectorAll("form"));
    const locPathAndSearch = (typeof window !== "undefined" && window.location)
      ? `${window.location.pathname || ""} ${window.location.search || ""}`
      : "";
    const authFormContextRegex = /(?:^|[\W_])(?:browser_auth|two[-_ ]*factor[-_ ]*code|second[-_ ]?factor|verify[-_ ]*code|verification[-_ ]*code|code[-_ ]*auth(?:entication)?|auth(?:entication)?[-_ ]*code|enter[-_ ]*otp|mfa|2fa)(?:[\W_]|$)/i;
    const verificationContainerHeadingRegex = /(?:enter\s+(?:your\s+|the\s+)?(?:\d+[- ]*(?:digit|char(?:acter)?|letter)\s+)?(?:verification|security|login|authentication|confirmation|one[-_ ]*time|email|mfa|2fa|two[-_ ]*factor)\s*(?:code|passcode|pin|otp)|verification\s+code|authentication\s+code|confirmation\s+code|security\s+code|one[-_ ]*time\s+(?:code|passcode|password)|we\s+(?:just\s+|have\s+)?(?:emailed|sent)\s+(?:the\s+|a\s+|your\s+)?(?:\d+[- ]*(?:digit|char(?:acter)?|letter)\s+)?(?:verification\s+|security\s+|login\s+)?(?:code|passcode|pin|otp)\s+to|(?:an?\s+)?email\s+with\s+(?:the|a)\s+(?:verification\s+|security\s+|login\s+|authentication\s+)?(?:code|passcode|pin|otp)\s+(?:was|has\s+been)\s+sent|check\s+your\s+(?:email|inbox)|(?:did\s+not|didn['’]?t)\s+(?:get|receive)\s+(?:a\s+|the\s+)?code|输入.*?(?:验证码|校验码|动态码)|邮箱验证码|認証コード|ワンタイム|인증번호|인증코드|mã\s*xác\s*(?:thực|minh)|รหัสยืนยัน)/i;
    const isSearchOrChromeForm = (form) => {
      if (!form) return true;
      if (form.closest && form.closest("header, nav, footer, aside, [role='navigation'], [role='search']")) return true;
      const meta = `${(typeof form.getAttribute === "function" ? form.getAttribute("action") : form.action) || ""} ${form.id || ""} ${typeof form.className === "string" ? form.className : ""}`.toLowerCase();
      if (/(?:^|[\W_])search(?:[\W_]|$)/i.test(meta)) return true;
      if (form.querySelector && form.querySelector('input[type="search"]')) return true;
      return false;
    };
    const nonSearchForms = allForms.filter(f => !isSearchOrChromeForm(f));
    const dedicatedAuthForms = nonSearchForms.filter(form => {
      const action = (typeof form.getAttribute === "function" ? form.getAttribute("action") : form.action) || "";
      const id = form.id || "";
      const cls = typeof form.className === "string" ? form.className : (typeof form.getAttribute === "function" ? form.getAttribute("class") : "") || "";
      const formText = (form.textContent || "").slice(0, 1200);
      const useLoc = nonSearchForms.length === 1 || verificationContainerHeadingRegex.test(formText);
      return authFormContextRegex.test(`${action} ${id} ${cls} ${useLoc ? locPathAndSearch : ""}`)
        || verificationContainerHeadingRegex.test(formText);
    });
    for (const form of dedicatedAuthForms) {
      const inputs = Array.from(form.querySelectorAll('input[type="text"], input[type="tel"], input[type="number"], input[type="password"], input:not([type])'))
        .filter(isInteractiveElement)
        .filter(el => !isDisqualifiedInput(el));
      if (inputs.length === 1) {
        const inp = inputs[0];
        const maxLen = parseInt(typeof inp.getAttribute === "function" ? inp.getAttribute("maxlength") : inp.maxLength, 10);
        if ((hasVerificationAffinity(inp) || maxLen === 4 || maxLen === 6 || maxLen === 8) && (isNaN(maxLen) || maxLen <= 12)) {
          targets.add(inp);
        }
      }
      if (inputs.length >= 4 && inputs.length <= 8) collect(inputs);
    }

    // 6b. Guarded Segmented-Group Detector (handles 4-8 sibling OTP boxes without maxlength="1" or
    // autocomplete="one-time-code", e.g. Fiverr React dW maxlength="6,6,6,6,6,1" or plain underline numeric boxes)
    const segCandidateInputs = Array.from(new Set([...targets, ...document.querySelectorAll(
      'input[type="text"], input[type="tel"], input[type="number"], input[type="password"], input:not([type])'
    )])).filter(isInteractiveElement).filter(el => !isDisqualifiedInput(el));

    if (segCandidateInputs.length >= 4) {
      const rowGroups = new Map();
      for (const inp of segCandidateInputs) {
        let groupKey = inp.parentElement || null;
        if (!groupKey) continue;
        // If each box is wrapped in its own single-input wrapper div/span, group by the shared row container
        const siblingsInParent = typeof groupKey.querySelectorAll === "function"
          ? Array.from(groupKey.querySelectorAll('input:not([type="hidden"])')).length
          : 0;
        if (siblingsInParent === 1 && groupKey.parentElement) {
          groupKey = groupKey.parentElement;
        }
        if (!rowGroups.has(groupKey)) rowGroups.set(groupKey, []);
        rowGroups.get(groupKey).push(inp);
      }

      const isMfaOrOtpUrl = authFormContextRegex.test(locPathAndSearch);
      for (const [rowEl, group] of rowGroups.entries()) {
        if (group.length < 4 || group.length > 8) continue;

        // Reject groups whose inputs have distinct non-code form field names/placeholders (e.g. min_price, max_price, qty, city)
        const distinctPlaceholders = new Set(group.map(i => (i.placeholder || "").trim().toLowerCase()).filter(p => p.length > 2 && !/^[-•*0x_#]+$/i.test(p)));
        const distinctBaseNames = new Set(group.map(i => (i.name || "").trim().toLowerCase().replace(/[\d_\-\[\]]+/g, "")).filter(Boolean));
        if (distinctPlaceholders.size >= 2 || distinctBaseNames.size >= 2) continue;

        // Require segmented-box shape: numeric/digit hint, short maxlength (<= 8), or compact visual row boxes
        let numericHintCount = 0;
        let shortMaxLenCount = 0;
        let compactBoxCount = 0;
        for (const inp of group) {
          const imode = (typeof inp.getAttribute === "function" ? (inp.getAttribute("inputmode") || "") : "").toLowerCase();
          const pat = (typeof inp.getAttribute === "function" ? (inp.getAttribute("pattern") || "") : "");
          const itype = (inp.type || "").toLowerCase();
          const minAttr = typeof inp.getAttribute === "function" ? inp.getAttribute("min") : null;
          const maxAttr = typeof inp.getAttribute === "function" ? inp.getAttribute("max") : null;
          const ml = parseInt(typeof inp.getAttribute === "function" ? inp.getAttribute("maxlength") : inp.maxLength, 10);
          if (imode === "numeric" || imode === "decimal" || /^\[?0-9\]?\*?$|\\d/.test(pat) || itype === "tel" || itype === "number" || (minAttr === "0" && maxAttr === "9")) {
            numericHintCount++;
          }
          if (!isNaN(ml) && ml >= 1 && ml <= 8) {
            shortMaxLenCount++;
          }
          if (typeof inp.getBoundingClientRect === "function") {
            const r = inp.getBoundingClientRect();
            if (r && r.width > 0 && r.width <= 90 && r.height > 0 && r.height <= 90) {
              compactBoxCount++;
            }
          }
        }
        const looksSegmented = numericHintCount >= group.length - 1
          || shortMaxLenCount === group.length
          || compactBoxCount === group.length;
        if (!looksSegmented) continue;

        // Strict verification-code context gate: climb up to 6 ancestors (stopping before BODY/HTML or >2500 chars)
        let ctxEl = rowEl;
        let ctxText = "";
        for (let step = 0; step < 6 && ctxEl; step++) {
          const tag = (ctxEl.tagName || "").toUpperCase();
          if (tag === "HTML") break;
          const txt = (ctxEl.textContent || "").replace(/\s+/g, " ").trim();
          if (txt.length <= 2500) {
            ctxText = txt;
          }
          if (verificationContainerHeadingRegex.test(ctxText)) break;
          if (tag === "BODY" || tag === "MAIN" || tag === "FORM") break;
          ctxEl = ctxEl.parentElement;
        }
        const indexedOtp = group.every((el, i) =>
          el.getAttribute && el.getAttribute("data-testid") === "otp-input-" + i);
        const hasStrongContext = indexedOtp || verificationContainerHeadingRegex.test(ctxText)
          || (isMfaOrOtpUrl && /(?:code|verify|verification|otp|pin|passcode|resend|验证码)/i.test(ctxText));
        if (hasStrongContext) {
          collect(group);
          segments.push(group);
        }
      }
    }

    // 7. contenteditable OTP components
    const editables = Array.from(document.querySelectorAll(
      '[contenteditable="true"][id*="otp" i], [contenteditable="true"][class*="otp" i], [contenteditable="true"][data-testid*="otp" i]'
    )).filter(el => el.offsetParent !== null && isInteractiveElement(el) && !isDisqualifiedInput(el));
    collect(editables);
    if (targets.size === 1) return Array.from(targets);
    const row = segments.find(group => group.length === targets.size && group.every(el => targets.has(el)));
    return row ? sortInputsByVisualOrder(row) : [];
  }

  // Sniff recipient email address mentioned on page (e.g. "sent a 6-digit verification code to alex.turner@example.com")
  function findEmailOnPage() {
    if (typeof document === "undefined" || !document.body) return null;

    const systemEmailRegex = /(?:support|help|sales|contact|privacy|terms|billing|security|abuse|info|noreply|no-reply|service|mailer-daemon)@/i;
    const dummyDomainRegex = /(?:example\.com|domain\.com|yourdomain\.com|test\.com)/i;
    const blockBoundaryTags = new Set([
      "DIV", "P", "LABEL", "H1", "H2", "H3", "H4", "H5", "H6",
      "LI", "TD", "TH", "TR", "SECTION", "ARTICLE", "MAIN",
      "HEADER", "FOOTER", "FORM", "FIELDSET", "BUTTON", "BR",
      "UL", "OL", "DD", "DT", "BLOCKQUOTE", "HR", "OPTION", "SELECT", "TEXTAREA", "INPUT"
    ]);
    const commonTlds = new Set([
      "com", "org", "net", "edu", "gov", "mil", "int", "info", "biz", "name", "pro", "xyz",
      "io", "ai", "co", "me", "us", "uk", "ca", "au", "de", "fr", "jp", "cn", "sg", "hk",
      "tw", "kr", "in", "id", "my", "th", "vn", "ph", "nz", "eu", "ch", "nl", "se", "no",
      "fi", "dk", "es", "it", "pt", "pl", "cz", "at", "be", "ie", "gr", "tr", "ru", "ua",
      "br", "mx", "ar", "cl", "za", "ae", "il", "sa",
      "app", "dev", "gg", "so", "sh", "to", "cc", "tv", "ly", "fm", "am", "im", "is",
      "cloud", "tech", "site", "online", "store", "shop", "email", "mail", "page", "link",
      "live", "life", "work", "world", "space", "club", "team", "blog", "news", "media",
      "design", "studio", "agency", "digital", "global", "network", "systems", "solutions",
      "software", "support", "services", "company", "finance", "capital", "ventures", "academy"
    ]);

    // Extract text while preserving whitespace across block and sibling DOM boundaries
    // so `<p>We sent a code to <span>user@example.org</span></p><label>Verification code</label>`
    // never glues `Verification` onto the email TLD.
    function getNodeReadableText(node, depth) {
      if (!node) return "";
      const d = depth || 0;
      if (d > 12) return typeof node.textContent === "string" ? node.textContent : "";
      if (node.nodeType === 3) {
        return String(node.nodeValue || node.textContent || "");
      }
      const tag = String(node.tagName || "").toUpperCase();
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT") return "";
      if (tag === "BR") return "\n";

      if (node.childNodes && node.childNodes.length > 0) {
        let out = "";
        for (let i = 0; i < node.childNodes.length; i++) {
          const child = node.childNodes[i];
          if (!child) continue;
          const childTag = String(child.tagName || "").toUpperCase();
          const isBlock = child.nodeType === 1 && blockBoundaryTags.has(childTag);
          const part = getNodeReadableText(child, d + 1);
          if (!part) continue;
          if (out.length > 0) {
            const prevEndsSpace = /\s$/.test(out);
            const nextStartsSpace = /^\s/.test(part);
            if (isBlock) {
              if (!prevEndsSpace && !nextStartsSpace) out += "\n";
            } else if (!prevEndsSpace && !nextStartsSpace) {
              // Separate adjacent inline elements when the previous segment already ends
              // in an email-like domain (e.g. <span>user@example.org</span><span>Verification</span>)
              if (/[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$/.test(out) && /^[a-zA-Z0-9]/.test(part)) {
                out += " ";
              }
            }
          }
          out += part;
          if (isBlock && !/\s$/.test(out)) {
            out += "\n";
          }
        }
        return out;
      }

      if (typeof node.innerText === "string" && node.innerText.length > 0) {
        return node.innerText;
      }

      // Mock DOM fallback: when a container exposes `children` whose raw textContent sum
      // equals the parent's concatenated textContent, join children with newlines.
      if (Array.isArray(node.children) && node.children.length > 0) {
        const rawParent = typeof node.textContent === "string" ? node.textContent : "";
        let rawChildrenConcat = "";
        const childParts = [];
        let allHaveText = true;
        for (let i = 0; i < node.children.length; i++) {
          const c = node.children[i];
          if (!c || typeof c.textContent !== "string") {
            allHaveText = false;
            break;
          }
          rawChildrenConcat += c.textContent;
          childParts.push(getNodeReadableText(c, d + 1));
        }
        if (allHaveText && rawParent && rawChildrenConcat === rawParent) {
          return childParts.join("\n");
        }
      }

      return typeof node.textContent === "string" ? node.textContent : "";
    }

    function sanitizeEmail(email) {
      if (!email) return "";
      let clean = String(email).trim().replace(/[•●∗]/g, "*").replace(/^[<(\['"]+/, "").replace(/[>'\])".,;:!?]+$/, "").trim();
      const atIdx = clean.lastIndexOf("@");
      if (atIdx <= 0) return clean;
      const local = clean.slice(0, atIdx);
      const domainRaw = clean.slice(atIdx + 1).replace(/\.+$/, "");
      const labels = domainRaw.split(".").filter(Boolean);
      if (labels.length < 2) return `${local}@${domainRaw}`;

      // 1. Strip dot-glued sentence words after a known TLD (e.g. 'user@example.org' + '.Enter')
      while (labels.length >= 3) {
        const prev = labels[labels.length - 2];
        const last = labels[labels.length - 1];
        const prevLower = prev.toLowerCase();
        const lastLower = last.toLowerCase();
        const isCapAfterLowerTld = (commonTlds.has(prevLower) || prev.includes("*")) && /^[a-z*]+$/.test(prev) && /^[A-Z]/.test(last);
        const isGluedUiWord = (commonTlds.has(prevLower) || prev.includes("*")) && !commonTlds.has(lastLower) && /^(?:verification|verify|enter|check|please|code|resend|submit|continue|login|signin|signup|confirm|didn|back|next|click|expires|valid|otp|pin|passcode)$/i.test(lastLower);
        if (isCapAfterLowerTld || isGluedUiWord) {
          labels.pop();
        } else {
          break;
        }
      }

      // 2. Strip non-alpha / CamelCase / same-case UI suffixes glued to the final TLD
      let tld = labels[labels.length - 1];
      if (tld.includes("*")) {
        // Preserve `*` wildcards in masked TLDs (e.g. `1**********@g****.c**`), stripping only non-email noise or glued UI suffixes
        tld = tld.replace(/[^a-zA-Z*]+.*$/, "");
        const maskedGlue = tld.match(/^([a-zA-Z]*\*+)([A-Z][a-zA-Z]*)$/);
        if (maskedGlue && /^(?:verification|verify|code|enter|check|inbox|didn|resend|submit|continue|login|signin|signup|back|next|please|confirm|passcode|otp|token|expires|valid|security|auth|account|email|click|step|your|sent)/i.test(maskedGlue[2])) {
          tld = maskedGlue[1];
        }
        labels[labels.length - 1] = tld;
      } else if (!/^xn--/i.test(tld)) {
        // Non-punycode TLDs never contain digits, hyphens, or non-ASCII characters
        const alphaPrefix = tld.match(/^([a-zA-Z]{2,})(?=[^a-zA-Z])/);
        if (alphaPrefix) {
          tld = alphaPrefix[1];
        }
        // Mixed-case boundary inside TLD (e.g. comVerification, comVERIFICATION, comEnter, ComVerification, ukCode)
        const camelGlue = tld.match(/^([a-z]{2,10}|[A-Z][a-z]{1,9})([A-Z][a-zA-Z]*)$/);
        if (camelGlue) {
          tld = camelGlue[1];
        } else if ((/^[A-Z]+$/.test(tld) || /^[a-z]+$/.test(tld)) && !commonTlds.has(tld.toLowerCase()) && tld.length >= 6) {
          // Same-case all-caps or all-lowercase known-TLD + UI word glue (e.g. ORGVERIFICATION, comverification)
          const sameCaseGlue = tld.match(/^(com|org|net|edu|gov|mil|info|biz|pro|xyz|app|dev|cloud|tech|io|ai|co|me|us|uk|ca|au|de|fr|jp|cn|sg|hk|tw|kr|gg|so|sh|eu)(verification|verify|code|enter|check|inbox|didn|resend|submit|continue|login|signin|signup|back|next|please|confirm|passcode|otp|token|expires|valid|security|auth|account|email|click|step|your|sent)[a-z]*$/i);
          if (sameCaseGlue) {
            tld = sameCaseGlue[1];
          }
        }
        labels[labels.length - 1] = tld;
      }

      return `${local}@${labels.join(".")}`;
    }

    function isValidUserEmail(email, allowMasked = false) {
      const clean = sanitizeEmail(email).toLowerCase();
      if (!clean) return false;
      if (systemEmailRegex.test(clean) || dummyDomainRegex.test(clean)) return false;
      if (!clean.includes("*")) {
        if (!/^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$/.test(clean)) return false;
        const tld = clean.split(".").pop() || "";
        if (!(/^[a-z]{2,24}$/.test(tld) || /^xn--[a-z0-9-]{2,59}$/.test(tld))) return false;
        return true;
      }
      if (!allowMasked) return false;
      // Strict masked-email acceptance (Tier-1 high-fidelity sentence context only):
      // requires dotted domain (`g****.c**`), alphanumeric anchors in both local and domain, and valid TLD mask (`c**`).
      if (!/^[a-zA-Z0-9_.+*-]+@[a-zA-Z0-9*-]+(?:\.[a-zA-Z0-9*-]+)+$/.test(clean)) return false;
      const atIdx = clean.lastIndexOf("@");
      const local = clean.slice(0, atIdx);
      const dom = clean.slice(atIdx + 1);
      if (!/[a-z0-9]/.test(local) || !/[a-z0-9]/.test(dom)) return false;
      const tld = dom.split(".").pop() || "";
      if (!/^[a-z*]{2,24}$/.test(tld)) return false;
      return true;
    }

    // 1. High-fidelity sentence matching: e.g. "sent a 6-digit verification code to alex.turner@example.com"
    // or "We emailed the code to 1**********@g****.c**, check your inbox"
    const sentencePatterns = [
      /(?:(?:sent|emailed)\s+(?:the\s+|a\s+|your\s+)?(?:\d+[- ]*(?:digit|char(?:acter)?|letter)\s+)?(?:verification\s+|security\s+|login\s+|device\s+|auth\s+)?(?:code|passcode|email|link|pin)\s+to|(?:verification|security)\s+code\s+(?:sent|emailed)\s+to|code\s+(?:was|has\s+been)\s+(?:sent|emailed)\s+to|(?:sent|emailed)\s+to|sent\s+an\s+email\s+to|check\s+your\s+email\s+at|发送至|发送到|已将验证码发送(?:至|到)|已向.*?发送验证码)\s*:?\s*([a-zA-Z0-9_.+*•●∗-]+@[a-zA-Z0-9*•●∗-]+\.[a-zA-Z0-9*•●∗.-]+)/i,
      /(?:to\s+protect\s+your\s+account[^\n]*?(?:sent|emailed)[^\n]*?to)\s*([a-zA-Z0-9_.+*•●∗-]+@[a-zA-Z0-9*•●∗-]+\.[a-zA-Z0-9*•●∗.-]+)/i,
      /([a-zA-Z0-9_.+*•●∗-]+@[a-zA-Z0-9*•●∗-]+\.[a-zA-Z0-9*•●∗.-]+)\s*(?:has\s+been\s+(?:sent|emailed)|receives?\s+(?:the|a)\s+code|接收验证码)/i
    ];

    const textNodes = Array.from(document.querySelectorAll("p, div, span, b, strong, em, td, li, h1, h2, h3, h4, section, main, article"));
    // Check most specific (shortest) elements first so `<p>We sent a code to <span>...</span></p>`
    // matches before an ancestor wrapper `<div>` that also contains adjacent form labels.
    const scoredNodes = [];
    for (let idx = 0; idx < textNodes.length; idx++) {
      const node = textNodes[idx];
      if (!node || (node.children && node.children.length > 5)) continue;
      const text = getNodeReadableText(node);
      if (!text || text.length > 500) continue;
      scoredNodes.push({ text, idx });
    }
    scoredNodes.sort((a, b) => a.text.length - b.text.length || a.idx - b.idx);

    let maskedSentenceCandidate = null;
    for (const item of scoredNodes) {
      for (const pat of sentencePatterns) {
        const match = item.text.match(pat);
        if (match && match[1]) {
          const cleaned = sanitizeEmail(match[1]);
          if (isValidUserEmail(cleaned, false)) {
            return cleaned;
          }
          if (!maskedSentenceCandidate && isValidUserEmail(cleaned, true)) {
            maskedSentenceCandidate = cleaned;
          }
        }
      }
    }

    // 2. Email inside or adjacent to the verification form or OTP input container
    const otpInputs = findOtpInputs();
    if (otpInputs.length > 0) {
      const container = (otpInputs[0].closest ? otpInputs[0].closest("form, .card, .modal, [role='dialog'], .content, .main, #content, .login-container") : null) || otpInputs[0].parentElement;
      if (container) {
        const tags = container.querySelectorAll ? container.querySelectorAll("b, strong, em, .email, [data-email]") : [];
        for (const tag of tags) {
          const t = sanitizeEmail(getNodeReadableText(tag));
          if (isValidUserEmail(t)) return t;
        }
        const m = getNodeReadableText(container).match(/[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+/g);
        if (m) {
          for (const em of m) {
            const cleaned = sanitizeEmail(em);
            if (isValidUserEmail(cleaned)) return cleaned;
          }
        }
      }
    }

    // 3. User profile / account info blocks on auth page (e.g. WHMCS sidebar "Account Information ... alex.turner@example.com")
    const accountInfoBlocks = document.querySelectorAll(".account-info, .account-information, #account-info, .user-info, .profile-info, [class*='account' i]");
    for (const block of accountInfoBlocks) {
      const m = getNodeReadableText(block).match(/[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+/g);
      if (m) {
        for (const em of m) {
          const cleaned = sanitizeEmail(em);
          if (isValidUserEmail(cleaned)) return cleaned;
        }
      }
    }

    // 4. Emphasis tags (b, strong, em, i, code, span)
    const emphases = document.querySelectorAll("b, strong, em, i, code, span");
    for (const el of emphases) {
      if (el.children && el.children.length > 2) continue;
      const m = getNodeReadableText(el).match(/[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+/g);
      if (m) {
        for (const em of m) {
          const cleaned = sanitizeEmail(em);
          if (isValidUserEmail(cleaned)) return cleaned;
        }
      }
    }

    // 5. Global unique user email scan across the whole page (catches custom WHMCS templates, notices, and footers)
    const pageText = (document.body && getNodeReadableText(document.body)) || "";
    const allPageMatches = pageText.match(/[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+/g);
    if (allPageMatches) {
      const candidates = Array.from(new Set(allPageMatches.map(sanitizeEmail).filter(isValidUserEmail)));
      if (candidates.length === 1) {
        return candidates[0];
      }
    }

    if (maskedSentenceCandidate) {
      return maskedSentenceCandidate;
    }

    return null;
  }

  // Find Email input field on page (for Cloudflare Access and passwordless Email-OTP login steps)
  function findEmailInput() {
    if (typeof document === "undefined" || !document.querySelector) return null;
    const isCloudflareOrTotpForm = Boolean(
      (typeof window !== "undefined" && window.location && window.location.hostname && window.location.hostname.includes("cloudflareaccess.com")) ||
      document.querySelector('form[action*="access" i], form[id*="totp" i]')
    );

    const selectors = ['input#login-email', 'input#email', 'input[name="email"]', 'input[type="email"]', 'input[autocomplete="email"]', '.EmailInput'];
    const emailOtpStepRegex = /(?:enter\s+your\s+email\s+to\s+(?:get\s+a\s+(?:login\s+|verification\s+|one-time\s+)?code|sign\s+in)|your\s+registered\s+email\s+to\s+log\s+in|or\s+enter\s+your\s+email\s+sign\s+up|get\s+a\s+(?:login\s+|verification\s+|one-time\s+)?code|send\s+(?:a\s+|me\s+a\s+)?(?:login\s+|verification\s+|one-time\s+|security\s+)?code|email\s+(?:you\s+|me\s+)?a\s+(?:login\s+|verification\s+|one-time\s+)?code|sign\s+in\s+with\s+(?:email\s+)?code|continue\s+with\s+email\s+code|receive\s+a\s+(?:login\s+|verification\s+)?code|we(?:'ll|\s+will)\s+send\s+a\s+(?:login\s+|verification\s+)?code|获取(?:邮箱)?验证码|发送(?:邮箱)?验证码|邮箱验证码登录|发送登录码)/i;
    const phoneStepBlockRegex = /(?:手机号登录|手机登录|短信登录|输入手机号|请输入手机号|phone\s+login|sign\s+in\s+with\s+phone|enter\s+your\s+phone)/i;

    for (const sel of selectors) {
      const candidates = typeof document.querySelectorAll === "function"
        ? Array.from(document.querySelectorAll(sel))
        : [document.querySelector(sel)].filter(Boolean);
      for (const el of candidates) {
        if (!el) continue;
        const visible = (typeof isInteractiveElement === "function") ? isInteractiveElement(el) : (el.offsetParent !== null);
        if (!visible) continue;
        const elMeta = `${el.name || ""} ${el.id || ""} ${el.placeholder || ""}`;
        if (/(?:phone|mobile|tel|手机|电话)/i.test(elMeta) && !/(?:email|邮箱)/i.test(elMeta)) continue;
        if (isCloudflareOrTotpForm) return el;

        // Check if this email input belongs to a passwordless Email-OTP login step (no visible password field in same form/card)
        const cardContainer = el.closest ? el.closest('[data-slot="card"], .card, [role="dialog"], .login-card, .auth-card, .auth0-lock-widget, .auth0-lock-form, main') : null;
        const formContainer = (el.closest ? el.closest('form') : null) || el.form || el.parentElement;
        const scopeContainers = [cardContainer, formContainer].filter(Boolean);
        if (scopeContainers.length === 0) continue;

        let hasVisiblePassword = false;
        let combinedScopeText = "";
        for (const sc of scopeContainers) {
          if (sc.querySelectorAll) {
            const pwdInputs = Array.from(sc.querySelectorAll('input[type="password"]'));
            if (pwdInputs.some(p => (typeof isInteractiveElement === "function") ? isInteractiveElement(p) : (p.offsetParent !== null))) {
              hasVisiblePassword = true;
              break;
            }
          }
          combinedScopeText += " " + ((sc.textContent || "").replace(/\s+/g, " ").trim());
        }
        if (hasVisiblePassword) continue;
        if (phoneStepBlockRegex.test(combinedScopeText) && !/(?:邮箱|邮件|email)/i.test(combinedScopeText)) continue;
        if (emailOtpStepRegex.test(combinedScopeText)) {
          return el;
        }
      }
    }
    return null;
  }

  function setInputValue(input, value, options) {
    input.focus();
    if (input.value || !isInteractiveElement(input)) return false;

    // Native prototype setter bypass for React/controlled inputs
    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set ||
                         Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value")?.set;

    if (nativeSetter) {
      nativeSetter.call(input, value);
    } else {
      input.value = value;
    }

    // React _valueTracker update:
    // Setting tracker.setValue("") ensures React recognizes that the value changed and fires onChange
    const tracker = input._valueTracker;
    if (tracker) {
      tracker.setValue("");
    }

    // Dispatch simulated paste event (handles input-otp and onPaste handlers; skipped on per-box segmented fill)
    if (!options || !options.skipPaste) {
      try {
        const dt = new DataTransfer();
        dt.setData("text/plain", value);
        input.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: dt }));
      } catch (e) {}
    }

    try {
      if (typeof InputEvent !== "undefined") {
        input.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: value }));
      }
    } catch (e) {}
    try {
      if (typeof Event !== "undefined") {
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    } catch (e) {}
    try {
      if (typeof KeyboardEvent !== "undefined") {
        input.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, key: value }));
        input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, key: value }));
      }
    } catch (e) {}
  }

  function setInputValueWithReactSupport(input, value, options) {
    input.focus();
    if (input.value || !isInteractiveElement(input)) return false;

    // Native prototype setter bypass for React/controlled inputs
    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set ||
                         Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value")?.set;

    if (nativeSetter) {
      nativeSetter.call(input, value);
    } else {
      input.value = value;
    }

    // React _valueTracker update:
    // Setting tracker.setValue("") ensures React recognizes that the value changed and fires onChange
    const tracker = input._valueTracker;
    if (tracker) {
      tracker.setValue("");
    }

    // Dispatch simulated paste event (handles input-otp and onPaste handlers; skipped on per-box segmented fill)
    if (!options || !options.skipPaste) {
      try {
        const dt = new DataTransfer();
        dt.setData("text/plain", value);
        input.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: dt }));
      } catch (e) {}
    }

    try {
      if (typeof InputEvent !== "undefined") {
        input.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: value }));
      }
    } catch (e) {}
    try {
      if (typeof Event !== "undefined") {
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    } catch (e) {}
    try {
      if (typeof KeyboardEvent !== "undefined") {
        input.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, key: value }));
        input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, key: value }));
      }
    } catch (e) {}
  }

  function isVerifyButton(btn) {
    const txt = (btn.textContent || btn.value || "").trim().toLowerCase();
    const negativeWords = [
      "resend", "re-send", "cancel", "back", "close", "dismiss", "edit", "change",
      "再送", "重新发送", "重发", "取消", "返回", "戻る", "前へ", "閉じる", "変更",
      "다시 보내기", "재전송", "취소", "뒤로", "이전", "닫기",
      "reenviar", "cancelar", "volver", "atrás", "atras", "cerrar",
      "renvoyer", "annuler", "retour", "fermer",
      "erneut senden", "abbrechen", "zurück", "zurueck", "schließen", "schliessen",
      "повторно", "отмена", "назад", "закрыть",
      "gửi lại", "hủy", "huỷ", "quay lại", "đóng",
      "ส่งอีกครั้ง", "ส่งใหม่", "ยกเลิก", "ย้อนกลับ", "ปิด",
      "kirim ulang", "batalkan", "kembali", "tutup"
    ];
    if (negativeWords.some(w => txt.includes(w))) {
      return false;
    }
    const verifyWords = [
      "verify", "continue", "submit", "confirm", "sign in", "log in", "next", "check", "validate", "proceed",
      "验证", "确认", "登录", "下一步", "提交", "登入", "進む", "次へ", "認証", "送信", "登録",
      "확인", "인증", "다음", "제출", "로그인",
      "verificar", "confirmar", "continuar", "siguiente", "enviar",
      "vérifier", "verifier", "confirmer", "continuer", "suivant", "valider", "soumettre",
      "bestätigen", "bestaetigen", "verifizieren", "weiter", "fortfahren", "absenden", "anmelden", "prüfen", "pruefen", "überprüfen",
      "подтвердить", "продолжить", "далее", "отправить", "войти",
      "xác thực", "xác nhận", "tiếp tục", "tiep tuc", "gửi",
      "ยืนยัน", "ดำเนินการต่อ", "ถัดไป", "ส่ง",
      "verifikasi", "konfirmasi", "lanjutkan", "kirim",
      "تأكيد", "تحقق", "متابعة", "إرسال", "पुष्टि", "सत्यापित"
    ];
    return verifyWords.some(w => txt.includes(w));
  }

  function triggerSubmit(targetElement, shouldSubmit, stillValid) {
    if (!shouldSubmit) return;

    const checkVerifyBtn = (typeof isVerifyButton === "function") ? isVerifyButton : function(b) {
      const txt = (b.textContent || b.value || "").trim().toLowerCase();
      const negativeWords = [
        "resend", "re-send", "cancel", "back", "close", "dismiss", "edit", "change",
        "再送", "重新发送", "重发", "取消", "返回", "戻る", "前へ", "閉じる", "変更",
        "다시 보내기", "재전송", "취소", "뒤로", "이전", "닫기",
        "reenviar", "cancelar", "volver", "atrás", "atras", "cerrar",
        "renvoyer", "annuler", "retour", "fermer",
        "erneut senden", "abbrechen", "zurück", "zurueck", "schließen", "schliessen",
        "повторно", "отмена", "назад", "закрыть",
        "gửi lại", "hủy", "huỷ", "quay lại", "đóng",
        "ส่งอีกครั้ง", "ส่งใหม่", "ยกเลิก", "ย้อนกลับ", "ปิด",
        "kirim ulang", "batalkan", "kembali", "tutup"
      ];
      if (negativeWords.some(w => txt.includes(w))) {
        return false;
      }
      const verifyWords = [
        "verify", "continue", "submit", "confirm", "sign in", "log in", "next", "check", "validate", "proceed",
        "验证", "确认", "登录", "下一步", "提交", "登入", "進む", "次へ", "認証", "送信", "登録",
        "확인", "인증", "다음", "제출", "로그인",
        "verificar", "confirmar", "continuar", "siguiente", "enviar",
        "vérifier", "verifier", "confirmer", "continuer", "suivant", "valider", "soumettre",
        "bestätigen", "bestaetigen", "verifizieren", "weiter", "fortfahren", "absenden", "anmelden", "prüfen", "pruefen", "überprüfen",
        "подтвердить", "продолжить", "далее", "отправить", "войти",
        "xác thực", "xác nhận", "tiếp tục", "tiep tuc", "gửi",
        "ยืนยัน", "ดำเนินการต่อ", "ถัดไป", "ส่ง",
        "verifikasi", "konfirmasi", "lanjutkan", "kirim",
        "تأكيد", "تحقق", "متابعة", "إرسال", "पुष्टि", "सत्यापित"
      ];
      return verifyWords.some(w => txt.includes(w));
    };

    setTimeout(() => {
      if (stillValid && !stillValid()) return;
      const isEnabledBtn = (b) => b && !b.disabled && !(typeof b.getAttribute === "function" && b.getAttribute("aria-disabled") === "true");
      // 1. Look for enclosing form (including external buttons linked via HTML5 form="form-id" in CardFooter)
      const form = targetElement.closest("form") || document.getElementById("totp-form");
      if (form) {
        const externalBtns = (form.id && typeof document !== "undefined" && document.querySelectorAll)
          ? Array.from(document.querySelectorAll(`button[form="${form.id}"], input[form="${form.id}"]`))
          : [];
        const allSubmitBtns = [
          ...Array.from(form.querySelectorAll('button[type="submit"], input[type="submit"], button:not([type]), input[type="button"], [role="button"], a.btn, a.button, a[class*="btn" i], a[class*="button" i]')),
          ...externalBtns
        ];
        const verifySubmit = allSubmitBtns.find(b => checkVerifyBtn(b) && isEnabledBtn(b));
        if (verifySubmit) {
          verifySubmit.click();
          return;
        }
        const submitBtn = form.querySelector('button[type="submit"], input[type="submit"]') || externalBtns.find(b => isEnabledBtn(b));
        if (isEnabledBtn(submitBtn)) {
          submitBtn.click();
          return;
        }
        const anyBtn = form.querySelector('button, [role="button"], a.btn, a.button');
        if (anyBtn && checkVerifyBtn(anyBtn) && isEnabledBtn(anyBtn)) {
          anyBtn.click();
          return;
        }
        try {
          form.submit();
          return;
        } catch (e) {}
      }

      // 2. Look for verify button in modal/dialog container or page
      const container = targetElement.closest('[role="dialog"], [role="region"], .modal, .card, main') || document.body;
      const buttons = container ? container.querySelectorAll('button, [role="button"], input[type="button"], input[type="submit"], a.btn, a.button, a[class*="btn" i], a[class*="button" i]') : [];
      for (const btn of buttons) {
        if (checkVerifyBtn(btn) && isEnabledBtn(btn) && btn.offsetParent !== null) {
          btn.click();
          return;
        }
      }
    }, 300);
  }

  function fillAndSubmit(code, submit = true, messageId = null, receivedAtMs = 0, stillBound = null) {
    const cleanCode = String(code).trim();
    if (!cleanCode) return false;
    const upperCode = cleanCode.toUpperCase();
    const domain = detectTargetDomain();
    const recMs = Number(receivedAtMs) || 0;
    if (isCodeRejected(cleanCode, messageId, recMs, domain)) {
      return false;
    }

    const state = getAuthState(domain);
    const alreadySubmitted = ((state.submissionCounts && (state.submissionCounts[cleanCode] || state.submissionCounts[upperCode])) || 0) >= 1;
    const shouldActuallySubmit = submit && !alreadySubmitted;

    const inputs = findOtpInputs();
    if (!inputs || inputs.length === 0) return false;
    if (inputs.length > 1 && inputs.length !== cleanCode.length) return false;
    if (inputs.length === 1 && inputs[0].maxLength > 0 && inputs[0].maxLength < cleanCode.length) return false;
    const read = el => String((el.isContentEditable ? el.textContent : el.value) || "");
    if (inputs.some(el => read(el) !== "")) return false;
    const id = messageId == null ? "" : String(messageId);
    if (id && (state.filledIds || []).includes(id)) return false;
    if (!fillAndSubmit.attempts) fillAndSubmit.attempts = new WeakMap();
    if (id && fillAndSubmit.attempts.get(inputs[0]) === id) return false;
    if (id) fillAndSubmit.attempts.set(inputs[0], id);
    const matches = () => inputs.every((el, i) => isInteractiveElement(el) &&
      read(el) === (inputs.length === 1 ? cleanCode : cleanCode[i]));
    const finish = () => {
      if (!matches() || (stillBound && !stillBound())) return false;
      if (id) {
        state.filledIds = [...(state.filledIds || []), id].slice(-32);
        saveAuthState(state, domain);
      }
      const submitEnabled = shouldActuallySubmit && (typeof autoSubmit === "undefined" || autoSubmit);
      if (submitEnabled) recordCodeSubmitted(cleanCode, messageId, domain);
      triggerSubmit(inputs[inputs.length - 1], submitEnabled, () =>
        matches() && (!stillBound || stillBound()) &&
        findOtpInputs().length === inputs.length && (typeof autoSubmit === "undefined" || autoSubmit) &&
        (typeof isDomainDisabled !== "function" || !isDomainDisabled(domain)));
      return true;
    };

    // Case 1: contenteditable OTP component
    if (inputs.length === 1 && inputs[0].isContentEditable) {
      const el = inputs[0];
      el.focus();
      if (read(el) || !isInteractiveElement(el)) return false;
      el.textContent = cleanCode;
      el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: cleanCode }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      return finish();
    }

    // Case 2: Single input (including React input-otp / shadcn, numeric, alphanumeric, or pure-letter codes)
    const setValueFn = (typeof setInputValueWithReactSupport === "function") ? setInputValueWithReactSupport : setInputValue;
    if (inputs.length === 1) {
      const input = inputs[0];
      try { if (setValueFn(input, cleanCode) === false) return false; } catch (_) { return false; }
      return finish();
    }

    // Case 3: Segmented multi-box inputs (4, 6, 8 numeric/alpha/alphanumeric boxes)
    if (inputs.length > 1) {
      const boxCount = Math.min(inputs.length, cleanCode.length);
      const allBoxesPopulated = () => boxCount > 0 && inputs.slice(0, boxCount).every(
        (inp, idx) => String(inp.value || "").toUpperCase() === cleanCode[idx].toUpperCase()
      );

      // 3a. Attempt full-code clipboard paste event on first input
      try {
        if (typeof inputs[0].focus === "function") inputs[0].focus();
        const dt = new DataTransfer();
        dt.setData("text/plain", cleanCode);
        const pasteEvt = new ClipboardEvent("paste", {
          bubbles: true,
          cancelable: true,
          clipboardData: dt
        });
        inputs[0].dispatchEvent(pasteEvt);
      } catch (e) {}

      // 3b. React onChange multi-char splitter (e.g. Fiverr dW: maxLength=6 on box 0, no onPaste handler):
      // if box 0 accepts the full code length (maxLength >= cleanCode.length or unset != 1), try setting the
      // full code once so React distributes digits atomically without per-box closure overwrites.
      if (!allBoxesPopulated()) {
        const attrMax = typeof inputs[0].getAttribute === "function" ? inputs[0].getAttribute("maxlength") : null;
        const firstMaxRaw = (attrMax !== null && attrMax !== undefined && attrMax !== "") ? attrMax : inputs[0].maxLength;
        const firstMaxLen = parseInt(firstMaxRaw, 10);
        const firstAcceptsFullCode = (!isNaN(firstMaxLen) && firstMaxLen >= cleanCode.length);
        if (firstAcceptsFullCode) {
          setValueFn(inputs[0], cleanCode, { skipPaste: true });
        }
      }

      // 3c. Fallback: fill each box individually if neither paste nor multi-char onChange populated all boxes
      if (!allBoxesPopulated()) {
        for (let i = 0; i < boxCount; i++) {
          const char = cleanCode[i];
          const inp = inputs[i];
          setValueFn(inp, char, { skipPaste: true });
          try {
            if (typeof KeyboardEvent !== "undefined") {
              inp.dispatchEvent(new KeyboardEvent("keypress", { bubbles: true, key: char, charCode: char.charCodeAt(0) }));
            }
          } catch (e) {}
        }
      }

      return finish();
    }

    return false;
  }

  function fillEmailAndSubmit(email) {
    if (!email) return;
    const input = findEmailInput();
    if (!input) return;
    const domain = detectTargetDomain();
    if (domain) {
      setStorageItem("spark_otp_last_email_" + domain, email);
      // The auto-email path is a real login request: capture the exact instant so the
      // *first* OTP query is bounded by it rather than accepting a stale code.
      recordLoginRequest(domain, "auto_email");
    }
    const setValueFn = (typeof setInputValueWithReactSupport === "function") ? setInputValueWithReactSupport : setInputValue;
    setValueFn(input, email);

    setTimeout(() => {
      const form = input.closest("form") || document.getElementById("totp-form");
      if (form) {
        const externalBtn = (form.id && typeof document !== "undefined" && document.querySelector)
          ? document.querySelector(`button[form="${form.id}"][type="submit"], input[form="${form.id}"][type="submit"], button[form="${form.id}"]`)
          : null;
        const submitBtn = form.querySelector('button[type="submit"], input[type="submit"], button:not([type])') || externalBtn;
        if (submitBtn && !submitBtn.disabled) {
          submitBtn.click();
          return;
        }
        if (typeof form.requestSubmit === "function") {
          try { form.requestSubmit(); return; } catch (e) {}
        }
        form.submit();
      }
    }, 250);
  }

  function diagnoseSyntheticSample(sample = {}) {
    const s = sample && typeof sample === "object" ? sample : {};
    const maxLenRaw = s.maxlength !== undefined ? s.maxlength : s.maxLength;
    const attrs = {
      type: s.type || "text",
      name: s.name || "",
      id: s.id || "",
      placeholder: s.placeholder || "",
      autocomplete: s.autocomplete || "",
      maxlength: maxLenRaw ? String(maxLenRaw) : null,
      size: s.size ? String(s.size) : null,
      "aria-label": s.ariaLabel || "",
      "data-testid": s.testId || "",
      "data-input-otp": s.dataInputOtp ? "true" : null,
      class: s.className || ""
    };
    const mockEl = {
      tagName: "INPUT",
      type: attrs.type,
      name: attrs.name,
      id: attrs.id,
      placeholder: attrs.placeholder,
      autocomplete: attrs.autocomplete,
      className: attrs.class,
      value: s.value || "",
      disabled: false,
      readOnly: false,
      getAttribute(k) {
        return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null;
      }
    };
    let host = s.hostname || "";
    let path = s.pathname || "";
    if (s.url && (!host || !path)) {
      try {
        const u = new URL(s.url);
        if (!host) host = u.hostname;
        if (!path) path = u.pathname;
      } catch (e) {}
    }
    const ctxText = [s.contextText, s.formText, s.headingText, s.pageText].filter(Boolean).join(" ").trim();
    const diag = diagnoseDomInput(mockEl, {
      label: s.label || s.labelText || "",
      contextText: ctxText,
      hostname: host,
      pathname: path,
      isSyntheticSample: true,
      emailOnlyMode: typeof s.emailOnlyMode === "boolean" ? s.emailOnlyMode : undefined,
      customBlockedTerms: Array.isArray(s.customBlockedTerms) ? s.customBlockedTerms : undefined
    });
    if (!diag.disqualified && diag.rule_id === "candidate_passed_disqualification") {
      const affinityCorpus = `${attrs.name} ${attrs.id} ${attrs.placeholder} ${attrs["aria-label"]} ${attrs["data-testid"]} ${attrs.class} ${s.label || s.labelText || ""} ${ctxText} ${host} ${path}`;
      const hasPositiveAffinity = /(?:verification|verify|two[-_ ]*factor|twofa|2fa|totp|otp|\bvcode\b|passcode|one[-_ ]*time|6-digit|4-digit|8-digit|6-char(?:acter)?|6-letter|4-char(?:acter)?|8-char(?:acter)?|alphanumeric[-_ ]*code|email[-_ ]*code|security[-_ ]*code|auth(?:entication)?[-_ ]*code|confirm(?:ation)?[-_ ]*code|login[-_ ]*code|device[-_ ]*code|your\s+code|email\s+with\s+(?:the|a)\s+code|input[-_ ]*code|code[-_ ]*input|pin[-_ ]*input|otp[-_ ]*input|codeinput|code[-_ ]*auth(?:entication)?|browser_auth|cdn-cgi\/access|cloudflareaccess|验证码|校验码|动态码|安全码|驗證碼|校驗碼|動態碼|安全碼|ワンタイム|認証コード|確認コード|セキュリティコード|인증번호|인증코드|확인코드|보안코드|código|codigo|verificación|verificacion|seguridad|confirmación|vérification|sécurité|verifizierung|bestätigung|sicherheit|einmalpasswort|подтверждения|верификации|безопасности|mã\s*xác\s*thực|mã\s*otp|รหัส\s*otp|รหัสยืนยัน|kode\s*verifikasi|رمز\s*التحقق|सत्यापन)/i.test(affinityCorpus);
      if (!hasPositiveAffinity) {
        return Object.assign({}, diag, {
          qualified: false,
          disqualified: false,
          channel: "none",
          rule_id: "not_matched_by_selectors",
          reason: "Input not disqualified, but lacks OTP selector or label affinity"
        });
      }
    }
    return diag;
  }

  function diagnosePageDom() {
    const domainInfo = typeof detectTargetDomainInfo === "function"
      ? detectTargetDomainInfo()
      : {
          domain: detectTargetDomain(),
          frame_host: (typeof window !== "undefined" && window.location && window.location.hostname) ? window.location.hostname : detectTargetDomain(),
          domain_source: "page_host"
        };
    const domain = domainInfo.domain;
    const frameHost = domainInfo.frame_host;
    const domainSource = domainInfo.domain_source;
    const isIframe = (typeof window !== "undefined" && window.top && window.self !== window.top);
    const domainDisabled = typeof isDomainDisabled === "function" ? isDomainDisabled(domain) : false;
    const detectedEmail = typeof resolveDetectedPageEmail === "function"
      ? (resolveDetectedPageEmail(domain) || null)
      : findEmailOnPage();
    const otpInputs = findOtpInputs();
    const emailInput = typeof findEmailInput === "function" ? findEmailInput() : null;
    const brandHint = typeof detectPageBrandHint === "function" ? detectPageBrandHint() : "";

    const allInputs = (typeof document !== "undefined" && document.querySelectorAll)
      ? Array.from(document.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="checkbox"]):not([type="radio"])'))
      : [];

    const candidateDiagnostics = [];
    let primaryBlockedChannel = null;
    let primaryBlockedRule = null;
    let primaryBlockedReason = null;

    for (const inp of allInputs.slice(0, 20)) {
      if (typeof isInteractiveElement === "function" && !isInteractiveElement(inp)) continue;
      const diag = diagnoseDomInput(inp);
      const isSelectedOtp = otpInputs.includes(inp);
      const isEmailLoginStepInput = !isSelectedOtp && otpInputs.length === 0 && emailInput === inp;
      candidateDiagnostics.push({
        label: diag.label,
        input_summary: diag.input_summary,
        qualified: isSelectedOtp || isEmailLoginStepInput,
        disqualified: isEmailLoginStepInput ? false : diag.disqualified,
        channel: isSelectedOtp ? "email_otp" : (isEmailLoginStepInput ? "email_login_step" : diag.channel),
        rule_id: isSelectedOtp
          ? diag.rule_id
          : (isEmailLoginStepInput ? "passwordless_email_step" : (diag.disqualified ? diag.rule_id : "not_matched_by_selectors")),
        reason: isSelectedOtp
          ? diag.reason
          : (isEmailLoginStepInput
              ? "Passwordless Email-OTP login step (Step 1) — ready to send code or watch for OTP"
              : (diag.disqualified ? diag.reason : "Input not disqualified, but lacks OTP selector affinity"))
      });
      if (diag.disqualified && ["card_payment_blocked", "authenticator_app_blocked", "sms_only_blocked", "custom_blocked"].includes(diag.channel)) {
        if (!primaryBlockedChannel) {
          primaryBlockedChannel = diag.channel;
          primaryBlockedRule = diag.rule_id;
          primaryBlockedReason = diag.reason;
        }
      }
    }

    let pageChannel = "none";
    let pageVerdict = "No verification input active on page";
    let pageRuleId = "no_otp_inputs";

    if (domainDisabled) {
      pageChannel = "site_disabled";
      pageRuleId = "domain_disabled_by_user";
      pageVerdict = `Auto-detection is disabled on ${domain}`;
    } else if (otpInputs.length > 0) {
      pageChannel = "email_otp";
      const firstDiag = diagnoseDomInput(otpInputs[0]);
      pageRuleId = firstDiag.rule_id || "qualified_email_otp";
      pageVerdict = `Active Email OTP field (${otpInputs.length} input${otpInputs.length > 1 ? "s" : ""}) — ${firstDiag.reason || "Ready to autofill"}`;
    } else if (primaryBlockedChannel) {
      pageChannel = primaryBlockedChannel;
      pageRuleId = primaryBlockedRule;
      pageVerdict = primaryBlockedReason;
    } else if (emailInput) {
      pageChannel = "email_login_step";
      pageRuleId = "passwordless_email_step";
      pageVerdict = "Passwordless Email Login step detected — ready to prefill email or watch for OTP";
    }

    return {
      domain,
      frame_host: frameHost,
      domain_source: domainSource,
      is_iframe: Boolean(isIframe),
      domain_disabled: Boolean(domainDisabled),
      email_only_mode: typeof emailOnlyMode === "boolean" ? emailOnlyMode : true,
      custom_blocked_terms: typeof customBlockedTerms !== "undefined" && Array.isArray(customBlockedTerms) ? customBlockedTerms : [],
      detected_email: detectedEmail || null,
      brand_hint: brandHint || null,
      email_input_detected: Boolean(emailInput),
      otp_input_count: otpInputs.length,
      detected_channel: pageChannel,
      page_channel: pageChannel,
      page_rule_id: pageRuleId,
      verdict: pageVerdict,
      page_verdict: pageVerdict,
      race_guard: getRaceGuardReport(domain),
      candidates: candidateDiagnostics
    };
  }

  function candidateStillBound(domain, account) {
    const fallback = typeof selectedAccount === "string" ? selectedAccount : "";
    return domain === detectTargetDomain() && !isDomainDisabled(domain) &&
      getStorageItem("spark_otp_dismissed_" + domain) !== "1" &&
      account === (resolveDetectedPageEmail(domain) || fallback);
  }

  function acceptCandidate(otp, domain, account, receivedMs, submit) {
    if (!candidateStillBound(domain, account) || otp.is_expired || !otp.code ||
        (otp.expires_at && Date.parse(otp.expires_at) <= Date.now())) return false;
    if (!fillAndSubmit(otp.code, submit, otp.message_id, receivedMs,
        () => candidateStillBound(domain, account))) return false;
    activeCode = otp.code;
    recordRaceCandidate(domain, {
      code: otp.code, message_id: otp.message_id, received_at_ms: receivedMs, verdict: "accepted"
    });
    return true;
  }

  // === END CORE DOM DETECTION ENGINE (SSOT) ===

  // D1 fail-safe (2026-11-13): the email_ready pill must paint before any daemon
  // round-trip. A cold extension service worker measured 26s for /api/accounts on the
  // dual-IdP Cloudflare Access page, which hid the pill entirely at the 6s mark.
  const EMAIL_RESOLVE_TIMEOUT_MS = 2500;

  let resolvedAutoEmail = "";
  let currentPillState = "hidden";

  async function daemonFetchJson(url, timeoutMs) {
    // When timeoutMs > 0, never let a half-open extension message channel or a stalled
    // fetch keep the caller (and its first paint) waiting forever.
    const bounded = (promise) => {
      if (!(timeoutMs > 0)) return promise;
      return Promise.race([
        promise,
        new Promise((resolve) => setTimeout(() => resolve(null), timeoutMs))
      ]);
    };
    if (typeof chrome !== "undefined" && chrome.runtime && typeof chrome.runtime.sendMessage === "function") {
      try {
        const proxyRes = await bounded(new Promise((resolve) => {
          chrome.runtime.sendMessage({ type: "SPARK_OTP_PROXY_FETCH", url }, (resp) => {
            if (chrome.runtime && chrome.runtime.lastError) {
              resolve(null);
              return;
            }
            resolve(resp || null);
          });
        }));
        if (proxyRes && proxyRes.ok && proxyRes.data) {
          return { ok: true, data: proxyRes.data };
        }
      } catch (e) {}
    }
    // A page-origin request to 127.0.0.1 triggers Chrome's Local Network Access prompt on every
    // public site, so only a page that is itself local may fall back to fetching the daemon directly.
    if (!isLocalPage()) return { ok: false, data: null };
    let res = null;
    try {
      res = await bounded(fetch(url, { cache: "no-store" }));
    } catch (e) {
      if (timeoutMs > 0) return { ok: false, data: null };
      throw e;
    }
    if (res && res.ok) {
      try {
        const data = await bounded(res.json());
        if (data) return { ok: true, data };
      } catch (e) {}
    }
    return { ok: false, data: null };
  }

  function knownPreferredEmail(domain) {
    // Synchronous hint sources only — never touches the daemon, so callers can paint
    // the email_ready pill immediately.
    const d = domain || detectTargetDomain();
    const remembered = d ? getStorageItem("spark_otp_last_email_" + d) : null;
    if (defaultEmail) return defaultEmail;
    if (selectedAccount) return selectedAccount;
    if (remembered) return remembered;
    if (resolvedAutoEmail) return resolvedAutoEmail;
    return "";
  }

  async function resolvePreferredEmail(domain, timeoutMs = EMAIL_RESOLVE_TIMEOUT_MS) {
    const known = knownPreferredEmail(domain);
    if (known) return known;
    try {
      const res = await daemonFetchJson(`http://127.0.0.1:${serverPort}/api/accounts`, timeoutMs);
      if (res.ok && res.data && Array.isArray(res.data.accounts) && res.data.accounts.length > 0) {
        resolvedAutoEmail = res.data.accounts[0];
        return resolvedAutoEmail;
      }
    } catch (e) {}
    return "";
  }

  function bindEmailStepCapture(emailInput, domain) {
    if (!emailInput || emailInput.dataset.sparkOtpBound === "1") return;
    emailInput.dataset.sparkOtpBound = "1";
    const d = domain || detectTargetDomain();
    const saveEmail = () => {
      const val = (emailInput.value || "").trim();
      if (val && val.includes("@") && d) {
        setStorageItem("spark_otp_last_email_" + d, val);
      }
    };
    emailInput.addEventListener("change", saveEmail, { passive: true });
    const form = emailInput.closest ? emailInput.closest("form") : emailInput.form;
    if (form) {
      form.addEventListener("submit", saveEmail, { passive: true });
    }
  }

  function getOrCreatePill() {
    let container = document.getElementById("spark-otp-pill-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "spark-otp-pill-container";
      document.body.appendChild(container);
    }
    return container;
  }

  function renderPill(state, data = {}) {
    // Avoid blocking tiny iframes (e.g. 3DS hidden frames)
    if (window.self !== window.top && (window.innerHeight < 100 || window.innerWidth < 150)) {
      return;
    }
    currentPillState = state;
    const container = getOrCreatePill();
    if (state === "hidden") {
      container.style.display = "none";
      return;
    }
    container.style.display = "block";

    if (state === "race_guarded" || state === "resend_sent" || state === "waiting_new_code" || state === "manual_required") {
      if (watchingTimer) {
        clearInterval(watchingTimer);
        watchingTimer = null;
      }
      const fmt = (ms) => {
        if (!ms) return "--:--:--";
        try {
          const dt = new Date(Number(ms));
          return `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}:${String(dt.getSeconds()).padStart(2, "0")}`;
        } catch (e) { return "--:--:--"; }
      };
      let titleKey = "raceGuardedTitle";
      let subtitleKey = "raceGuardedSubtitle";
      let vars = { time: fmt(data.since_at_ms) };
      let icon = ICONS.loader;
      if (state === "resend_sent") {
        titleKey = "resendSentTitle";
        subtitleKey = "resendSentSubtitle";
        vars = { attempt: data.attempt || 1, max: data.max || RACE_RESEND_MAX };
        icon = ICONS.mail;
      } else if (state === "waiting_new_code") {
        titleKey = "waitingNewCodeTitle";
        subtitleKey = "waitingNewCodeSubtitle";
        vars = { time: data.candidate_time || "--:--:--" };
        icon = ICONS.alert;
      } else if (state === "manual_required") {
        titleKey = "manualRequiredTitle";
        subtitleKey = "manualRequiredSubtitle";
        const reasonKeyMap = {
          resend_limit: "manualRequiredLimit",
          no_resend_control: "manualRequiredNoControl",
          email_unknown: "manualRequiredEmailUnknown",
          resend_unconfirmed: "manualRequiredResendUnconfirmed"
        };
        const reasonText = t(reasonKeyMap[data.reason] || "manualRequiredNoControl");
        vars = { reason: reasonText };
        icon = ICONS.alert;
      }
      container.innerHTML = `
        <div class="spark-otp-card">
          <div class="spark-otp-icon-wrap ${state === "manual_required" ? "warning" : "pulse"}">${icon}</div>
          <div class="spark-otp-content">
            <div class="spark-otp-title">${t(titleKey)}</div>
            <div class="spark-otp-subtitle">${t(subtitleKey, vars)}${data.domain ? ` <span class="spark-otp-meta-badge">${data.domain}</span>` : ""}</div>
          </div>
          <div class="spark-otp-actions">
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-btn-poll-now">${t("refresh")}</button>
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-dismiss-race" title="×">×</button>
          </div>
        </div>
      `;
      const refreshBtn = document.getElementById("spark-btn-poll-now");
      if (refreshBtn) {
        refreshBtn.addEventListener("click", () => {
          refreshBtn.textContent = "...";
          pollOnce(data.domain || detectTargetDomain(), refreshBtn);
        });
      }
      const dismissBtn = document.getElementById("spark-btn-dismiss-race");
      if (dismissBtn) {
        dismissBtn.addEventListener("click", () => {
          stopListening();
          renderPill("hidden");
        });
      }
      return;
    }

    if (state === "email_ready") {
      const targetEmail = (data.email || "").trim();
      const subtitleText = targetEmail
        ? t("readyToSend", { email: targetEmail })
        : t("emailStepDetected");
      container.innerHTML = `
        <div class="spark-otp-card">
          <div class="spark-otp-icon-wrap">${ICONS.mail}</div>
          <div class="spark-otp-content">
            <div class="spark-otp-title">${t("sparkLogin")}</div>
            <div class="spark-otp-subtitle">${subtitleText}</div>
          </div>
          <div class="spark-otp-actions">
            ${targetEmail ? `<button class="spark-otp-btn spark-otp-btn-primary" id="spark-btn-send-code">${t("sendCode")}</button>` : ''}
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-btn-watch-otp">${t("watchOtp")}</button>
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-dismiss-email" title="×">×</button>
          </div>
        </div>
      `;
      const btn = document.getElementById("spark-btn-send-code");
      if (btn && targetEmail) {
        btn.addEventListener("click", () => fillEmailAndSubmit(targetEmail));
      }
      const watchBtn = document.getElementById("spark-btn-watch-otp");
      if (watchBtn) {
        watchBtn.addEventListener("click", () => {
          const inp = findEmailInput();
          if (inp && inp.value && inp.value.includes("@")) {
            setStorageItem("spark_otp_last_email_" + detectTargetDomain(), inp.value.trim());
          }
          startListening();
        });
      }
      const dismissBtn = document.getElementById("spark-btn-dismiss-email");
      if (dismissBtn) {
        dismissBtn.addEventListener("click", () => {
          renderPill("hidden");
        });
      }
    } else if (state === "watching") {
      if (!watchingTimer) {
        watchingSeconds = 0;
        watchingTimer = setInterval(() => {
          watchingSeconds++;
          const timerEl = document.getElementById("spark-otp-timer");
          if (timerEl) {
            const mins = String(Math.floor(watchingSeconds / 60)).padStart(2, "0");
            const secs = String(watchingSeconds % 60).padStart(2, "0");
            timerEl.textContent = `${mins}:${secs}`;
          }
        }, 1000);
      }
      container.innerHTML = `
        <div class="spark-otp-card">
          <div class="spark-otp-icon-wrap pulse">${ICONS.loader}</div>
          <div class="spark-otp-content">
            <div class="spark-otp-title">${t("watchingTitle")}</div>
            <div class="spark-otp-subtitle">${t("watchingSubtitle")} <span class="spark-otp-meta-badge">${data.account || data.domain || t("allMailboxes")}</span> <span id="spark-otp-timer" class="spark-otp-timer-badge">00:00</span></div>
          </div>
          <div class="spark-otp-actions">
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-btn-poll-now" title="${t("refresh")}">${t("refresh")}</button>
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-mute-domain" title="${t("disableSite")}">🚫</button>
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-dismiss" title="×">×</button>
          </div>
        </div>
      `;
      const refreshBtn = document.getElementById("spark-btn-poll-now");
      if (refreshBtn) {
        refreshBtn.addEventListener("click", () => {
          refreshBtn.textContent = "...";
          pollOnce(data.domain, refreshBtn);
        });
      }
      const muteBtn = document.getElementById("spark-btn-mute-domain");
      if (muteBtn) {
        muteBtn.addEventListener("click", () => {
          const d = data.domain || detectTargetDomain();
          if (d) {
            if (!disabledDomains.includes(d)) {
              disabledDomains.push(d);
            }
            if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.sync) {
              chrome.storage.sync.set({ disabledDomains });
            }
            try {
              localStorage.setItem("spark_otp_disabled_domains", JSON.stringify(disabledDomains));
            } catch (e) {}
            setStorageItem("spark_otp_dismissed_" + d, "1");
          }
          stopListening();
          renderPill("hidden");
        });
      }
      const dismissBtn = document.getElementById("spark-btn-dismiss");
      if (dismissBtn) {
        dismissBtn.addEventListener("click", () => {
          stopListening();
          renderPill("hidden");
          const d = data.domain || detectTargetDomain();
          setStorageItem("spark_otp_dismissed_" + d, "1");
        });
      }
    } else if (state === "found") {
      if (watchingTimer) {
        clearInterval(watchingTimer);
        watchingTimer = null;
      }
      const remainingInfo = data.time_remaining_seconds
        ? t("remainingMin", { n: Math.max(1, Math.round(data.time_remaining_seconds / 60)) })
        : '';
      container.innerHTML = `
        <div class="spark-otp-card">
          <div class="spark-otp-icon-wrap success">${ICONS.key}</div>
          <div class="spark-otp-content">
            <div class="spark-otp-title">${t("codeFound")}<span class="spark-otp-code-highlight">${data.code}</span></div>
            <div class="spark-otp-subtitle">${t("autoFilled")}${remainingInfo}</div>
          </div>
          <div class="spark-otp-actions">
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-otp-btn-copy">${t("copy")}</button>
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-otp-btn-refresh-new" title="${t("refreshNew")}">${t("refreshNew")}</button>
            ${data.callback_url ? `<a class="spark-otp-btn spark-otp-btn-secondary" href="${data.callback_url}" target="_self">${ICONS.link} ${t("directJump")}</a>` : ''}
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-dismiss-found">×</button>
          </div>
        </div>
      `;

      const copyBtn = document.getElementById("spark-otp-btn-copy");
      if (copyBtn) {
        copyBtn.addEventListener("click", () => {
          navigator.clipboard.writeText(data.code);
          copyBtn.textContent = t("copied");
          setTimeout(() => { copyBtn.textContent = t("copy"); }, 1500);
        });
      }
      const refNewBtn = document.getElementById("spark-otp-btn-refresh-new");
      if (refNewBtn) {
        refNewBtn.addEventListener("click", () => {
          startListening();
        });
      }
      const dismissBtn = document.getElementById("spark-btn-dismiss-found");
      if (dismissBtn) {
        dismissBtn.addEventListener("click", () => {
          stopListening();
          renderPill("hidden");
        });
      }
    } else if (state === "code_failed") {
      if (watchingTimer) {
        clearInterval(watchingTimer);
        watchingTimer = null;
      }
      const titleHtml = data.code
        ? t("codeFailedTitle", { code: data.code })
        : t("codeFailedTitleGeneric");
      container.innerHTML = `
        <div class="spark-otp-card">
          <div class="spark-otp-icon-wrap warning">${ICONS.alert}</div>
          <div class="spark-otp-content">
            <div class="spark-otp-title">${titleHtml}</div>
            <div class="spark-otp-subtitle">${t("codeFailedSubtitle")} <span class="spark-otp-error-badge">${t("failedBadge")}</span></div>
          </div>
          <div class="spark-otp-actions">
            <button class="spark-otp-btn spark-otp-btn-secondary" id="spark-btn-poll-now" title="${t("refresh")}">${t("refresh")}</button>
            ${data.code ? `<button class="spark-otp-btn spark-otp-btn-secondary" id="spark-btn-force-fill" title="${t("forceFill")}">${t("forceFill")}</button>` : ''}
            <button class="spark-otp-btn spark-otp-btn-ghost" id="spark-btn-dismiss-failed" title="×">×</button>
          </div>
        </div>
      `;
      const refreshBtn = document.getElementById("spark-btn-poll-now");
      if (refreshBtn) {
        refreshBtn.addEventListener("click", () => {
          refreshBtn.textContent = "...";
          pollOnce(data.domain, refreshBtn);
        });
      }
      const forceFillBtn = document.getElementById("spark-btn-force-fill");
      if (forceFillBtn && data.code) {
        forceFillBtn.addEventListener("click", () => {
          const inputs = findOtpInputs();
          if (inputs.length === 1) {
            setInputValueWithReactSupport(inputs[0], data.code);
          } else if (inputs.length > 1) {
            for (let i = 0; i < inputs.length && i < data.code.length; i++) {
              setInputValueWithReactSupport(inputs[i], data.code[i], { skipPaste: true });
            }
          }
        });
      }
      const dismissBtn = document.getElementById("spark-btn-dismiss-failed");
      if (dismissBtn) {
        dismissBtn.addEventListener("click", () => {
          stopListening();
          renderPill("hidden");
        });
      }
    }
  }

  let resendGraceUntil = 0;
  let autoResendInFlight = false;

  function renderRaceCandidateOutcome(domain, account, candidate) {
    const receivedMs = Number(candidate.received_at_ms) || 0;
    const rejected = typeof isCodeRejected === "function"
      ? isCodeRejected(candidate.code, candidate.message_id, receivedMs, domain)
      : true;
    const rec = recordRaceCandidate(domain, {
      code: candidate.code,
      message_id: candidate.message_id,
      received_at_ms: receivedMs,
      rejected
    });
    if (rec.verdict === "excluded_stale") {
      renderPill("waiting_new_code", {
        candidate_time: rec.received_at_human,
        domain,
        account
      });
    } else {
      renderPill("code_failed", { code: candidate.code, domain, account });
    }
    return rec;
  }

  function attemptAutoResend(domain, pageErr) {
    if (autoResendInFlight) return { attempted: false, reason: "inflight" };
    const plan = planAutoResend(domain, pageErr, Date.now());
    const emailFallbackChain = [selectedAccount, defaultEmail];
    if (plan.action === "resend" && plan.control) {
      autoResendInFlight = true;
      // Honesty (F-OTP-1): if the page bounced back to the email step, fill the email first —
      // otherwise a programmatic "Send login code" click is blocked by form validation and
      // nothing is actually sent while the pill would claim otherwise.
      const prepared = fillEmailForResend(domain, emailFallbackChain);
      if (!prepared.ok) {
        renderPill("manual_required", {
          reason: "email_unknown",
          domain,
          account: resolveResendEmail(domain, emailFallbackChain)
        });
        recordResendResult(domain, "email_unknown", { markFailureHandled: true });
        autoResendInFlight = false;
        stopListening();
        return { attempted: false, reason: "email_unknown", clicks: 0 };
      }
      const email = prepared.email || resolveResendEmail(domain, emailFallbackChain);
      recordResend(domain, "auto", undefined, prepared.step === "email" ? "email_filled" : "requested");
      runProgrammaticClick(plan.control);
      resendGraceUntil = Date.now() + RACE_RESEND_COOLDOWN_MS;
      activeCode = null;
      renderPill("resend_sent", {
        attempt: plan.resend_count,
        max: plan.resend_limit,
        domain,
        account: email,
        email_filled: prepared.step === "email",
        last_resend_result: prepared.step === "email" ? "email_filled" : "requested"
      });
      startResendConfirmation(domain, plan.resend_count, Date.now());
      stopListening();
      setTimeout(() => {
        autoResendInFlight = false;
        try { startListening(); } catch (e) {}
      }, 1500);
      // One-shot honesty window (no polling): confirm a fresh eligible code or downgrade to
      // manual_required(resend_unconfirmed). Never clicks the resend control again.
      setTimeout(() => {
        try {
          const verdict = evaluateResendConfirmation(domain, detectPageError(), Date.now());
          if (verdict.action === "manual_required") {
            renderPill("manual_required", {
              reason: verdict.reason,
              domain,
              account: resolveResendEmail(domain, emailFallbackChain)
            });
            stopListening();
          }
        } catch (e) {}
      }, RESEND_CONFIRM_WINDOW_MS + 50);
      return { attempted: true, attempt: plan.resend_count, clicks: 1 };
    }
    if (plan.action === "manual_required") {
      const email = resolveDetectedPageEmail(domain) || selectedAccount || "";
      renderPill("manual_required", { reason: plan.reason, domain, account: email });
      stopListening();
      return { attempted: false, reason: plan.reason };
    }
    return { attempted: false, reason: plan.reason };
  }

  function handleCandidate(otp, domain, account, receivedMs) {
    if (!isListening || !candidateStillBound(domain, account)) return;
    if (autoDirectJump && otp.callback_url) {
      activeCode = otp.code;
      window.location.href = otp.callback_url;
      return;
    }
    // A response can race a route transition. Leave the next DOM scan free to
    // query again instead of consuming a code while the field is unmounted.
    if (!acceptCandidate(otp, domain, account, receivedMs, autoSubmit)) {
      stopListening();
      return;
    }
    renderPill("found", {
      code: otp.code, callback_url: otp.callback_url,
      time_remaining_seconds: otp.time_remaining_seconds,
      message_id: otp.message_id, received_at_ms: receivedMs
    });
    stopListening();
  }

  function startListening() {
    if (isListening) return;
    const domain = detectTargetDomain();
    if (isDomainDisabled(domain)) return;
    if (getStorageItem("spark_otp_dismissed_" + domain) === "1") return;
    isListening = true;

    const detectedEmail = resolveDetectedPageEmail(domain);
    const effectiveAccount = detectedEmail || selectedAccount || "";

    const pageErr = detectPageError();
    const authState = getAuthState(domain);

    const raceSinceMs = getRaceGuardSinceMs(domain);
    const raceSource = getRaceGuardSource(domain);
    if (pageErr.hasError) {
      if (Date.now() < resendGraceUntil) {
        // Keep the resend_sent feedback visible while the fresh email is in flight.
      } else {
        const lastBadCode = authState.failedCodes.length > 0 ? authState.failedCodes[authState.failedCodes.length - 1] : (authState.lastSubmittedCode || "");
        renderPill("code_failed", { code: lastBadCode, domain, account: effectiveAccount });
      }
    } else if (raceSource === "login_request" || raceSource === "resend") {
      renderPill("race_guarded", { since_at_ms: raceSinceMs, domain, account: effectiveAccount });
    } else {
      renderPill("watching", { domain, account: effectiveAccount });
    }

    const query = buildApiQuery(domain, effectiveAccount, { strictAccount: Boolean(detectedEmail), allowExpired: false });
    let streamUrl = `http://127.0.0.1:${serverPort}/api/stream?${query}`;

    try {
      if (eventSource) {
        eventSource.close();
      }
      eventSource = openDaemonStream(streamUrl);

      eventSource.addEventListener("otp", (e) => {
        try {
          const data = JSON.parse(e.data);
          if (data && data.code) {
            if (data.is_expired === true) {
              return;
            }
            if (!detectPageError().hasError && activeCode && String(data.code).trim().toUpperCase() === String(activeCode).trim().toUpperCase()) {
              return;
            }
            const receivedMs = data.received_at ? (new Date(data.received_at).getTime() || 0) : 0;
            if (isCodeRejected(data.code, data.message_id, receivedMs, domain)) {
              renderRaceCandidateOutcome(domain, effectiveAccount, {
                code: data.code,
                message_id: data.message_id,
                received_at_ms: receivedMs
              });
              return;
            }
            handleCandidate(data, domain, effectiveAccount, receivedMs);
          }
        } catch (err) {
          console.error("[Spark OTP] Invalid stream event");
        }
      });

      eventSource.onerror = () => {
        if (!pollInterval) {
          pollFallback(domain);
        }
      };
    } catch (err) {
      pollFallback(domain);
    }
    // Also trigger immediate one-shot poll via background service worker proxy (immune to HTTPS -> loopback PNA)
    pollOnce(domain);
  }

  function isLocalPage() {
    const h = (typeof location !== "undefined" && location.hostname) || "";
    return h === "127.0.0.1" || h === "localhost";
  }

  // EventSource-shaped stream relayed by the background service worker (see background.js), so the
  // page never opens a connection to 127.0.0.1 itself. Same surface the caller already uses:
  // addEventListener(type, fn), onerror, close().
  function openDaemonStream(url) {
    const canRelay = typeof chrome !== "undefined" && chrome.runtime && typeof chrome.runtime.connect === "function";
    if (!canRelay) {
      if (isLocalPage() && typeof EventSource === "function") return new EventSource(url);
      throw new Error("spark-otp: no stream relay on this page");
    }
    const listeners = {};
    const stream = {
      onerror: null,
      addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
      close() { closed = true; try { port.disconnect(); } catch (e) {} }
    };
    let closed = false;
    const port = chrome.runtime.connect({ name: "spark-otp-stream" });
    port.onMessage.addListener((msg) => {
      if (closed || !msg) return;
      if (msg.type === "event") (listeners[msg.event] || []).forEach((fn) => fn({ data: msg.data }));
      else if (msg.type === "error" && typeof stream.onerror === "function") stream.onerror(msg);
    });
    port.onDisconnect.addListener(() => {
      void (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.lastError);
      if (!closed && typeof stream.onerror === "function") stream.onerror({ reason: "disconnected" });
    });
    port.postMessage({ url });
    return stream;
  }

  function stopListening() {
    isListening = false;
    if (watchingTimer) {
      clearInterval(watchingTimer);
      watchingTimer = null;
      watchingSeconds = 0;
    }
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
  }

  let isPollingInflight = false;
  function pollFallback(domain) {
    if (pollInterval) return;
    pollInterval = setInterval(async () => {
      if (isPollingInflight) return;
      isPollingInflight = true;
      try {
        const detectedEmail = resolveDetectedPageEmail(domain);
        const effectiveAccount = detectedEmail || selectedAccount || "";
        if (detectedEmail) {
          const badge = document.querySelector("#spark-otp-pill-container .spark-otp-meta-badge");
          if (badge && !badge.textContent.includes(detectedEmail)) {
            badge.textContent = `${domain} · ${detectedEmail}`;
          }
        }
        const query = buildApiQuery(domain, effectiveAccount, { strictAccount: Boolean(detectedEmail), allowExpired: false });
        const apiUrl = `http://127.0.0.1:${serverPort}/api/otp?${query}`;
        const res = await daemonFetchJson(apiUrl);
        if (res.ok && res.data) {
          const data = res.data;
          if (data.success && data.otp && data.otp.code) {
            if (data.otp.is_expired === true) {
              return;
            }
            if (!detectPageError().hasError && activeCode && String(data.otp.code).trim().toUpperCase() === String(activeCode).trim().toUpperCase()) {
              return;
            }
            const receivedMs = data.otp.received_at ? (new Date(data.otp.received_at).getTime() || 0) : 0;
            if (isCodeRejected(data.otp.code, data.otp.message_id, receivedMs, domain)) {
              renderRaceCandidateOutcome(domain, effectiveAccount, {
                code: data.otp.code,
                message_id: data.otp.message_id,
                received_at_ms: receivedMs
              });
              return;
            }
            handleCandidate(data.otp, domain, effectiveAccount, receivedMs);
          }
        }
      } catch (e) {
      } finally {
        isPollingInflight = false;
      }
    }, 2000);
  }

  async function pollOnce(domain, btn) {
    try {
      const d = domain || detectTargetDomain();
      const detectedEmail = resolveDetectedPageEmail(d);
      const effectiveAccount = detectedEmail || selectedAccount || "";
      const query = buildApiQuery(d, effectiveAccount, { strictAccount: Boolean(detectedEmail), allowExpired: false });
      const apiUrl = `http://127.0.0.1:${serverPort}/api/otp?${query}`;
      const res = await daemonFetchJson(apiUrl);
      if (res.ok && res.data) {
        const data = res.data;
        if (data.success && data.otp && data.otp.code) {
          if (data.otp.is_expired === true) {
            if (btn) {
              btn.textContent = t("notFound");
              setTimeout(() => { btn.textContent = t("refresh"); }, 1500);
            }
            return;
          }
          if (!detectPageError().hasError && activeCode && String(data.otp.code).trim().toUpperCase() === String(activeCode).trim().toUpperCase()) {
            if (btn) {
              btn.textContent = t("refresh");
            }
            return;
          }
          const receivedMs = data.otp.received_at ? (new Date(data.otp.received_at).getTime() || 0) : 0;
          if (isCodeRejected(data.otp.code, data.otp.message_id, receivedMs, d)) {
            renderRaceCandidateOutcome(d, effectiveAccount, {
              code: data.otp.code,
              message_id: data.otp.message_id,
              received_at_ms: receivedMs
            });
            if (btn) {
              btn.textContent = t("excludedOldCode");
              setTimeout(() => { btn.textContent = t("refresh"); }, 1500);
            }
            return;
          }
          handleCandidate(data.otp, d, effectiveAccount, receivedMs);
          return;
        }
      }
      if (btn) {
        btn.textContent = t("notFound");
        setTimeout(() => { btn.textContent = t("refresh"); }, 1500);
      }
    } catch (e) {
      if (btn) {
        btn.textContent = t("offline");
        setTimeout(() => { btn.textContent = t("refresh"); }, 1500);
      }
    }
  }

  function checkPage() {
    const domain = detectTargetDomain();
    if (isDomainDisabled(domain)) return;
    if (getStorageItem("spark_otp_dismissed_" + domain) === "1") return;
    // (A) Capture the exact instant of the login request: button click, form submit,
    // email input Enter, and (as a DOM fallback) the email-step -> OTP-step transition.
    // When a manual Resend / Send code click occurs while OTP inputs are already visible,
    // refresh the active SSE stream and pill timestamp immediately.
    installLoginRequestCapture(domain, () => {
      try {
        if (findOtpInputs().length > 0) {
          activeCode = null;
          stopListening();
          startListening();
        }
      } catch (e) {}
    });
    const pageErr = detectPageError();
    let authState = getAuthState(domain);

    if (pageErr.hasError) {
      if (!authState.lastSubmittedCode) {
        const existingInputs = findOtpInputs();
        if (existingInputs.length > 0) {
          const val = existingInputs.map(inp => (inp.value || inp.textContent || "").trim()).join("");
          if (/^[a-zA-Z0-9]{4,10}$/.test(val)) {
            authState.lastSubmittedCode = val;
          }
        }
      }

      if (authState.lastSubmittedCode) {
        // The page reloaded with an error after submitting a code!
        // Immediately register that code as rejected/failed!
        authState = recordCodeFailed(authState.lastSubmittedCode, authState.lastSubmittedMsgId, domain);
      } else if (!authState.lastFailedAt) {
        authState.lastFailedAt = Date.now();
        saveAuthState(authState, domain);
      }
      // (B) A real page rejection with a resend control: re-trigger exactly once
      // per failure, with >=20s cooldown and a hard cap of RACE_RESEND_MAX.
      const resendResult = attemptAutoResend(domain, pageErr);
      if (resendResult && resendResult.attempted) {
        return;
      }
    }

    const otpInputs = findOtpInputs();
    const emailInput = findEmailInput();

    function handleEmailStep(inp) {
      if (!inp || isListening || activeCode) return;
      const domainNow = domain || detectTargetDomain();
      bindEmailStepCapture(inp, domainNow);
      // D1 fail-safe: paint email_ready synchronously. The first paint must never wait on
      // /api/accounts (cold service-worker round-trips measured up to 26s); hydrate the
      // email hint asynchronously instead and only re-render while the pill is still current.
      const knownEmail = knownPreferredEmail(domainNow);
      if (autoEmail && knownEmail && !inp.value) {
        fillEmailAndSubmit(knownEmail);
        return;
      }
      renderPill("email_ready", { email: knownEmail });
      if (knownEmail) return;
      resolvePreferredEmail(domainNow).then((email) => {
        if (!email || isListening || activeCode) return;
        if (findOtpInputs().length > 0) return;
        if (currentPillState !== "email_ready") return;
        const inpNow = findEmailInput();
        if (!inpNow) return;
        if (autoEmail && !inpNow.value) {
          fillEmailAndSubmit(email);
          return;
        }
        if (document.getElementById("spark-otp-pill-container")) {
          renderPill("email_ready", { email });
        }
      }).catch(() => {});
    }

    if (otpInputs.length > 0) {
      startListening();
    } else if (emailInput) {
      handleEmailStep(emailInput);
    }

    // Dynamic SPA monitoring: observe DOM and visibility/class attribute changes for OTP or passwordless email fields
    let sawEmailStep = Boolean(emailInput);
    let mutationTimer = null;
    const isInsidePill = (m) => {
      const node = m && m.target ? (m.target.nodeType === 1 ? m.target : m.target.parentElement) : null;
      return Boolean(node && node.closest && node.closest("#spark-otp-pill-container"));
    };
    const observer = new MutationObserver((mutations) => {
      // Ignore mutations inside our own floating pill
      if (mutations.every(isInsidePill)) {
        return;
      }
      // Throttle (150ms) rather than reset-debounce so continuous animations cannot starve detection
      if (mutationTimer) return;
      mutationTimer = setTimeout(() => {
        mutationTimer = null;
        if (isDomainDisabled(domain) || getStorageItem("spark_otp_dismissed_" + domain) === "1") {
          if (isListening) {
            stopListening();
          }
          renderPill("hidden");
          return;
        }
        const foundOtp = findOtpInputs();
        const emailStepNow = findEmailInput();
        if (emailStepNow) sawEmailStep = true;
        if (foundOtp.length > 0 && sawEmailStep) {
          // Fallback (3): email step switched to OTP step without us seeing the click.
          // Backdate by RACE_STALE_TOLERANCE_MS so fast mail delivery during the API round-trip isn't excluded.
          recordLoginRequest(domain, "step_transition", Date.now() - RACE_STALE_TOLERANCE_MS, { onlyIfUnset: true });
        }
        if (foundOtp.length > 0 && !isListening && !activeCode) {
          startListening();
        } else if (foundOtp.length === 0 && isListening) {
          stopListening();
          const foundEmail = findEmailInput();
          if (foundEmail) {
            handleEmailStep(foundEmail);
          } else {
            renderPill("hidden");
          }
        } else if (foundOtp.length === 0 && !isListening && !activeCode) {
          const foundEmail = findEmailInput();
          if (foundEmail && currentPillState !== "email_ready") {
            handleEmailStep(foundEmail);
          } else if (!foundEmail && currentPillState === "email_ready") {
            renderPill("hidden");
          }
        }
      }, 150);
    });
    if (document.body || document.documentElement) {
      observer.observe(document.body || document.documentElement, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["style", "class", "hidden", "aria-hidden", "inert", "disabled", "readonly", "aria-disabled", "aria-readonly"]
      });
    }
  }

  function init() {
    if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.sync) {
      chrome.storage.sync.get(["serverPort", "autoSubmit", "autoEmail", "defaultEmail", "selectedAccount", "autoDirectJump", "language", "disabledDomains", "emailOnlyMode", "customBlockedTerms"], (res) => {
        if (res.serverPort) serverPort = res.serverPort;
        if (typeof res.autoSubmit !== "undefined") autoSubmit = res.autoSubmit;
        if (typeof res.autoEmail !== "undefined") autoEmail = res.autoEmail;
        if (res.defaultEmail) defaultEmail = res.defaultEmail;
        if (res.selectedAccount) selectedAccount = res.selectedAccount;
        if (typeof res.autoDirectJump !== "undefined") autoDirectJump = res.autoDirectJump;
        if (res.language) currentLang = res.language;
        if (res.disabledDomains && Array.isArray(res.disabledDomains)) disabledDomains = res.disabledDomains;
        setDomDetectionConfig({
          emailOnlyMode: typeof res.emailOnlyMode === "boolean" ? res.emailOnlyMode : true,
          customBlockedTerms: Array.isArray(res.customBlockedTerms) ? res.customBlockedTerms : []
        });
        checkPage();
      });

      chrome.storage.onChanged.addListener((changes, area) => {
        if (area === "sync" || area === "local") {
          let needsRestart = false;
          let policyChanged = false;
          if (changes.disabledDomains) {
            disabledDomains = changes.disabledDomains.newValue || [];
            if (isDomainDisabled(detectTargetDomain())) {
              stopListening();
              renderPill("hidden");
            } else {
              policyChanged = true;
            }
          }
          if (changes.emailOnlyMode) {
            setDomDetectionConfig({ emailOnlyMode: typeof changes.emailOnlyMode.newValue === "boolean" ? changes.emailOnlyMode.newValue : true });
            policyChanged = true;
          }
          if (changes.customBlockedTerms) {
            setDomDetectionConfig({ customBlockedTerms: Array.isArray(changes.customBlockedTerms.newValue) ? changes.customBlockedTerms.newValue : [] });
            policyChanged = true;
          }
          if (changes.language && changes.language.newValue) {
            currentLang = changes.language.newValue;
            needsRestart = true;
          }
          if (changes.serverPort && changes.serverPort.newValue) {
            serverPort = changes.serverPort.newValue;
            needsRestart = true;
          }
          if (changes.selectedAccount) {
            selectedAccount = changes.selectedAccount.newValue || "";
            needsRestart = true;
          }
          if (changes.autoSubmit) autoSubmit = changes.autoSubmit.newValue;
          if (changes.autoEmail) autoEmail = changes.autoEmail.newValue;
          if (changes.defaultEmail) defaultEmail = changes.defaultEmail.newValue;
          if (changes.autoDirectJump) autoDirectJump = changes.autoDirectJump.newValue;

          if (policyChanged && !isDomainDisabled(detectTargetDomain())) {
            const currentOtp = findOtpInputs();
            if (currentOtp.length === 0) {
              stopListening();
              renderPill("hidden");
            } else if (currentOtp.length > 0 && !isListening && !activeCode) {
              startListening();
            }
          }

          if (needsRestart && isListening && !isDomainDisabled(detectTargetDomain())) {
            stopListening();
            startListening();
          }
        }
      });
    } else {
      checkPage();
    }

    if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.onMessage) {
      chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
        if (!msg || typeof msg !== "object") return false;
        if (msg.type === "SPARK_OTP_DIAGNOSE_PAGE") {
          const report = diagnosePageDom();
          const payload = { ok: true, success: true, report, diagnosis: report };
          const isIframe = (typeof window !== "undefined" && window.top && window.self !== window.top);
          if (isIframe) {
            if (report.otp_input_count > 0 || report.email_input_detected || (report.candidates && report.candidates.length > 0)) {
              sendResponse(payload);
            }
            return false;
          }
          if (report.otp_input_count > 0 || report.email_input_detected || (report.candidates && report.candidates.length > 0)) {
            sendResponse(payload);
            return false;
          }
          setTimeout(() => {
            sendResponse(payload);
          }, 45);
          return true;
        }
        if (msg.type === "SPARK_OTP_TEST_SAMPLE") {
          const result = diagnoseSyntheticSample(msg.sample || {});
          sendResponse({ ok: true, success: true, result, diagnosis: result });
          return false;
        }
        if (msg.type === "SPARK_OTP_FILL_CODE") {
          if (msg.code) {
            const filled = fillAndSubmit(String(msg.code), msg.submit !== false);
            sendResponse({ ok: true, success: true, filled });
          } else {
            sendResponse({ ok: false, success: false, filled: false });
          }
          return false;
        }
        return false;
      });
    }

    // Close any live extension stream port before the page enters bfcache and resume on restore
    if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
      window.addEventListener("pagehide", () => {
        stopListening();
      });
      window.addEventListener("pageshow", (evt) => {
        if (evt && evt.persisted) {
          checkPage();
        }
      });
    }

    // Immediate user feedback upon clicking / tabbing into an actual OTP input field
    document.addEventListener("focusin", (e) => {
      if (e.target && (e.target.tagName === "INPUT" || e.target.isContentEditable)) {
        if (!isDisqualifiedInput(e.target)) {
          const otpInputs = findOtpInputs();
          if (otpInputs.includes(e.target)) {
            startListening();
          }
        }
      }
    }, { passive: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

