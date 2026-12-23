/* Cypher front end. Every decision, quote, seal, and metric comes from /api. */
(function () {
  "use strict";

  const app = document.getElementById("app");
  const SVG_NS = "http://www.w3.org/2000/svg";
  const STATUSES = ["accepted", "rejected", "deferred", "unresolved", "superseded"];
  const STATUS_META = {
    accepted: { label: "Accepted", hint: "Agreed, approved, merged, or implemented" },
    rejected: { label: "Rejected", hint: "Considered and declined" },
    deferred: { label: "Deferred", hint: "Explicitly postponed or delayed" },
    unresolved: { label: "Unresolved", hint: "Still open or debated, with no final ruling" },
    superseded: { label: "Superseded", hint: "Replaced or reversed by a later ruling" }
  };
  const ICONS = {
    search: ["M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z", "m21 21-4.35-4.35"],
    left: ["M19 12H5", "m12 19-7-7 7-7"],
    right: ["M5 12h14", "m12 5 7 7-7 7"],
    github: ["M9 19c-4.3 1.5-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"],
    external: ["M15 3h6v6", "M10 14 21 3", "M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"],
    shield: ["M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z", "m9 12 2 2 4-4"],
    check: ["m5 12 4 4L19 6"],
    x: ["M18 6 6 18", "m6 6 12 12"],
    menu: ["M4 7h16", "M4 12h16", "M4 17h16"],
    alert: ["M12 3 2.5 20h19L12 3Z", "M12 9v4", "M12 17h.01"],
    code: ["m8 6-6 6 6 6", "m16 6 6 6-6 6", "m14 4-4 16"],
    users: ["M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2", "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z", "M22 21v-2a4 4 0 0 0-3-3.87", "M16 3.13a4 4 0 0 1 0 7.75"],
    activity: ["M3 12h4l3-8 4 16 3-8h4"],
    radar: ["M12 2v3", "M12 19v3", "M2 12h3", "M19 12h3", "M12 12 18 6", "M12 20a8 8 0 1 0-8-8", "M12 16a4 4 0 1 0-4-4", "m4 4 3 3"],
    layers: ["m12 2 9 5-9 5-9-5 9-5Z", "m3 12 9 5 9-5", "m3 17 9 5 9-5"],
    clock: ["M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z", "M12 6v6l4 2"],
    copy: ["M9 9h11v11H9z", "M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"],
    refresh: ["M3 12a9 9 0 0 1 15-6.7L21 8", "M21 3v5h-5", "M21 12a9 9 0 0 1-15 6.7L3 16", "M3 21v-5h5"],
    play: ["m7 4 13 8-13 8V4Z"],
    file: ["M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Z", "M14 2v6h6", "M8 13h8", "M8 17h5"],
    message: ["M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10Z"],
    pull: ["M6 3v12", "M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z", "M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z", "M18 9v3a4 4 0 0 1-4 4h-2"],
    info: ["M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z", "M12 16v-4", "M12 8h.01"],
    lock: ["M5 11h14v10H5z", "M8 11V7a4 4 0 0 1 8 0v4"],
    eye: ["M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z", "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"],
    eyeOff: ["M17.94 17.94A10.4 10.4 0 0 1 12 19c-6.4 0-10-7-10-7a18.6 18.6 0 0 1 5.06-5.94", "M9.9 4.24A9.6 9.6 0 0 1 12 5c6.4 0 10 7 10 7a18.6 18.6 0 0 1-2.16 3.19", "M14.12 14.12a3 3 0 1 1-4.24-4.24", "M1 1l22 22"],
    zap: ["M13 2 3 14h9l-1 8 10-12h-9l1-8Z"],
    trend: ["m3 17 6-6 4 4 8-8", "M14 7h7v7"],
    work: ["M3 7h18v13H3z", "M8 7V4h8v3"]
  };

  let viewToken = 0;
  let pollTimer = null;
  let configCache = null;
  let analysisCache = null;
  let currentUser = null;

  function appendChildren(node, children) {
    (Array.isArray(children) ? children : [children]).forEach(function (child) {
      if (child === null || child === undefined || child === false) return;
      if (Array.isArray(child)) appendChildren(node, child);
      else node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return node;
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        const value = attrs[key];
        if (value === null || value === undefined || value === false) return;
        if (key === "text") node.textContent = value;
        else if (key === "className") node.className = value;
        else if (key === "style") node.setAttribute("style", value);
        else if (key.slice(0, 2) === "on" && typeof value === "function") node.addEventListener(key.slice(2), value);
        else node.setAttribute(key, value === true ? "" : String(value));
      });
    }
    if (children !== undefined) appendChildren(node, children);
    return node;
  }

  function icon(name, className) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    if (className) svg.setAttribute("class", className);
    (ICONS[name] || []).forEach(function (d) {
      const path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", d);
      svg.appendChild(path);
    });
    return svg;
  }

  function setTitle(text) {
    document.title = text ? text + " · Cypher" : "Cypher · Decision intelligence for open source";
  }

  function isPlaceholder(value) {
    if (value === null || value === undefined) return true;
    const norm = String(value).trim().toLowerCase().replace(/[.!?\u2026]+$/, "").trim();
    if (!norm) return true;
    return ["not found", "n/a", "na", "todo", "tbd", "unknown", "null", "nil", "none", "-", "--", "...", "no reason", "no summary", "reason not found", "option not found", "not available", "not applicable"].indexOf(norm) >= 0;
  }

  function displayText(value, fallback) {
    return isPlaceholder(value) ? fallback : String(value);
  }

  function fmtDate(value) {
    if (!value || value === "not found") return "Date unknown";
    const date = new Date(value);
    if (isNaN(date.getTime())) return String(value);
    return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  }

  function fmtDateTime(value) {
    if (!value || value === "not found") return "Date unknown";
    const date = new Date(value);
    if (isNaN(date.getTime())) return String(value);
    return date.toLocaleDateString("en-GB", {
      day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "UTC"
    }) + " UTC";
  }

  function plural(count, one, many) {
    return count + " " + (count === 1 ? one : (many || one + "s"));
  }

  function shortSha(sha) {
    return sha ? sha.slice(0, 12) + "…" : "not sealed";
  }

  function avatar(login, sizeClass) {
    const text = login && login !== "not found" ? login.charAt(0).toUpperCase() : "?";
    return el("span", { className: "avatar " + (sizeClass || ""), "aria-hidden": "true", text: text });
  }

  async function api(path, options) {
    const opts = Object.assign({}, options || {});
    const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    if (opts.body) headers["Content-Type"] = "application/json";
    opts.headers = headers;
    let response;
    try {
      response = await fetch(path, opts);
    } catch (error) {
      const netError = new Error("Cypher could not reach the local server. Is ./start.sh still running?");
      netError.status = 0;
      throw netError;
    }
    let body = null;
    try { body = await response.json(); } catch (error) { body = null; }
    if (response.status === 401 && path.indexOf("/api/auth/") !== 0) {
      currentUser = null;
      updateAuthSlot();
      const here = window.location.pathname + window.location.search;
      const target = "/login" + (here && here !== "/" ? "?next=" + encodeURIComponent(here) : "");
      window.history.replaceState({}, "", target);
      renderAuth("login", here);
    }
    if (!response.ok) {
      const detail = body && body.detail;
      const message = typeof detail === "string" ? detail : (Array.isArray(detail) && detail[0] && detail[0].msg) || "The request failed.";
      const httpError = new Error(message);
      httpError.status = response.status;
      throw httpError;
    }
    return body;
  }

  function statusPill(status) {
    const key = STATUS_META[status] ? status : "unresolved";
    return el("span", { className: "status-pill status-" + key, text: STATUS_META[key].label });
  }

  function stateBox(title, text, actions) {
    return el("div", { className: "state-box" }, [
      el("h2", { text: title }),
      el("p", { text: text }),
      actions && actions.length ? el("div", { className: "state-actions" }, actions) : null
    ]);
  }

  function button(label, className, onClick, iconName) {
    const node = el("button", { className: "btn " + (className || "btn-primary"), type: "button" }, [
      iconName ? icon(iconName) : null,
      el("span", { text: label })
    ]);
    if (onClick) node.addEventListener("click", onClick);
    return node;
  }

  function linkButton(label, href, className, iconName, attrs) {
    return el("a", Object.assign({
      className: "btn " + (className || "btn-primary"),
      href: href
    }, attrs || {}), [iconName ? icon(iconName) : null, el("span", { text: label })]);
  }

  function loadingBlock(text) {
    return el("div", { className: "panel-state" }, [el("div", { className: "spinner" }), el("p", { text: text || "Loading…" })]);
  }

  function skeletonCards(count) {
    return el("div", { className: "skeleton-list", "aria-label": "Loading" },
      Array.from({ length: count }).map(function () { return el("div", { className: "skeleton-card" }); }));
  }

  function threadLabel(kind, number) {
    return (kind === "pull_request" ? "PR" : "Issue") + " #" + number;
  }

  function sectionHead(kicker, title, action) {
    return el("div", { className: "section-head" }, [
      el("div", null, [el("span", { className: "kicker", text: kicker }), el("h2", { text: title })]),
      action || null
    ]);
  }

  function navigate(url) {
    window.history.pushState({}, "", url);
    route();
    window.scrollTo(0, 0);
  }

  function clearPolling() {
    if (pollTimer) window.clearTimeout(pollTimer);
    pollTimer = null;
  }

  /* ------------------------------ Accounts ------------------------------ */

  function safeNext(next) {
    if (!next || next.charAt(0) !== "/" || next.charAt(1) === "/") return "/";
    if (next.indexOf("/login") === 0 || next.indexOf("/signup") === 0) return "/";
    return next;
  }

  function logoutUser() {
    api("/api/auth/logout", { method: "POST" }).catch(function () { /* session is cleared locally */ }).then(function () {
      currentUser = null;
      updateAuthSlot();
      closeMobileMenu();
      navigate("/login");
    });
  }

  function updateMobileAuth() {
    const box = document.getElementById("mobile-auth");
    if (!box) return;
    if (currentUser) {
      const logout = el("button", { className: "btn btn-ghost-light btn-block", type: "button" }, [
        icon("lock"), el("span", { text: "Log out" })
      ]);
      logout.addEventListener("click", logoutUser);
      box.replaceChildren(
        el("span", { className: "mobile-menu-email", text: currentUser.email }),
        logout
      );
    } else {
      box.replaceChildren(
        el("a", { className: "btn btn-ghost-light btn-block", href: "/login", "data-link": true, text: "Log in" }),
        el("a", { className: "btn btn-light btn-block", href: "/signup", "data-link": true, text: "Sign up" })
      );
    }
  }

  function updateAuthSlot() {
    updateMobileAuth();
    const slot = document.getElementById("auth-slot");
    if (!slot) return;
    if (currentUser) {
      const logout = el("button", { className: "top-link top-logout", type: "button", text: "Log out" });
      logout.addEventListener("click", logoutUser);
      slot.replaceChildren(
        el("span", { className: "auth-email", title: currentUser.email, text: currentUser.email }),
        logout
      );
    } else {
      slot.replaceChildren(
        el("a", { className: "top-link", href: "/login", "data-link": true, text: "Log in" }),
        el("a", { className: "btn btn-small btn-light auth-signup", href: "/signup", "data-link": true, text: "Sign up" })
      );
    }
  }

  function openMobileMenu() {
    const menu = document.getElementById("mobile-menu");
    const toggle = document.getElementById("menu-toggle");
    if (!menu) return;
    menu.hidden = false;
    menu.classList.add("is-open");
    document.body.classList.add("menu-open");
    if (toggle) toggle.setAttribute("aria-expanded", "true");
  }

  function closeMobileMenu() {
    const menu = document.getElementById("mobile-menu");
    const toggle = document.getElementById("menu-toggle");
    if (!menu) return;
    menu.classList.remove("is-open");
    menu.hidden = true;
    document.body.classList.remove("menu-open");
    if (toggle) toggle.setAttribute("aria-expanded", "false");
  }

  function setupMobileMenu() {
    const toggle = document.getElementById("menu-toggle");
    const close = document.getElementById("menu-close");
    const menu = document.getElementById("mobile-menu");
    if (!toggle || !menu) return;
    toggle.replaceChildren(icon("menu"));
    if (close) {
      close.replaceChildren(icon("x"));
      close.addEventListener("click", closeMobileMenu);
    }
    toggle.addEventListener("click", function () {
      if (menu.hidden) openMobileMenu(); else closeMobileMenu();
    });
    menu.addEventListener("click", function (event) {
      if (event.target.closest("a")) closeMobileMenu();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeMobileMenu();
    });
  }

  function passwordField(opts) {
    const input = el("input", {
      id: opts.id, name: opts.name, type: "password",
      autocomplete: opts.autocomplete,
      placeholder: opts.placeholder, required: true, "aria-label": opts.label
    });
    const toggle = el("button", {
      className: "password-toggle", type: "button", "aria-label": "Show password", "aria-pressed": "false", title: "Show password"
    }, [icon("eye")]);
    toggle.addEventListener("click", function () {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      toggle.replaceChildren(icon(show ? "eyeOff" : "eye"));
      toggle.setAttribute("aria-label", show ? "Hide password" : "Show password");
      toggle.setAttribute("aria-pressed", show ? "true" : "false");
      toggle.title = show ? "Hide password" : "Show password";
      input.focus();
    });
    return {
      input: input,
      field: el("div", { className: "field" }, [
        el("label", { className: "field-label", for: opts.id, text: opts.label }),
        el("div", { className: "password-wrap" }, [input, toggle])
      ])
    };
  }

  function rememberRow() {
    const box = el("input", { id: "auth-remember", name: "remember", type: "checkbox", checked: true });
    const row = el("label", { className: "remember-row", for: "auth-remember" }, [
      box, el("span", { text: "Keep me signed in on this device" })
    ]);
    return { input: box, row: row };
  }

  function authShell(card) {
    const aside = el("aside", { className: "auth-aside" }, [
      el("p", { className: "auth-eyebrow", text: "Evidence ledger for open source" }),
      el("p", { className: "auth-statement", text: "Every ruling keeps its exact quote, its thread, and its sealed hash" }),
      el("figure", { className: "auth-quote" }, [
        el("blockquote", { text: "Given that the AST is a public interface, I would advise to implement this before beta freeze of 3.10 to avoid making this a breaking change in the future for linters and the like" }),
        el("figcaption", null, [
          el("span", { className: "quote-verified" }, [icon("check"), "Quote verified"]),
          el("span", { className: "quote-sep", text: "·" }),
          el("span", { text: "pablogsal · python/cpython #88058" })
        ])
      ])
    ]);
    app.replaceChildren(el("section", { className: "auth-page" }, [
      el("div", { className: "wrap auth-wrap" }, [aside, card])
    ]));
    window.scrollTo(0, 0);
  }

  function renderAuth(mode, next) {
    viewToken += 1;
    clearPolling();
    analysisCache = null;
    const signupMode = mode === "signup";
    setTitle(signupMode ? "Sign up" : "Log in");

    const emailInput = el("input", {
      id: "auth-email", name: "email", type: "email", autocomplete: "email", inputmode: "email",
      placeholder: "you@example.com", required: true, "aria-label": "Email address"
    });
    const passwordBox = passwordField({
      id: "auth-password", name: "password",
      autocomplete: signupMode ? "new-password" : "current-password",
      placeholder: signupMode ? "At least 8 characters" : "Your password", label: "Password"
    });
    const passwordInput = passwordBox.input;
    const remember = rememberRow();
    const errorBox = el("div", { className: "form-error", id: "auth-error", role: "alert", hidden: true });
    const submit = el("button", { className: "btn btn-primary btn-analyze", type: "submit" }, [
      el("span", { text: signupMode ? "Create account" : "Log in" })
    ]);

    const keepNext = next && next !== "/" && next.charAt(0) === "/" && next.charAt(1) !== "/";
    const forgotHref = "/forgot" + (keepNext ? "?next=" + encodeURIComponent(next) : "");

    const form = el("form", { className: "auth-form", id: "auth-form", novalidate: true }, [
      el("div", { className: "field" }, [
        el("label", { className: "field-label", for: "auth-email", text: "Email" }), emailInput
      ]),
      passwordBox.field,
      signupMode ? null : el("p", { className: "auth-forgot" }, [
        el("a", { href: forgotHref, "data-link": true, text: "Forgot password?" })
      ]),
      remember.row,
      errorBox,
      el("div", { className: "analyze-foot" }, [
        submit,
        signupMode
          ? el("p", { className: "micro-note", text: "Use a valid email and a password of at least 8 characters." })
          : el("p", { className: "micro-note", text: "Sign in with the email and password you used at sign-up." })
      ])
    ]);

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      errorBox.hidden = true;
      const email = emailInput.value.trim();
      const password = passwordInput.value;
      if (!email || email.indexOf("@") < 1 || email.indexOf(".") < 0) {
        errorBox.textContent = "Enter a valid email address.";
        errorBox.hidden = false;
        emailInput.focus();
        return;
      }
      if (!password) {
        errorBox.textContent = "Enter your password.";
        errorBox.hidden = false;
        passwordInput.focus();
        return;
      }
      if (signupMode && password.length < 8) {
        errorBox.textContent = "The password must be at least 8 characters.";
        errorBox.hidden = false;
        passwordInput.focus();
        return;
      }
      submit.disabled = true;
      submit.replaceChildren(el("span", { text: signupMode ? "Creating account…" : "Logging in…" }));
      try {
        const result = await api(signupMode ? "/api/auth/signup" : "/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email: email, password: password, remember: remember.input.checked })
        });
        currentUser = result.user;
        updateAuthSlot();
        navigate(safeNext(next));
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
        submit.disabled = false;
        submit.replaceChildren(el("span", { text: signupMode ? "Create account" : "Log in" }));
        passwordInput.focus();
      }
    });

    const switchHref = (signupMode ? "/login" : "/signup") + (keepNext ? "?next=" + encodeURIComponent(next) : "");
    const card = el("div", { className: "auth-card" }, [
      el("span", { className: "card-step", text: "Cypher account" }),
      el("h1", { text: signupMode ? "Create an account" : "Log in" }),
      el("p", { className: "auth-lede", text: signupMode
        ? "Use your email to save analyses and return to them later."
        : "Enter your email and password to open your workspace." }),
      form,
      el("p", { className: "auth-switch" }, [
        signupMode ? "Already have an account? " : "New to Cypher? ",
        el("a", { href: switchHref, "data-link": true, text: signupMode ? "Log in" : "Create an account" })
      ])
    ]);

    authShell(card);
    window.setTimeout(function () { if (emailInput.isConnected) emailInput.focus(); }, 40);
  }

  function renderForgot(next) {
    viewToken += 1;
    clearPolling();
    analysisCache = null;
    setTitle("Forgot password");

    const keepNext = next && next !== "/" && next.charAt(0) === "/" && next.charAt(1) !== "/";
    const loginHref = "/login" + (keepNext ? "?next=" + encodeURIComponent(next) : "");
    const card = el("div", { className: "auth-card" });

    function showStepOne(errorText) {
      const emailInput = el("input", {
        id: "forgot-email", name: "email", type: "email", autocomplete: "email", inputmode: "email",
        placeholder: "you@example.com", required: true, "aria-label": "Email address"
      });
      const errorBox = el("div", { className: "form-error", role: "alert", hidden: true });
      const submit = el("button", { className: "btn btn-primary btn-analyze", type: "submit" }, [
        el("span", { text: "Send reset code" })
      ]);
      const form = el("form", { className: "auth-form", novalidate: true }, [
        el("div", { className: "field" }, [
          el("label", { className: "field-label", for: "forgot-email", text: "Email" }), emailInput
        ]),
        errorBox,
        el("div", { className: "analyze-foot" }, [
          submit,
          el("p", { className: "micro-note", text: "Enter the email you used at sign-up. We send a 6-digit code." })
        ])
      ]);
      if (errorText) { errorBox.textContent = errorText; errorBox.hidden = false; }
      form.addEventListener("submit", async function (event) {
        event.preventDefault();
        errorBox.hidden = true;
        const email = emailInput.value.trim();
        if (!email || email.indexOf("@") < 1 || email.indexOf(".") < 0) {
          errorBox.textContent = "Enter a valid email address.";
          errorBox.hidden = false;
          emailInput.focus();
          return;
        }
        submit.disabled = true;
        submit.replaceChildren(el("span", { text: "Sending…" }));
        try {
          const result = await api("/api/auth/forgot", { method: "POST", body: JSON.stringify({ email: email }) });
          const canReset = result.sent || result.dev_code || result.email_configured;
          if (canReset) showStepTwo(email, result);
          else showStepOne(result.message || "Password reset email is not set up on this server yet.");
        } catch (error) {
          errorBox.textContent = error.message;
          errorBox.hidden = false;
          submit.disabled = false;
          submit.replaceChildren(el("span", { text: "Send reset code" }));
        }
      });
      card.replaceChildren(
        el("span", { className: "card-step", text: "Password reset" }),
        el("h1", { text: "Forgot your password" }),
        el("p", { className: "auth-lede", text: "Enter your email and we send a 6-digit code to reset your password." }),
        form,
        el("p", { className: "auth-switch" }, [
          "Remembered it? ",
          el("a", { href: loginHref, "data-link": true, text: "Back to log in" })
        ])
      );
      window.setTimeout(function () { if (emailInput.isConnected) emailInput.focus(); }, 40);
    }

    function showStepTwo(email, info) {
      const noticeBox = el("div", { className: "form-note", role: "status", text: info.message || "" });
      const codeInput = el("input", {
        id: "reset-code", name: "code", type: "text", inputmode: "numeric", autocomplete: "one-time-code",
        maxlength: "6", placeholder: "6-digit code", required: true, "aria-label": "Reset code"
      });
      if (info.dev_code) codeInput.value = info.dev_code;
      const newPass = passwordField({
        id: "reset-password", name: "password", autocomplete: "new-password",
        placeholder: "At least 8 characters", label: "New password"
      });
      const confirmPass = passwordField({
        id: "reset-password-confirm", name: "password-confirm", autocomplete: "new-password",
        placeholder: "Type it again", label: "Confirm new password"
      });
      const errorBox = el("div", { className: "form-error", role: "alert", hidden: true });
      const submit = el("button", { className: "btn btn-primary btn-analyze", type: "submit" }, [
        el("span", { text: "Reset password" })
      ]);
      const form = el("form", { className: "auth-form", novalidate: true }, [
        noticeBox,
        el("div", { className: "field" }, [
          el("label", { className: "field-label", for: "reset-code", text: "Reset code" }), codeInput
        ]),
        newPass.field,
        confirmPass.field,
        errorBox,
        el("div", { className: "analyze-foot" }, [
          submit,
          el("p", { className: "micro-note", text: "After the reset, you are signed in with the new password." })
        ])
      ]);
      form.addEventListener("submit", async function (event) {
        event.preventDefault();
        errorBox.hidden = true;
        const code = codeInput.value.trim();
        const password = newPass.input.value;
        if (!code) {
          errorBox.textContent = "Enter the reset code.";
          errorBox.hidden = false;
          codeInput.focus();
          return;
        }
        if (password.length < 8) {
          errorBox.textContent = "The password must be at least 8 characters.";
          errorBox.hidden = false;
          newPass.input.focus();
          return;
        }
        if (password !== confirmPass.input.value) {
          errorBox.textContent = "The two passwords do not match.";
          errorBox.hidden = false;
          confirmPass.input.focus();
          return;
        }
        submit.disabled = true;
        submit.replaceChildren(el("span", { text: "Resetting…" }));
        try {
          const result = await api("/api/auth/reset", {
            method: "POST",
            body: JSON.stringify({ email: email, code: code, password: password })
          });
          currentUser = result.user;
          updateAuthSlot();
          navigate(safeNext(next));
        } catch (error) {
          errorBox.textContent = error.message;
          errorBox.hidden = false;
          submit.disabled = false;
          submit.replaceChildren(el("span", { text: "Reset password" }));
          codeInput.focus();
        }
      });
      const againLink = el("a", { href: "#", text: "Send it again" });
      againLink.addEventListener("click", function (event) { event.preventDefault(); showStepOne(); });
      card.replaceChildren(
        el("span", { className: "card-step", text: "Password reset" }),
        el("h1", { text: "Choose a new password" }),
        el("p", { className: "auth-lede", text: "Enter the code for " + email + " and pick a new password." }),
        form,
        el("p", { className: "auth-switch" }, ["Need a new code? ", againLink]),
        el("p", { className: "auth-switch" }, [
          el("a", { href: loginHref, "data-link": true, text: "Back to log in" })
        ])
      );
      window.setTimeout(function () { if (codeInput.isConnected && !codeInput.value) codeInput.focus(); }, 40);
    }

    authShell(card);
    showStepOne();
  }

  /* ------------------------------ Home ------------------------------ */

  // EDIT SPLASH TAGLINE: change the text shown under the Cypher wordmark.
  const SPLASH_TAGLINE = "Evidence, sealed";
  const SPLASH_STORAGE_KEY = "cypher_splash_seen";
  const SPLASH_HOLD_MS = 1900;
  const SPLASH_FADE_MS = 380;
  // The splash clones the navbar logo from index.html (.brand-mark).
  const SPLASH_LOGO_SELECTOR = ".topbar .brand-mark";

  function buildSplash() {
    const source = document.querySelector(SPLASH_LOGO_SELECTOR);
    const logo = source ? source.cloneNode(true) : el("span", { className: "brand-mark", "aria-hidden": "true" }, [icon("shield")]);
    logo.setAttribute("aria-hidden", "true");
    return el("div", {
      className: "splash",
      id: "cypher-splash",
      role: "status",
      "aria-label": "Cypher intro. Click or press any key to skip."
    }, [
      el("div", { className: "splash-inner" }, [
        el("span", { className: "splash-logo" }, [logo]),
        el("div", { className: "splash-word", text: "Cypher" }),
        el("p", { className: "splash-tagline", text: SPLASH_TAGLINE })
      ])
    ]);
  }

  function showSplashIfNeeded() {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    try {
      if (window.sessionStorage.getItem(SPLASH_STORAGE_KEY) === "1") return;
      window.sessionStorage.setItem(SPLASH_STORAGE_KEY, "1");
    } catch (error) {
      // Storage can be blocked. The intro still runs once for this page load.
    }
    const overlay = buildSplash();
    document.body.appendChild(overlay);
    document.documentElement.classList.add("splash-open");
    let removed = false;
    let timer = null;

    function removeNow() {
      if (removed) return;
      removed = true;
      window.clearTimeout(timer);
      overlay.removeEventListener("click", onSkip);
      document.removeEventListener("keydown", onSkip, true);
      document.documentElement.classList.remove("splash-open");
      if (overlay.parentNode) overlay.remove();
    }

    function finish() {
      if (removed) return;
      overlay.classList.add("is-leaving");
      timer = window.setTimeout(removeNow, SPLASH_FADE_MS);
    }

    function onSkip() {
      removeNow();
    }

    overlay.addEventListener("click", onSkip);
    document.addEventListener("keydown", onSkip, true);
    timer = window.setTimeout(finish, SPLASH_HOLD_MS);
  }

  const FEATURES = [
    { icon: "work", title: "Evidence Ledger", text: "Every decision stores an exact quote and an original GitHub link. Quotes are checked against the real comment before they pass." },
    { icon: "layers", title: "Decision State Tracker", text: "Each ruling is marked Accepted, Rejected, Deferred, Unresolved, or Superseded, with a visible thread-state signal." },
    { icon: "lock", title: "Blind Decision Recovery", text: "The local model sees only discussion text. No PEP, design document, or answer key is in the prompt." },
    { icon: "radar", title: "Rejected-idea radar", text: "Paste a new proposal or a PR number. Cypher compares it with rejected ideas and explains why they lost, with evidence." },
    { icon: "code", title: "Code Anchors", text: "Decisions from pull requests link to a real changed file and line, taken from the GitHub patch." },
    { icon: "trend", title: "Lifecycle Watch", text: "See what was adjusted later, what was undone, and which new ruling replaced an earlier one." }
  ];

  function renderHome() {
    viewToken += 1;
    clearPolling();
    analysisCache = null;
    setTitle("");

    const repoInput = el("input", {
      id: "repo-url", name: "repo_url", type: "url", inputmode: "url", autocomplete: "url", spellcheck: "false",
      placeholder: "https://github.com/python/cpython", required: true, "aria-label": "GitHub repository URL"
    });
    repoInput.setAttribute("value", "");
    const topicInput = el("input", { id: "topic", name: "topic", type: "text", maxlength: "120", placeholder: "e.g. match statement, API design, caching", "aria-label": "Topic (optional)" });
    const fromInput = el("input", { id: "date-from", name: "date_from", type: "date", "aria-label": "Start date (optional)" });
    const toInput = el("input", { id: "date-to", name: "date_to", type: "date", "aria-label": "End date (optional)" });
    const threadsSelect = el("select", { id: "max-threads", name: "max_threads", "aria-label": "Threads to read" }, [
      el("option", { value: "3", text: "3 threads — fastest" }),
      el("option", { value: "4", text: "4 threads — balanced", selected: true }),
      el("option", { value: "5", text: "5 threads" }),
      el("option", { value: "6", text: "6 threads — slowest" })
    ]);
    const submitButton = el("button", { className: "btn btn-primary btn-analyze", type: "submit" }, [
      el("span", { text: "Analyze repository" })
    ]);
    const formError = el("div", { className: "form-error", id: "analyze-error", role: "alert", hidden: true });

    const form = el("form", { className: "analyze-card", id: "analyze-form", novalidate: true }, [
      el("div", { className: "analyze-head" }, [
        el("span", { className: "card-step", text: "Start an analysis" }),
        el("h2", { text: "Which repository should Cypher read?" })
      ]),
      el("label", { className: "field-label", for: "repo-url", text: "Public GitHub repository" }),
      el("div", { className: "input-with-icon" }, [icon("github"), repoInput]),
      el("div", { className: "field-grid" }, [
        el("div", { className: "field field-wide" }, [
          el("label", { className: "field-label", for: "topic", text: "Topic or phrase (optional)" }), topicInput
        ]),
        el("div", { className: "field field-narrow" }, [
          el("label", { className: "field-label", for: "max-threads", text: "Threads to read" }), threadsSelect
        ])
      ]),
      el("div", { className: "field-grid two" }, [
        el("div", { className: "field" }, [el("label", { className: "field-label", for: "date-from", text: "From date (optional)" }), fromInput]),
        el("div", { className: "field" }, [el("label", { className: "field-label", for: "date-to", text: "To date (optional)" }), toInput])
      ]),
      formError,
      el("div", { className: "analyze-foot" }, [
        submitButton,
        el("p", { className: "micro-note", id: "config-note", text: "Checking local Ollama model…" })
      ])
    ]);

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      formError.hidden = true;
      const repoUrl = repoInput.value.trim();
      if (!repoUrl) {
        formError.textContent = "Paste a public GitHub repository URL first.";
        formError.hidden = false;
        repoInput.focus();
        return;
      }
      if (fromInput.value && toInput.value && fromInput.value > toInput.value) {
        formError.textContent = "The start date must be before or equal to the end date.";
        formError.hidden = false;
        return;
      }
      submitButton.disabled = true;
      submitButton.replaceChildren(el("span", { text: "Starting analysis…" }));
      try {
        const result = await api("/api/analyze", {
          method: "POST",
          body: JSON.stringify({
            repo_url: repoUrl,
            topic: topicInput.value.trim(),
            date_from: fromInput.value || null,
            date_to: toInput.value || null,
            max_threads: Number(threadsSelect.value)
          })
        });
        navigate("/a/" + encodeURIComponent(result.id));
      } catch (error) {
        formError.textContent = error.message;
        formError.hidden = false;
        submitButton.disabled = false;
        submitButton.replaceChildren(el("span", { text: "Analyze repository" }));
      }
    });

    const recordPreview = el("figure", { className: "record-preview", "aria-label": "Example decision record from the bundled demo analysis" }, [
      el("div", { className: "record-head" }, [
        el("span", { className: "record-repo" }, [icon("github"), "python/cpython"]),
        el("span", { className: "record-ref", text: "Issue #88058" }),
        el("span", { className: "record-note", text: "Example record" })
      ]),
      el("div", { className: "record-status" }, [
        statusPill("accepted"),
        el("span", { className: "record-date", text: "20 Apr 2021" })
      ]),
      el("h2", { className: "record-title", text: "Match patterns get their own explicit AST nodes" }),
      el("blockquote", { className: "record-quote" }, [
        el("p", { text: "Given that the AST is a public interface, I would advise to implement this before beta freeze of 3.10 to avoid making this a breaking change in the future for linters and the like" })
      ]),
      el("figcaption", { className: "record-meta" }, [
        avatar("pablogsal"),
        el("strong", { text: "pablogsal" }),
        el("span", { className: "quote-sep", text: "·" }),
        el("span", { className: "quote-verified" }, [icon("check"), "Quote verified"])
      ]),
      el("div", { className: "record-foot" }, [
        el("span", { className: "record-seal" }, [icon("shield"), el("span", { text: "Sealed" }), el("code", { text: "940bc95ada76" })]),
        el("a", { className: "record-link", href: "https://github.com/python/cpython/issues/88058", target: "_blank", rel: "noopener noreferrer" }, ["Open thread on GitHub ", icon("external")])
      ])
    ]);

    const heroCta = el("button", { className: "btn btn-primary hero-cta", type: "button" }, [
      el("span", { text: "Analyze a repository" })
    ]);
    heroCta.addEventListener("click", function () {
      const target = document.getElementById("analyze");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    const hero = el("section", { className: "home-hero", "aria-label": "Cypher overview" }, [
      el("div", { className: "wrap hero-grid" }, [
        el("div", { className: "hero-copy" }, [
          el("p", { className: "hero-eyebrow", text: "Decision record for open source" }),
          el("h1", { className: "hero-title", text: "See how the project decided" }),
          el("p", { className: "hero-sub", text: "Cypher reads public GitHub threads with a local model. Each ruling keeps its exact quote, thread link, and sealed hash." }),
          el("div", { className: "hero-actions" }, [
            heroCta,
            linkButton("Open the demo", "/a/cpython-match", "btn-secondary", null, { "data-link": true })
          ])
        ]),
        recordPreview
      ])
    ]);

    const analyzeSection = el("section", { className: "analyze-section", id: "analyze" }, [form]);

    const featureGrid = el("div", { className: "feature-grid" }, FEATURES.map(function (feature) {
      return el("article", { className: "feature-card" }, [
        el("span", { className: "feature-icon" }, [icon(feature.icon)]),
        el("h3", { text: feature.title }),
        el("p", { text: feature.text })
      ]);
    }));

    const demo = el("section", { className: "demo-banner" }, [
      el("div", { className: "demo-copy" }, [
        el("span", { className: "kicker", text: "Bundled demo" }),
        el("h2", { text: "Explore the python/cpython match-statement analysis" }),
        el("p", { text: "7 real threads, 168 comments, 11 reviewed decisions, 4 code anchors, and a sealed blind-run record. It runs fully offline." })
      ]),
      linkButton("Open the demo", "/a/cpython-match", "btn-light", "right", { "data-link": true })
    ]);

    const recentBox = el("div", { className: "recent-list", id: "recent-list" }, [el("p", { className: "muted", text: "Loading recent analyses…" })]);
    const how = el("section", { className: "how-grid", id: "how" }, [
      el("div", null, [
        el("span", { className: "kicker", text: "How a run works" }),
        el("h2", { text: "From public threads to sealed decisions" }),
        el("p", { className: "section-lede", text: "Cypher fetches public issues, pull requests, comments, and PR patches through the read-only GitHub API. A local Ollama model reads only the discussion text. Every proposed quote must pass the evidence gate before it is stored." })
      ]),
      el("ol", { className: "steps" }, [
        ["01", "Collect", "Read-only GitHub fetch for the topic and date range."],
        ["02", "Recover blind", "Local Gemma reads threads without any PEP or answer key."],
        ["03", "Verify evidence", "Quote, link, author, and state checks build a confidence score."],
        ["04", "Seal & replay", "A canonical record is hashed with SHA-256 and UTC time. The saved input can be replayed."]
      ].map(function (row) {
        return el("li", null, [el("span", { text: row[0] }), el("strong", { text: row[1] }), el("p", { text: row[2] })]);
      }))
    ]);

    app.replaceChildren(
      hero,
      el("div", { className: "wrap home-body" }, [
        analyzeSection,
        el("section", { className: "features-section" }, [
          sectionHead("Core capabilities", "Read a project’s memory, not just its code"),
          featureGrid
        ]),
        demo,
        el("section", { className: "recent-section" }, [
          sectionHead("Recent analyses", "Pick up where you left off", linkButton("Analyze a repo", "/", "btn-ghost", "zap")),
          recentBox
        ]),
        how
      ])
    );

    api("/api/config").then(function (config) {
      configCache = config;
      const note = document.getElementById("config-note");
      if (!note) return;
      if (config.ollama_ready) {
        note.textContent = "Local " + config.ollama_model + " is ready. Public repos only. Read-only GitHub access.";
        note.className = "micro-note ok";
      } else {
        note.textContent = "Local model " + config.ollama_model + " is not ready. Demo still works. For live runs: ollama pull " + config.ollama_model;
        note.className = "micro-note warn";
      }
    }).catch(function () {
      const note = document.getElementById("config-note");
      if (note) note.textContent = "Cypher could not read the local model status. The demo still works.";
    });

    api("/api/analyses").then(function (data) {
      if (!recentBox.isConnected) return;
      const rows = data.analyses || [];
      if (!rows.length) {
        recentBox.replaceChildren(el("p", { className: "muted", text: "No analyses yet. Run the demo or paste a repository above." }));
        return;
      }
      recentBox.replaceChildren.apply(recentBox, rows.map(function (item) {
        return el("a", { className: "recent-row", href: "/a/" + encodeURIComponent(item.id), "data-link": true }, [
          el("span", { className: "recent-repo", text: item.repo }),
          el("span", { className: "recent-topic", text: item.topic ? "“" + item.topic + "”" : "Most discussed threads" }),
          el("span", { className: "recent-meta" }, [
            el("span", { className: "tiny-pill", text: plural(item.decision_count, "decision") }),
            el("span", { text: fmtDate(item.created_at) }),
            icon("right")
          ])
        ]);
      }));
    }).catch(function () {
      if (recentBox.isConnected) recentBox.replaceChildren(el("p", { className: "muted", text: "Recent analyses could not load." }));
    });
  }

  /* ------------------------------ Dashboard shell ------------------------------ */

  async function renderAnalysis(analysisId) {
    const token = ++viewToken;
    clearPolling();
    analysisCache = null;
    setTitle("Loading analysis");
    app.replaceChildren(el("div", { className: "wrap dash-shell" }, [
      el("div", { className: "skeleton-card", style: "height: 220px" }),
      el("div", { className: "skeleton-card", style: "height: 86px; margin-top: 18px" }),
      skeletonCards(2)
    ]));
    let analysis;
    try {
      analysis = await api("/api/analyses/" + encodeURIComponent(analysisId));
    } catch (error) {
      if (token !== viewToken) return;
      setTitle("Analysis not found");
      app.replaceChildren(el("div", { className: "wrap page-pad" }, [
        stateBox("Analysis not found", error.status === 404 ? "This run is not in the local Cypher database. It may have been removed." : error.message, [
          linkButton("Analyze a repository", "/", "btn-primary", "zap", { "data-link": true }),
          linkButton("Open the cpython demo", "/a/cpython-match", "btn-secondary", "right", { "data-link": true })
        ])
      ]));
      return;
    }
    if (token !== viewToken) return;
    if (analysis.status !== "complete") {
      renderJob(analysis, token);
      return;
    }
    analysisCache = analysis;
    const params = new URLSearchParams(window.location.search);
    const requested = params.get("tab") || "overview";
    const tab = ["overview", "decisions", "radar", "contributors", "activity"].indexOf(requested) >= 0 ? requested : "overview";
    setTitle(analysis.repo + " · " + tab.charAt(0).toUpperCase() + tab.slice(1));
    const hero = buildRepoHero(analysis, tab);
    const content = el("div", { className: "wrap tab-content", id: "tab-content" }, [loadingBlock()]);
    app.replaceChildren(hero, content);
    if (tab === "overview") renderOverview(content, analysis);
    else if (tab === "decisions") renderDecisionsTab(content, analysis, params);
    else if (tab === "radar") renderRadarTab(content, analysis);
    else if (tab === "contributors") renderContributorsTab(content, analysis);
    else renderActivityTab(content, analysis);
  }

  function renderJob(analysis, token) {
    setTitle("Analyzing " + analysis.repo);
    const bar = el("div", { className: "progress-fill", id: "job-progress", style: "width: " + Math.max(4, analysis.progress || 0) + "%" });
    const stage = el("p", { className: "job-stage", id: "job-stage", text: analysis.stage || "Queued" });
    const percent = el("span", { className: "job-percent", id: "job-percent", text: (analysis.progress || 0) + "%" });
    const note = el("p", { className: "job-note", id: "job-note", text: "This runs on this machine with local Ollama. Keep this tab open while Cypher reads the threads." });
    const errorBox = el("div", { className: "job-error", id: "job-error", hidden: true });
    const card = el("div", { className: "job-card" }, [
      el("div", { className: "job-top" }, [
        el("div", null, [
          el("span", { className: "kicker light", text: "Blind local analysis" }),
          el("h1", { text: analysis.repo })
        ]),
        el("div", { className: "job-spinner" }, [el("div", { className: "spinner light" })])
      ]),
      el("p", { className: "job-topic", text: analysis.topic ? "Topic: “" + analysis.topic + "”" : "Topic: most discussed threads" }),
      el("div", { className: "progress-row" }, [el("div", { className: "progress-track" }, [bar]), percent]),
      stage, note, errorBox,
      el("div", { className: "job-actions", id: "job-actions" }, [
        linkButton("Back to home", "/", "btn-ghost-light", "left", { "data-link": true })
      ])
    ]);
    app.replaceChildren(el("div", { className: "job-screen" }, [el("div", { className: "wrap" }, [card])]));

    async function poll() {
      if (token !== viewToken) return;
      try {
        const status = await api("/api/analyses/" + encodeURIComponent(analysis.id) + "/status");
        if (token !== viewToken) return;
        if (status.status === "complete") {
          renderAnalysis(analysis.id);
          return;
        }
        if (status.status === "failed") {
          document.querySelector(".job-spinner") && document.querySelector(".job-spinner").remove();
          bar.style.width = "100%";
          bar.classList.add("failed");
          percent.textContent = "Stopped";
          stage.textContent = status.stage || "Stopped";
          note.hidden = true;
          errorBox.hidden = false;
          errorBox.replaceChildren(el("strong", { text: "This run did not finish." }), el("p", { text: status.error || "The analysis failed." }));
          const actions = document.getElementById("job-actions");
          if (actions) {
            actions.replaceChildren(
              linkButton("Try another repo", "/", "btn-light", "zap", { "data-link": true }),
              linkButton("Open the cpython demo", "/a/cpython-match", "btn-ghost-light", "right", { "data-link": true })
            );
          }
          return;
        }
        bar.style.width = Math.max(4, status.progress || 0) + "%";
        percent.textContent = (status.progress || 0) + "%";
        stage.textContent = status.stage || "Working";
        pollTimer = window.setTimeout(poll, 1500);
      } catch (error) {
        if (token !== viewToken) return;
        note.textContent = error.message;
        pollTimer = window.setTimeout(poll, 3000);
      }
    }
    pollTimer = window.setTimeout(poll, 700);
  }

  function buildRepoHero(analysis, activeTab) {
    const stats = analysis.stats;
    const tabs = [
      ["overview", "Overview", "work"],
      ["decisions", "Decisions", "layers"],
      ["radar", "PR Radar", "radar"],
      ["contributors", "Contributors", "users"],
      ["activity", "Activity", "activity"]
    ];
    const range = (analysis.date_from || analysis.date_to)
      ? fmtDate(analysis.date_from || "2000-01-01") + " → " + fmtDate(analysis.date_to || new Date().toISOString().slice(0, 10))
      : "All dates";
    const counts = { decisions: stats.decisions };
    return el("section", { className: "repo-hero" }, [
      el("div", { className: "wrap" }, [
        el("a", { className: "hero-back", href: "/", "data-link": true }, [icon("left"), "Analyze another repository"]),
        el("div", { className: "repo-hero-grid" }, [
          el("div", { className: "repo-title" }, [
            el("div", { className: "repo-chips" }, [
              el("span", { className: "hero-chip strong", text: analysis.repo }),
              analysis.topic ? el("span", { className: "hero-chip", text: "Topic · " + analysis.topic }) : null,
              el("span", { className: "hero-chip", text: range }),
              analysis.is_demo ? el("span", { className: "hero-chip demo", text: "Demo seed" }) : null
            ]),
            el("h1", { text: analysis.repo }),
            el("p", { className: "repo-summary", text: analysis.summary })
          ]),
          el("button", {
            className: "seal-badge", type: "button", title: "Open the blind-run seal in Overview",
            onclick: function () { navigate("/a/" + encodeURIComponent(analysis.id) + "?tab=overview#seal"); }
          }, [
            el("span", { className: "seal-icon" }, [icon("shield")]),
            el("span", null, [
              el("span", { className: "seal-label", text: "Blind run sealed" }),
              el("code", { text: shortSha(analysis.blind_sha256) }),
              el("small", { text: fmtDate(analysis.blind_sealed_at) + " · " + analysis.model })
            ])
          ])
        ]),
        el("nav", { className: "tabs", "aria-label": "Analysis sections" }, tabs.map(function (tab) {
          const badge = tab[0] === "decisions" ? el("span", { className: "tab-count", text: String(counts.decisions) }) : null;
          const active = activeTab === tab[0];
          return el("a", {
            className: "tab" + (active ? " active" : ""),
            href: "/a/" + encodeURIComponent(analysis.id) + "?tab=" + tab[0],
            "data-link": true,
            "aria-current": active ? "page" : null
          }, [icon(tab[2]), el("span", { text: tab[1] }), badge]);
        }))
      ])
    ]);
  }

  /* ------------------------------ Overview ------------------------------ */

  function statCard(value, label, sub) {
    return el("div", { className: "stat-card" }, [
      el("strong", { className: "stat-number", text: String(value) }),
      el("span", { className: "stat-name", text: label }),
      el("span", { className: "stat-sub", text: sub })
    ]);
  }

  async function renderOverview(root, analysis) {
    const token = viewToken;
    let recent = [];
    try {
      const result = await api("/api/analyses/" + encodeURIComponent(analysis.id) + "/decisions");
      recent = result.decisions.slice(0, 4);
    } catch (error) { recent = []; }
    if (token !== viewToken || !root.isConnected) return;
    const stats = analysis.stats;
    const total = Math.max(1, stats.decisions);
    const id = encodeURIComponent(analysis.id);

    const statGrid = el("div", { className: "stats-grid" }, [
      statCard(stats.decisions, "Decisions", "evidence-backed rulings"),
      statCard(stats.rejected_ideas, "Rejected ideas", "options with a stated reason"),
      statCard(stats.code_anchors, "Code anchors", "linked to changed lines"),
      statCard(stats.threads, "Threads read", plural(stats.comments, "comment")),
      statCard(stats.contributors, "Contributors", "voices in the threads"),
      statCard(Math.round(stats.avg_confidence * 100) + "%", "Avg. confidence", "from evidence gates")
    ]);

    const sealCard = el("section", { className: "panel seal-panel", id: "seal" }, [
      el("div", { className: "panel-head" }, [
        el("span", { className: "panel-icon tone-green" }, [icon("shield")]),
        el("div", null, [
          el("span", { className: "kicker", text: "Blind-run seal" }),
          el("h2", { text: "The run was fixed before the evidence" })
        ])
      ]),
      el("p", { className: "panel-copy", text: "Cypher gave the model only public discussion text. No PEP, design document, or maintainer answer key was in the prompt. The output and inputs are stored in a canonical record and hashed with SHA-256." }),
      el("dl", { className: "seal-facts" }, [
        el("div", null, [el("dt", { text: "SHA-256" }), el("dd", null, [
          el("div", { className: "hash-row" }, [
            el("code", { className: "hash", id: "seal-hash", text: analysis.blind_sha256 || "not sealed" }),
            el("button", { className: "copy-btn", type: "button", "aria-label": "Copy SHA-256", onclick: function (event) { copyHash(event.currentTarget, analysis.blind_sha256); } }, [icon("copy")])
          ])
        ])]),
        el("div", null, [el("dt", { text: "Sealed (UTC)" }), el("dd", { text: fmtDateTime(analysis.blind_sealed_at) })]),
        el("div", null, [el("dt", { text: "Model" }), el("dd", { text: analysis.model })]),
                  el("div", null, [el("dt", { text: "Prompt version" }), el("dd", { text: displayText(analysis.prompt_version, "Unknown") })]),
        el("div", null, [el("dt", { text: "Run seed" }), el("dd", { text: String(analysis.run_seed) })]),
        el("div", null, [el("dt", { text: "Parent run" }), el("dd", { text: analysis.parent_id || "none" })])
      ]),
      el("div", { className: "seal-actions" }, [
        button("Verify seal", "btn-secondary", function (event) { verifySeal(analysis.id, event.currentTarget); }, "shield"),
        button("Replay saved input", "btn-secondary", function (event) { replayAnalysis(analysis, event.currentTarget); }, "refresh")
      ]),
      el("div", { className: "inline-result", id: "seal-result", role: "status" }),
      el("p", { className: "micro-note", text: analysis.is_demo
        ? "This bundled demo seed was reviewed by a person before sealing. Live repo runs use blind local Gemma 4 E2B extraction and the same seal format."
        : "Replay re-runs the local model on the saved thread text. It makes no new GitHub calls." })
    ]);

    const stateRows = STATUSES.map(function (status) {
      const count = stats.states[status] || 0;
      const pct = Math.round((count / total) * 100);
      return el("a", { className: "state-row", href: "/a/" + id + "?tab=decisions&status=" + status, "data-link": true }, [
        el("span", { className: "state-row-top" }, [
          statusPill(status),
          el("span", { className: "state-count", text: String(count) }),
          el("span", { className: "state-pct", text: pct + "%" })
        ]),
        el("span", { className: "bar-track" }, [el("span", { className: "bar-fill status-bg-" + status, style: "width: " + Math.max(count ? 4 : 0, pct) + "%" })]),
        el("span", { className: "state-hint", text: STATUS_META[status].hint })
      ]);
    });
    const stateCard = el("section", { className: "panel" }, [
      el("div", { className: "panel-head" }, [
        el("span", { className: "panel-icon tone-blue" }, [icon("layers")]),
        el("div", null, [el("span", { className: "kicker", text: "Decision state tracker" }), el("h2", { text: "Where the rulings landed" })])
      ]),
      el("div", { className: "state-list" }, stateRows),
      el("p", { className: "micro-note", text: "Click a state to filter the decision list. Deferred means explicitly postponed; unresolved means still open." })
    ]);

    const lifecycle = stats.lifecycle || { adjusted_later: [], undone_later: [] };
    const lifecycleCard = el("section", { className: "panel lifecycle-panel" }, [
      el("div", { className: "panel-head" }, [
        el("span", { className: "panel-icon tone-violet" }, [icon("trend")]),
        el("div", null, [el("span", { className: "kicker", text: "Lifecycle watch" }), el("h2", { text: "Adjusted or undone later" })])
      ]),
      el("div", { className: "lifecycle-grid" }, [
        el("div", { className: "lifecycle-col" }, [
          el("h3", { text: "Adjusted later" }),
          lifecycle.adjusted_later.length ? lifecycle.adjusted_later.map(function (item) {
            return el("a", { className: "lifecycle-item", href: "/a/" + id + "/decision/" + item.id, "data-link": true }, [
              el("strong", { text: item.title }), el("span", { text: item.note || "A later ruling changed part of this decision." }), el("small", { text: "Open decision →" })
            ]);
          }) : el("p", { className: "muted small", text: "No later adjustment was detected in this sample." })
        ]),
        el("div", { className: "lifecycle-col" }, [
          el("h3", { text: "Undone or superseded" }),
          lifecycle.undone_later.length ? lifecycle.undone_later.map(function (item) {
            return el("a", { className: "lifecycle-item undone", href: "/a/" + id + "/decision/" + item.id, "data-link": true }, [
              el("strong", { text: item.title }), el("span", { text: item.note || "A later ruling replaced this decision." }), el("small", { text: "Open decision →" })
            ]);
          }) : el("p", { className: "muted small", text: "No reversed ruling was detected in this sample." })
        ])
      ])
    ]);

    const rejectedIdeas = analysis.rejected_ideas || [];
    const radarPreview = el("section", { className: "panel" }, [
      el("div", { className: "panel-head spread" }, [
        el("div", { className: "panel-head" }, [
          el("span", { className: "panel-icon tone-amber" }, [icon("radar")]),
          el("div", null, [el("span", { className: "kicker", text: "Rejected-idea radar" }), el("h2", { text: "Ideas the project said no to" })])
        ]),
        linkButton("Open radar", "/a/" + id + "?tab=radar", "btn-ghost", "right", { "data-link": true })
      ]),
      rejectedIdeas.length ? el("div", { className: "idea-list" }, rejectedIdeas.slice(0, 4).map(function (idea) {
        return el("article", { className: "idea-row" }, [
          el("div", { className: "idea-head" }, [
            el("span", { className: "status-pill status-" + idea.status, text: STATUS_META[idea.status] ? STATUS_META[idea.status].label : idea.status }),
            el("span", { className: "idea-date", text: fmtDate(idea.date) })
          ]),
          el("h3", { text: displayText(idea.option, "Option text missing") }),
          el("p", { text: displayText(idea.reason_rejected, "No rejection reason was extracted for this option.") }),
          el("div", { className: "idea-foot" }, [
            el("span", { text: "From: " + idea.decision_title }),
            el("a", { href: idea.source_url, target: "_blank", rel: "noopener noreferrer" }, ["Evidence ", icon("external")])
          ])
        ]);
      })) : el("p", { className: "muted", text: "No rejected alternatives were recorded in this sample." })
    ]);

    const recentCard = el("section", { className: "panel" }, [
      el("div", { className: "panel-head spread" }, [
        el("div", null, [el("span", { className: "kicker", text: "Decision intelligence" }), el("h2", { text: "Latest recovered decisions" })]),
        linkButton("View all " + stats.decisions, "/a/" + id + "?tab=decisions", "btn-ghost", "right", { "data-link": true })
      ]),
      recent.length ? el("div", { className: "recent-decisions" }, recent.map(function (item) { return compactDecision(item, analysis.id); }))
        : el("p", { className: "muted", text: "No decisions passed the evidence gate for this run." })
    ]);

    const runFacts = el("section", { className: "run-facts" }, [
      ["Read-only GitHub", "No writes, no comments, no repo changes."],
      ["Local AI only", "Ollama · " + analysis.model + ". No cloud fallback."],
      ["No embeddings", "Radar uses weighted text matching, not vectors."],
      ["Edited-after-fetch", stats.edited_after_fetch ? plural(stats.edited_after_fetch, "comment") + " changed after fetch." : "No fetched comment changed after retrieval."]
    ].map(function (fact) {
      return el("div", null, [el("strong", { text: fact[0] }), el("span", { text: fact[1] })]);
    }));

    root.replaceChildren(
      statGrid,
      el("div", { className: "overview-grid" }, [sealCard, stateCard]),
      lifecycleCard,
      radarPreview,
      recentCard,
      runFacts
    );
  }

  function compactDecision(item, analysisId) {
    return el("a", { className: "compact-decision", href: "/a/" + encodeURIComponent(analysisId) + "/decision/" + item.id, "data-link": true }, [
      el("span", { className: "compact-main" }, [
        el("span", { className: "compact-top" }, [statusPill(item.status), el("span", { className: "card-date", text: fmtDate(item.date) })]),
        el("strong", { text: item.title }),
        el("span", { className: "compact-reason", text: item.reason })
      ]),
      el("span", { className: "compact-side" }, [
        item.code_anchor ? el("span", { className: "mini-badge", title: "Has a code anchor" }, [icon("code"), "Code"]) : null,
        item.undone_later || item.adjusted_later ? el("span", { className: "mini-badge violet", title: "Lifecycle change" }, [icon("trend"), "Later"]) : null,
        icon("right", "compact-arrow")
      ])
    ]);
  }

  async function copyHash(buttonNode, text) {
    try {
      await navigator.clipboard.writeText(text || "");
      buttonNode.classList.add("copied");
      buttonNode.setAttribute("aria-label", "SHA-256 copied");
    } catch (error) {
      const range = document.createRange();
      const hashNode = document.getElementById("seal-hash");
      if (hashNode) {
        range.selectNodeContents(hashNode);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
      }
    }
  }

  async function verifySeal(analysisId, buttonNode) {
    const result = document.getElementById("seal-result");
    buttonNode.disabled = true;
    try {
      const data = await api("/api/analyses/" + encodeURIComponent(analysisId) + "/seal");
      if (!result) return;
      result.className = "inline-result " + (data.valid ? "ok" : "bad");
      result.replaceChildren(
        icon(data.valid ? "check" : "alert"),
        el("span", { text: data.valid
          ? "Seal verified. SHA-256 matches the stored blind-run record (" + data.algorithm + ", " + data.decision_count + " decisions)."
          : "Seal mismatch. The stored record no longer matches its SHA-256." })
      );
    } catch (error) {
      if (result) {
        result.className = "inline-result bad";
        result.replaceChildren(icon("alert"), el("span", { text: error.message }));
      }
    } finally {
      buttonNode.disabled = false;
    }
  }

  async function replayAnalysis(analysis, buttonNode) {
    const result = document.getElementById("seal-result");
    buttonNode.disabled = true;
    buttonNode.querySelector("span").textContent = "Starting replay…";
    try {
      const data = await api("/api/analyses/" + encodeURIComponent(analysis.id) + "/replay", { method: "POST" });
      navigate("/a/" + encodeURIComponent(data.id));
    } catch (error) {
      if (result) {
        result.className = "inline-result bad";
        result.replaceChildren(icon("alert"), el("span", { text: error.message }));
      }
      buttonNode.disabled = false;
      buttonNode.querySelector("span").textContent = "Replay saved input";
    }
  }

  /* ------------------------------ Decisions tab ------------------------------ */

  function renderDecisionsTab(root, analysis, params) {
    const token = viewToken;
    const requestedStatus = params.get("status");
    const state = {
      status: STATUSES.indexOf(requestedStatus) >= 0 ? requestedStatus : "all",
      q: params.get("q") || ""
    };
    const id = encodeURIComponent(analysis.id);
    const counts = analysis.stats.states;

    function writeUrl() {
      const qs = new URLSearchParams();
      qs.set("tab", "decisions");
      if (state.status !== "all") qs.set("status", state.status);
      if (state.q.trim()) qs.set("q", state.q.trim());
      window.history.replaceState({}, "", "/a/" + id + "?" + qs.toString());
    }

    const searchInput = el("input", { type: "search", placeholder: "Search reason, quote, author, or rejected option…", value: state.q, "aria-label": "Search decisions", autocomplete: "off", spellcheck: "false" });
    const filterButtons = [];
    function makeFilter(value, label, count) {
      const node = el("button", { className: "filter-chip", type: "button", "data-status": value, "aria-pressed": value === state.status ? "true" : "false", "aria-label": label + ", " + plural(count, "decision") }, [el("span", { text: label }), el("span", { className: "filter-count", text: String(count) })]);
      node.addEventListener("click", function () {
        state.status = value;
        filterButtons.forEach(function (item) { item.setAttribute("aria-pressed", item.getAttribute("data-status") === value ? "true" : "false"); });
        writeUrl();
        load();
      });
      filterButtons.push(node);
      return node;
    }
    const controls = el("div", { className: "controls" }, [
      el("div", { className: "search-box" }, [icon("search"), searchInput]),
      el("div", { className: "filters", role: "group", "aria-label": "Filter by status" }, [
        makeFilter("all", "All", analysis.stats.decisions),
        makeFilter("accepted", "Accepted", counts.accepted || 0),
        makeFilter("rejected", "Rejected", counts.rejected || 0),
        makeFilter("deferred", "Deferred", counts.deferred || 0),
        makeFilter("unresolved", "Unresolved", counts.unresolved || 0),
        makeFilter("superseded", "Superseded", counts.superseded || 0)
      ])
    ]);
    const resultBar = el("div", { className: "results-bar", "aria-live": "polite" });
    const results = el("div", { id: "decision-results" }, [skeletonCards(3)]);
    root.replaceChildren(
      sectionHead("Decision intelligence", "Recovered decisions and their evidence"),
      controls, resultBar, results
    );

    function resetFilters() {
      state.status = "all";
      state.q = "";
      searchInput.value = "";
      filterButtons.forEach(function (item) { item.setAttribute("aria-pressed", item.getAttribute("data-status") === "all" ? "true" : "false"); });
      writeUrl();
      load();
      searchInput.focus();
    }

    let requestSeq = 0;
    async function load() {
      const seq = ++requestSeq;
      results.setAttribute("aria-busy", "true");
      if (!results.querySelector(".decision-card")) results.replaceChildren(skeletonCards(3));
      const qs = new URLSearchParams();
      if (state.status !== "all") qs.set("status", state.status);
      if (state.q.trim()) qs.set("q", state.q.trim());
      let payload;
      try {
        payload = await api("/api/analyses/" + id + "/decisions" + (qs.toString() ? "?" + qs.toString() : ""));
      } catch (error) {
        if (seq !== requestSeq || !root.isConnected) return;
        results.replaceChildren(stateBox("Could not load decisions", error.message, [button("Try again", "btn-secondary", load, "refresh")]));
        return;
      }
      if (seq !== requestSeq || !root.isConnected) return;
      results.removeAttribute("aria-busy");
      const items = payload.decisions;
      const parts = ["Showing ", el("strong", { text: String(items.length) }), " " + (items.length === 1 ? "decision" : "decisions")];
      if (state.status !== "all") parts.push(" with status " + STATUS_META[state.status].label.toLowerCase());
      if (state.q.trim()) parts.push(" for “" + state.q.trim() + "”");
      resultBar.replaceChildren(el("span", null, parts));
      if (state.status !== "all" || state.q.trim()) {
        resultBar.appendChild(el("button", { className: "clear-search", type: "button", text: "Clear filters", onclick: resetFilters }));
      }
      if (!items.length) {
        results.replaceChildren(stateBox(
          state.status === "deferred" && analysis.stats.states.deferred === 0 && !state.q.trim() ? "No deferred decisions in this sample." : "No decisions match.",
          state.status === "deferred" && analysis.stats.states.deferred === 0 && !state.q.trim()
            ? "Cypher only marks a ruling Deferred when the text explicitly postpones it. This sample has none; try another state or clear the filters."
            : "Try a different word, state, or clear the filters to see every recovered ruling.",
          [button("Clear filters", "btn-secondary", resetFilters, "x")]
        ));
        return;
      }
      results.replaceChildren(el("div", { className: "decision-list" }, items.map(function (item) { return decisionCard(item, analysis.id); })));
    }

    let debounce = null;
    searchInput.addEventListener("input", function () {
      state.q = searchInput.value;
      writeUrl();
      window.clearTimeout(debounce);
      debounce = window.setTimeout(load, 250);
    });
    searchInput.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); window.clearTimeout(debounce); load(); }
    });
    load();
  }

  function decisionCard(item, analysisId) {
    const badges = [];
    if (item.code_anchor) badges.push(el("span", { className: "mini-badge" }, [icon("code"), "Code anchor"]));
    if (item.undone_later || item.status === "superseded") badges.push(el("span", { className: "mini-badge violet" }, [icon("trend"), "Undone later"]));
    else if (item.adjusted_later) badges.push(el("span", { className: "mini-badge violet" }, [icon("trend"), "Adjusted later"]));
    return el("a", {
      className: "decision-card",
      href: "/a/" + encodeURIComponent(analysisId) + "/decision/" + item.id,
      "data-link": true,
      "aria-label": item.title + ", " + STATUS_META[item.status].label + ", by " + item.author
    }, [
      el("div", { className: "card-top" }, [
        statusPill(item.status),
        el("span", { className: "card-date", text: fmtDate(item.date) })
      ]),
      el("h3", { text: item.title }),
      el("p", { className: "card-reason", text: item.reason }),
      el("div", { className: "card-meta" }, [
        el("span", { className: "author-line" }, [avatar(item.author), el("span", null, ["Evidence by ", el("strong", { text: item.author })])]),
        el("span", { className: "card-meta-right" }, badges.concat([
          el("span", { className: "thread-ref" }, [icon(item.thread_kind === "pull_request" ? "pull" : "message"), threadLabel(item.thread_kind, item.thread_number)])
        ]))
      ])
    ]);
  }

  /* ------------------------------ PR Radar tab ------------------------------ */

  const RADAR_EXAMPLES = [
    { label: "Ellipsis as a literal", title: "Allow ... as a literal pattern", body: "Match Ellipsis like True, False and None so `case [first, ..., last]` works in sequence patterns." },
    { label: "Per-field match_args flag", title: "Add a per-field match_args flag to dataclasses", body: "Let dataclasses.field(match_arg=False) hide one field from positional pattern matching." },
    { label: "Jump table for match-case", title: "Add a jump table for match-case on integer literals", body: "Generate a jump table when cases use consecutive int or string constants, like a switch statement." }
  ];

  function renderRadarTab(root, analysis) {
    const id = encodeURIComponent(analysis.id);
    const prInput = el("input", { type: "number", min: "1", step: "1", placeholder: "e.g. 12345", "aria-label": "GitHub pull request number (optional)" });
    const titleInput = el("input", { type: "text", maxlength: "200", placeholder: "Short title of your proposal", "aria-label": "Proposal title" });
    const bodyInput = el("textarea", { rows: "7", maxlength: "6000", placeholder: "Describe the change you want to make. Cypher compares these words with the rejected options and reasons in this analysis.", "aria-label": "Proposal details" });
    const errorBox = el("div", { className: "form-error", role: "alert", hidden: true });
    const submit = el("button", { className: "btn btn-primary", type: "submit" }, [icon("radar"), el("span", { text: "Check against history" })]);
    const results = el("div", { className: "radar-results", id: "radar-results", "aria-live": "polite" }, [
      el("div", { className: "radar-empty" }, [
        el("span", { className: "radar-empty-icon" }, [icon("radar")]),
        el("h3", { text: "Test an idea before you build it" }),
        el("p", { text: "Cypher searched " + plural(analysis.stats.rejected_ideas, "recorded alternative") + " across " + plural(analysis.stats.decisions, "decision") + ". Submit a proposal or load a real PR by number." }),
        el("p", { className: "micro-note", text: "Text matching only. No embeddings. Rejected and superseded ideas rank first on ties." })
      ])
    ]);

    async function runRadar() {
      errorBox.hidden = true;
      const pr = prInput.value.trim() ? Number(prInput.value.trim()) : null;
      if (!pr && !titleInput.value.trim() && !bodyInput.value.trim()) {
        errorBox.textContent = "Add a proposal title, some details, or a pull request number first.";
        errorBox.hidden = false;
        titleInput.focus();
        return;
      }
      submit.disabled = true;
      submit.replaceChildren(icon("refresh", "spin"), el("span", { text: "Comparing with history…" }));
      results.replaceChildren(loadingBlock("Searching rejected ideas and their reasons…"));
      try {
        const data = await api("/api/analyses/" + id + "/radar", {
          method: "POST",
          body: JSON.stringify({ title: titleInput.value.trim(), body: bodyInput.value.trim(), pr_number: pr })
        });
        renderRadarResult(results, data, analysis);
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
        results.replaceChildren(el("div", { className: "radar-empty" }, [
          el("h3", { text: "Radar could not finish" }), el("p", { text: error.message })
        ]));
      } finally {
        submit.disabled = false;
        submit.replaceChildren(icon("radar"), el("span", { text: "Check against history" }));
      }
    }

    const form = el("form", { className: "panel radar-form", novalidate: true }, [
      el("div", { className: "panel-head" }, [
        el("span", { className: "panel-icon tone-amber" }, [icon("radar")]),
        el("div", null, [el("span", { className: "kicker", text: "Rejected-idea radar" }), el("h2", { text: "Will history reject this idea?" })])
      ]),
      el("p", { className: "panel-copy", text: "Submit a new PR or proposal. Cypher compares its words with rejected options and reasons from this analysis, then shows the original GitHub evidence." }),
      el("div", { className: "field" }, [
        el("label", { className: "field-label", for: "radar-pr", text: "Load a real PR from " + analysis.repo + " (optional)" }),
        prInput
      ]),
      el("div", { className: "or-divider", text: "or describe your proposal" }),
      el("div", { className: "field" }, [el("label", { className: "field-label", for: "radar-title", text: "Proposal title" }), titleInput]),
      el("div", { className: "field" }, [el("label", { className: "field-label", for: "radar-body", text: "What are you proposing?" }), bodyInput]),
      errorBox,
      el("div", { className: "radar-form-foot" }, [submit]),
      el("div", { className: "radar-examples" }, [
        el("span", { className: "micro-note", text: "Try an example:" }),
        el("div", { className: "example-chips" }, RADAR_EXAMPLES.map(function (example) {
          return el("button", {
            className: "example-chip", type: "button", text: example.label,
            onclick: function () { prInput.value = ""; titleInput.value = example.title; bodyInput.value = example.body; runRadar(); }
          });
        }))
      ])
    ]);
    form.addEventListener("submit", function (event) { event.preventDefault(); runRadar(); });

    root.replaceChildren(
      sectionHead("PR radar", "Compare a new idea with decisions already made"),
      el("div", { className: "radar-layout" }, [form, results])
    );
  }

  function renderRadarResult(container, data, analysis) {
    const proposal = data.proposal || {};
    const sourceLine = proposal.source === "github_pr"
      ? "Loaded from PR #" + proposal.pr_number + " · " + (proposal.author || "unknown") + " · " + (proposal.state || "unknown")
      : "Submitted as text";
    const header = el("div", { className: "radar-proposal" }, [
      el("span", { className: "kicker", text: "Checked proposal" }),
      el("h3", { text: proposal.title || "Untitled proposal" }),
      proposal.body_preview ? el("p", { text: proposal.body_preview }) : null,
      el("div", { className: "radar-proposal-meta" }, [
        el("span", { text: sourceLine }),
        proposal.url ? el("a", { href: proposal.url, target: "_blank", rel: "noopener noreferrer" }, ["Open PR ", icon("external")]) : null
      ])
    ]);
    const children = [header];
    const matches = data.matches || [];
    if (!matches.length) {
      children.push(stateBox("No strong historical match", "Cypher compared this proposal with " + plural(data.searched_ideas_total, "idea record") + " in this analysis. Nothing passed the text-match floor. Try more specific words, or treat this as a new idea.", []));
    } else {
      children.push(el("div", { className: "radar-summary" }, [
        el("strong", { text: plural(matches.length, "similar record") + " found" }),
        el("span", { text: data.searched_ideas_total + " idea records searched, including " + data.searched_rejected_ideas + " rejected or superseded." })
      ]));
      matches.forEach(function (match) {
        children.push(el("article", { className: "radar-match tone-" + match.tone }, [
          el("div", { className: "radar-match-head" }, [
            el("span", { className: "verdict-pill verdict-" + match.tone, text: match.verdict }),
            el("span", { className: "match-score", title: "Weighted term-match score" }, [el("strong", { text: String(match.score) }), el("span", { text: "% match" })])
          ]),
          el("div", { className: "radar-option-label", text: match.tone === "rejected" || match.tone === "superseded" ? "Rejected option" : "Related option" }),
          el("h3", { text: displayText(match.option, "Option text missing") }),
          el("p", { className: "radar-reason", text: displayText(match.reason_rejected, "No rejection reason was extracted for this option.") }),
          el("div", { className: "term-row" }, match.matched_terms.map(function (term) { return el("span", { className: "term-chip", text: term }); })),
          el("figure", { className: "radar-evidence" }, [
            el("blockquote", { text: match.quote }),
            el("figcaption", null, ["Evidence · ", el("strong", { text: match.author }), " · " + fmtDate(match.date)])
          ]),
          el("div", { className: "radar-match-actions" }, [
            el("a", { className: "btn btn-secondary btn-small", href: "/a/" + encodeURIComponent(analysis.id) + "/decision/" + match.decision_id, "data-link": true }, [icon("layers"), el("span", { text: "Open decision" })]),
            el("a", { className: "btn btn-ghost btn-small", href: match.source_url, target: "_blank", rel: "noopener noreferrer" }, [icon("github"), el("span", { text: "Source on GitHub" }), icon("external")])
          ])
        ]));
      });
    }
    children.push(el("p", { className: "micro-note radar-method", text: data.method || "Weighted text matching. No embeddings." }));
    container.replaceChildren.apply(container, children);
  }

  /* ------------------------------ Contributors tab ------------------------------ */

  async function renderContributorsTab(root, analysis) {
    const token = viewToken;
    root.replaceChildren(sectionHead("People attribution", "Who proposed, commented, and decided"), loadingBlock("Counting contributors from the saved threads…"));
    let data;
    try {
      data = await api("/api/analyses/" + encodeURIComponent(analysis.id) + "/contributors");
    } catch (error) {
      if (token !== viewToken || !root.isConnected) return;
      root.replaceChildren(stateBox("Could not load contributors", error.message, [button("Try again", "btn-secondary", function () { renderContributorsTab(root, analysis); }, "refresh")]));
      return;
    }
    if (token !== viewToken || !root.isConnected) return;
    const people = data.contributors || [];
    const intro = el("p", { className: "section-lede", text: "Cypher attributes evidence to its exact GitHub author and counts who took part in each thread. It does not guess who supported or opposed an idea; that would need a separate evidence-backed pass." });
    const grid = people.length ? el("div", { className: "people-grid" }, people.map(function (person) {
      return el("article", { className: "person-card" }, [
        el("div", { className: "person-head" }, [
          avatar(person.login, "avatar-lg"),
          el("div", null, [
            el("a", { className: "person-name", href: person.html_url, target: "_blank", rel: "noopener noreferrer" }, [person.login, icon("external")]),
            el("span", { className: "person-seen", text: (person.first_seen ? fmtDate(person.first_seen) : "not found") + " → " + (person.last_seen ? fmtDate(person.last_seen) : "not found") })
          ])
        ]),
        el("div", { className: "person-tags" }, person.tags.map(function (tag) { return el("span", { className: "mini-badge", text: tag }); })),
        el("div", { className: "person-stats" }, [
          el("div", null, [el("strong", { text: String(person.decisions) }), el("span", { text: "decisions" })]),
          el("div", null, [el("strong", { text: String(person.comments) }), el("span", { text: "comments" })]),
          el("div", null, [el("strong", { text: String(person.threads_started) }), el("span", { text: "threads opened" })])
        ])
      ]);
    })) : stateBox("No contributors found", "The saved threads did not include author data.", []);
    root.replaceChildren(
      sectionHead("People attribution", "Who proposed, commented, and decided"),
      intro,
      grid
    );
  }

  /* ------------------------------ Activity tab ------------------------------ */

  function renderActivityTab(root, analysis) {
    const token = viewToken;
    const id = encodeURIComponent(analysis.id);
    const state = { kind: "all", q: "", order: "desc", offset: 0, limit: 40, total: 0, loading: false, items: [] };
    const searchInput = el("input", { type: "search", placeholder: "Search author, thread, date, or text…", "aria-label": "Search activity", autocomplete: "off" });
    const orderSelect = el("select", { "aria-label": "Sort activity" }, [
      el("option", { value: "desc", text: "Newest first" }), el("option", { value: "asc", text: "Oldest first" })
    ]);
    const bar = el("div", { className: "results-bar", "aria-live": "polite" });
    const list = el("div", { className: "activity-list", id: "activity-list" }, [skeletonCards(3)]);
    const moreWrap = el("div", { className: "load-more-wrap" });
    const kindButtons = [];
    function kindFilter(value, label) {
      const node = el("button", { className: "filter-chip", type: "button", "aria-pressed": value === state.kind ? "true" : "false", text: label });
      node.addEventListener("click", function () {
        state.kind = value;
        kindButtons.forEach(function (btn) { btn.setAttribute("aria-pressed", btn === node ? "true" : "false"); });
        loadPage(true);
      });
      kindButtons.push(node);
      return node;
    }
    const controls = el("div", { className: "controls activity-controls" }, [
      el("div", { className: "search-box" }, [icon("search"), searchInput]),
      el("div", { className: "filters", role: "group", "aria-label": "Filter activity kind" }, [kindFilter("all", "All activity"), kindFilter("issue", "Issues"), kindFilter("pull_request", "Pull requests")]),
      orderSelect
    ]);
    root.replaceChildren(
      sectionHead("Activity explorer", "Every thread and comment on a timeline"),
      controls, bar, list, moreWrap
    );

    function eventRow(event) {
      return el("article", { className: "activity-row" }, [
        el("div", { className: "activity-date" }, [el("strong", { text: fmtDate(event.date) }), el("span", { text: event.type === "opened" ? "opened" : "commented" })]),
        el("div", { className: "activity-dot " + event.kind, "aria-hidden": "true" }),
        el("div", { className: "activity-body" }, [
          el("div", { className: "activity-top" }, [
            el("span", { className: "activity-kind" }, [icon(event.kind === "pull_request" ? "pull" : "message"), threadLabel(event.kind, event.thread_number)]),
            el("span", { className: "activity-title", text: event.thread_title })
          ]),
          el("p", null, [el("strong", { text: event.author }), " " + (event.type === "opened" ? "opened this thread." : "commented.")]),
          event.snippet ? el("p", { className: "activity-snippet", text: event.snippet }) : null,
          el("a", { className: "activity-link", href: event.url, target: "_blank", rel: "noopener noreferrer" }, ["Open on GitHub ", icon("external")])
        ])
      ]);
    }

    async function loadPage(reset) {
      if (state.loading) return;
      state.loading = true;
      if (reset) { state.offset = 0; state.items = []; list.replaceChildren(skeletonCards(3)); }
      const qs = new URLSearchParams({ kind: state.kind, q: state.q.trim(), order: state.order, limit: String(state.limit), offset: String(state.offset) });
      try {
        const data = await api("/api/analyses/" + id + "/activity?" + qs.toString());
        if (token !== viewToken || !root.isConnected) return;
        state.total = data.total;
        if (reset) state.items = [];
        state.items = state.items.concat(data.events);
        state.offset = state.items.length;
        bar.replaceChildren(el("span", null, ["Showing ", el("strong", { text: String(state.items.length) }), " of " + plural(state.total, "event")]));
        if (state.q.trim() || state.kind !== "all") {
          bar.appendChild(el("button", { className: "clear-search", type: "button", text: "Clear filters", onclick: function () {
            state.kind = "all"; state.q = ""; state.order = "desc"; searchInput.value = ""; orderSelect.value = "desc";
            kindButtons.forEach(function (btn, i) { btn.setAttribute("aria-pressed", i === 0 ? "true" : "false"); });
            loadPage(true);
          } }));
        }
        if (!state.items.length) {
          list.replaceChildren(stateBox("No activity matches", "Try another kind, clear the search, or switch the sort order.", [button("Clear filters", "btn-secondary", function () {
            state.kind = "all"; state.q = ""; state.order = "desc"; searchInput.value = ""; orderSelect.value = "desc";
            kindButtons.forEach(function (btn, i) { btn.setAttribute("aria-pressed", i === 0 ? "true" : "false"); });
            loadPage(true);
          }, "x")]));
          moreWrap.replaceChildren();
          return;
        }
        list.replaceChildren.apply(list, state.items.map(eventRow));
        moreWrap.replaceChildren();
        if (state.items.length < state.total) {
          moreWrap.appendChild(button("Load " + Math.min(state.limit, state.total - state.items.length) + " more events", "btn-secondary", function () { loadPage(false); }, "right"));
        }
      } catch (error) {
        if (token !== viewToken || !root.isConnected) return;
        bar.replaceChildren();
        list.replaceChildren(stateBox("Could not load activity", error.message, [button("Try again", "btn-secondary", function () { loadPage(true); }, "refresh")]));
      } finally {
        state.loading = false;
      }
    }

    let debounce = null;
    searchInput.addEventListener("input", function () {
      state.q = searchInput.value;
      window.clearTimeout(debounce);
      debounce = window.setTimeout(function () { loadPage(true); }, 280);
    });
    searchInput.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); window.clearTimeout(debounce); loadPage(true); }
    });
    orderSelect.addEventListener("change", function () { state.order = orderSelect.value; loadPage(true); });
    loadPage(true);
  }

  /* ------------------------------ Decision detail ------------------------------ */

  async function renderDetail(analysisId, decisionId) {
    const token = ++viewToken;
    clearPolling();
    setTitle("Loading decision");
    app.replaceChildren(el("div", { className: "wrap dash-shell" }, [skeletonCards(2)]));
    let analysis, decision;
    try {
      const pair = await Promise.all([
        api("/api/analyses/" + encodeURIComponent(analysisId)),
        api("/api/analyses/" + encodeURIComponent(analysisId) + "/decisions/" + encodeURIComponent(decisionId))
      ]);
      analysis = pair[0];
      decision = pair[1];
    } catch (error) {
      if (token !== viewToken) return;
      setTitle("Decision not found");
      app.replaceChildren(el("div", { className: "wrap page-pad" }, [
        stateBox("Decision not found", error.status === 404 ? "This decision is not in the analysis. It may belong to another run." : error.message, [
          linkButton("Back to analysis", "/a/" + encodeURIComponent(analysisId) + "?tab=decisions", "btn-primary", "left", { "data-link": true }),
          linkButton("Open the cpython demo", "/a/cpython-match", "btn-secondary", "right", { "data-link": true })
        ])
      ]));
      return;
    }
    if (token !== viewToken) return;
    analysisCache = analysis;
    setTitle(decision.title);
    const backUrl = "/a/" + encodeURIComponent(analysisId) + "?tab=decisions";

    const quoteBox = el("figure", { className: "quote-box" }, [
      el("span", { className: "quote-glyph", "aria-hidden": "true", text: "“" }),
      el("blockquote", { text: decision.quote }),
      el("figcaption", null, [
        el("span", { className: "quote-verified" }, [icon("check"), "Quote verified"]),
        el("span", { className: "quote-sep", text: "·" }),
        el("span", { className: "quote-author" }, [avatar(decision.author), el("strong", { text: decision.author })]),
        el("span", { className: "quote-sep", text: "·" }),
        el("span", { text: fmtDate(decision.date) }),
        el("span", { className: "quote-sep", text: "·" }),
        el("a", { href: decision.source_url, target: "_blank", rel: "noopener noreferrer" }, ["Source on GitHub ", icon("external")])
      ])
    ]);

    const alternatives = decision.alternatives || [];
    const onlyMissing = !alternatives.length || alternatives.every(function (alt) {
      return isPlaceholder(alt.option) && isPlaceholder(alt.reason_rejected);
    });
    const altSection = el("section", { className: "detail-section" }, [
      el("h2", { text: "Rejected alternatives" }),
      onlyMissing ? el("p", { className: "muted italic", text: "No rejected alternative was recorded in this thread." })
        : el("div", { className: "alt-list" }, alternatives.map(function (alt) {
          const option = displayText(alt.option, "Option text missing");
          const reason = displayText(alt.reason_rejected, "No rejection reason was extracted for this option.");
          return el("div", { className: "alt-item" }, [
            el("span", { className: "alt-x", "aria-hidden": "true", text: "×" }),
            el("div", null, [el("p", { className: "alt-option", text: option }), el("p", { className: "alt-reason", text: reason })])
          ]);
        }))
    ]);

    const related = [];
    const rel = decision.related || {};
    [["superseded_by", "Superseded by a later ruling"], ["supersedes", "Replaces an earlier ruling"], ["adjusts", "Adjusts an earlier ruling"], ["adjusted_by", "Adjusted later by"]].forEach(function (pair) {
      if (rel[pair[0]]) related.push({ label: pair[1], item: rel[pair[0]] });
    });
    const lifecycleSection = el("section", { className: "detail-section" }, [
      el("h2", { text: "Lifecycle & cross-thread effect" }),
      decision.lifecycle_note ? el("p", { className: "lifecycle-note", text: decision.lifecycle_note }) : null,
      related.length ? el("div", { className: "related-list" }, related.map(function (entry) {
        return el("a", { className: "related-item", href: "/a/" + encodeURIComponent(analysisId) + "/decision/" + entry.item.id, "data-link": true }, [
          el("span", { className: "related-label", text: entry.label }),
          el("strong", { text: entry.item.title }),
          el("span", { className: "related-meta" }, [statusPill(entry.item.status), fmtDate(entry.item.date), el("span", { text: "Open decision →" })])
        ]);
      })) : null,
      (decision.timeline || []).length ? el("ol", { className: "timeline" }, decision.timeline.map(function (event) {
        return el("li", { className: "timeline-item " + (event.kind || "") }, [
          el("span", { className: "timeline-dot" }),
          el("div", null, [
            el("time", { text: fmtDate(event.date) }),
            el("p", { text: event.label }),
            event.url ? el("a", { href: event.url, target: "_blank", rel: "noopener noreferrer" }, ["Open source ", icon("external")]) : null
          ])
        ]);
      })) : null
    ]);

    const people = decision.people || [];
    const peopleSection = el("section", { className: "detail-section" }, [
      el("h2", { text: "People attribution" }),
      el("p", { className: "section-note", text: "The evidence author is taken from the exact matched GitHub comment. Other voices are counted from the same thread. Cypher does not guess support or opposition." }),
      el("div", { className: "people-row" }, people.map(function (person) {
        return el("span", { className: "person-chip" + (person.is_author ? " is-author" : ""), title: plural(person.comments, "contribution") + " in this thread" }, [
          avatar(person.login), el("strong", { text: person.login }), person.is_author ? el("span", { className: "chip-role", text: "Evidence author" }) : el("span", { className: "chip-count", text: String(person.comments) })
        ]);
      })),
      people.length ? null : el("p", { className: "muted italic", text: "No participant data was saved for this thread." })
    ]);

    const anchor = decision.code_anchor;
    const codeSection = anchor ? el("section", { className: "detail-section" }, [
      el("h2", { text: "Code anchor" }),
      el("div", { className: "code-anchor" }, [
        el("div", { className: "code-anchor-head" }, [
          el("span", { className: "file-icon" }, [icon("file")]),
          el("div", null, [el("strong", { text: anchor.filename }), el("span", { text: "Line " + anchor.line + " · " + anchor.additions + " additions, " + anchor.deletions + " deletions in this PR file" })]),
          el("a", { className: "btn btn-secondary btn-small", href: anchor.url, target: "_blank", rel: "noopener noreferrer" }, [icon("code"), el("span", { text: "Open anchored code" }), icon("external")])
        ]),
        anchor.snippet ? el("pre", { className: "code-snippet" }, [el("code", { text: anchor.snippet })]) : null,
        anchor.matched_terms && anchor.matched_terms.length ? el("div", { class: "term-row" }, [el("span", { class: "micro-note", text: "Matched:" })].concat(anchor.matched_terms.map(function (term) { return el("span", { className: "term-chip", text: term }); }))) : null
      ])
    ]) : el("section", { className: "detail-section" }, [
      el("h2", { text: "Code anchor" }),
      el("p", { className: "muted small", text: "No changed pull-request code line matched this ruling. Issue-only decisions stay anchored to their discussion evidence." })
    ]);

    const main = el("article", { className: "detail-main" }, [
      el("header", { className: "detail-head" }, [
        el("div", { className: "detail-status-row" }, [
          statusPill(decision.status),
          el("span", { className: "confidence-chip conf-" + decision.confidence_label }, [icon("shield"), Math.round(decision.confidence * 100) + "% confidence · " + decision.confidence_label]),
          decision.blind_recovered ? el("span", { className: "mini-badge" }, [icon("lock"), "Blind recovered"]) : null
        ]),
        el("h1", { text: decision.title }),
        el("p", { className: "detail-thread-line", text: decision.thread_kind_label + " #" + decision.thread_number + " · " + decision.thread_title })
      ]),
      el("section", { className: "detail-section" }, [
        el("h2", { text: "The reason" }),
        isPlaceholder(decision.reason)
          ? el("p", { className: "reason-text muted italic", text: "No summary could be extracted for this decision." })
          : el("p", { className: "reason-text", text: decision.reason })
      ]),
      quoteBox,
      altSection,
      lifecycleSection,
      codeSection,
      peopleSection
    ]);

    const score = Math.round((decision.confidence || 0) * 100);
    const gates = (decision.verifier && decision.verifier.gates) || [];
    const sourceButton = el("a", {
      className: "btn btn-primary btn-block", id: "view-source", href: decision.source_url, target: "_blank", rel: "noopener noreferrer",
      "aria-label": "View source on GitHub (opens in a new tab)"
    }, [icon("github"), el("span", { text: "View source" }), icon("external")]);

    const aside = el("aside", { className: "detail-aside" }, [
      el("section", { className: "panel ledger-card" }, [
        el("span", { className: "kicker", text: "Evidence ledger" }),
        el("h2", { text: "Primary source" }),
        el("p", { className: "panel-copy", text: "The exact GitHub comment or pull request description behind this record." }),
        sourceButton,
        el("dl", { className: "ledger-facts" }, [
          el("div", null, [el("dt", { text: "Author" }), el("dd", { text: decision.author })]),
          el("div", null, [el("dt", { text: "Date" }), el("dd", { text: fmtDate(decision.date) })]),
          el("div", null, [el("dt", { text: "Status" }), el("dd", { text: STATUS_META[decision.status] ? STATUS_META[decision.status].hint : "Unresolved" })]),
          el("div", null, [el("dt", { text: "Thread" }), el("dd", { text: threadLabel(decision.thread_kind, decision.thread_number) + " · " + decision.thread_state })]),
          el("div", null, [el("dt", { text: "Edited after fetch" }), el("dd", { class: decision.edited_after_fetch ? "warn-text" : "", text: decision.edited_after_fetch ? "Yes · updated " + fmtDateTime(decision.source_updated_at) : "No edit detected after fetch" })])
        ]),
        el("a", { className: "thread-link", href: decision.thread_url, target: "_blank", rel: "noopener noreferrer" }, ["Open the full thread ", icon("external")])
      ]),
      el("section", { className: "panel verifier-card" }, [
        el("span", { className: "kicker", text: "Evidence verifier gate" }),
        el("h2", { text: "Why this record is trusted" }),
        el("div", { className: "confidence-row" }, [
          el("strong", { text: score + "%" }),
          el("div", { className: "bar-track" }, [el("span", { className: "bar-fill conf-bg-" + decision.confidence_label, style: "width: " + score + "%" })]),
          el("span", { className: "confidence-label", text: decision.confidence_label })
        ]),
        el("ul", { className: "gate-list" }, gates.map(function (gate) {
          return el("li", { className: gate.passed ? "pass" : "skip" }, [
            el("span", { className: "gate-icon" }, [icon(gate.passed ? "check" : "x")]),
            el("div", null, [el("strong", { text: gate.name }), el("span", { text: gate.detail })])
          ]);
        })),
        el("p", { className: "micro-note", text: (decision.verifier && decision.verifier.method) || "Evidence gates only. No semantic judge and no embeddings." })
      ]),
      el("section", { className: "panel next-card" }, [
        el("span", { className: "kicker", text: "Put it to work" }),
        el("h2", { text: "Test a related proposal" }),
        el("p", { className: "panel-copy", text: "PR Radar compares a new idea with the rejected options in this analysis and shows the evidence." }),
        linkButton("Open PR Radar", "/a/" + encodeURIComponent(analysisId) + "?tab=radar", "btn-secondary btn-block", "radar", { "data-link": true })
      ])
    ]);

    app.replaceChildren(el("div", { className: "wrap page-pad" }, [
      el("a", { className: "back-link", href: backUrl, "data-link": true }, [icon("left"), "Back to decisions"]),
      el("div", { className: "detail-layout" }, [main, aside])
    ]));
    window.scrollTo(0, 0);
  }

  /* ------------------------------ Router & events ------------------------------ */

  let splashChecked = false;

  function route() {
    window.clearTimeout(pollTimer);
    pollTimer = null;
    const firstRoute = !splashChecked;
    const path = window.location.pathname;
    const nextParam = new URLSearchParams(window.location.search).get("next") || "";

    // The intro splash runs once per session before the first screen, including the login page.
    if (firstRoute) {
      splashChecked = true;
      showSplashIfNeeded();
    }

    if (path === "/forgot") {
      if (currentUser) {
        navigate(safeNext(nextParam));
        return;
      }
      renderForgot(nextParam);
      return;
    }

    if (path === "/login" || path === "/signup") {
      if (currentUser) {
        navigate(safeNext(nextParam));
        return;
      }
      renderAuth(path === "/signup" ? "signup" : "login", nextParam);
      return;
    }

    if (!currentUser) {
      const here = path + window.location.search;
      window.history.replaceState({}, "", "/login" + (here !== "/" ? "?next=" + encodeURIComponent(here) : ""));
      renderAuth("login", here);
      return;
    }

    const detail = /^\/a\/([^/]+)\/decision\/(\d+)\/?$/.exec(path);
    if (detail) {
      renderDetail(decodeURIComponent(detail[1]), detail[2]);
      return;
    }
    const analysis = /^\/a\/([^/]+)\/?$/.exec(path);
    if (analysis) {
      renderAnalysis(decodeURIComponent(analysis[1]));
      return;
    }
    const heroHash = window.location.hash;
    renderHome();
    if (heroHash === "#how" || heroHash === "#analyze") {
      window.setTimeout(function () {
        const target = document.getElementById(heroHash.slice(1));
        if (target) target.scrollIntoView();
      }, 60);
    }
  }

  document.addEventListener("click", function (event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[data-link]");
    if (!link) return;
    const href = link.getAttribute("href");
    if (!href || href.charAt(0) !== "/") return;
    event.preventDefault();
    navigate(href);
  });

  window.addEventListener("popstate", function () {
    route();
    window.scrollTo(0, 0);
  });

  // Resolve the session before the first route so the app never flashes protected pages.
  setupMobileMenu();
  updateAuthSlot();
  api("/api/auth/me").then(function (data) {
    currentUser = (data && data.user) || null;
  }).catch(function () {
    currentUser = null;
  }).then(function () {
    updateAuthSlot();
    route();
  });
})();
