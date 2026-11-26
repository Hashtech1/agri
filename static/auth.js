/* Account screens: sign in, create account, forgotten password, reset password.
   Talks to /api/auth/*. Rules shown here mirror the server, which stays the authority. */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const PANELS = ["about", "signin", "signup", "forgot", "reset"];
  const TITLES = {
    about: "About", signin: "Sign in", signup: "Create your account", forgot: "Reset your password", reset: "Choose a new password",
  };
  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  const state = { csrf: "", minLength: 8, ready: Promise.resolve(), resetToken: "" };

  /* ------------------------------------------------------------------ api */
  class ApiError extends Error {
    constructor(message, status, fields) { super(message); this.status = status; this.fields = fields || {}; }
  }

  async function call(path, { method = "GET", body } = {}) {
    const opts = { method, headers: {}, credentials: "same-origin" };
    if (method !== "GET") opts.headers["X-CSRF-Token"] = state.csrf;
    if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(path, opts); }
    catch { throw new ApiError("Cannot reach the server. Check your connection and try again.", 0); }
    let data = null;
    try { data = await res.json(); } catch { /* not JSON */ }
    if (!res.ok || !data || data.ok === false) {
      throw new ApiError((data && data.error) || "Something went wrong. Please try again.", res.status, data && data.fields);
    }
    return data;
  }

  async function refreshSession() {
    const me = await call("/api/auth/me");
    state.csrf = me.csrf;
    state.minLength = (me.policy && me.policy.min_length) || 8;
    return me;
  }

  /* ------------------------------------------------------------------ password rules (mirror of the server) */
  function evaluate(pw) {
    return [
      { id: "length", label: `At least ${state.minLength} characters`, met: pw.length >= state.minLength },
      { id: "upper", label: "An uppercase letter (A to Z)", met: /\p{Lu}/u.test(pw) },
      { id: "lower", label: "A lowercase letter (a to z)", met: /\p{Ll}/u.test(pw) },
      { id: "digit", label: "A number (0 to 9)", met: /[0-9]/.test(pw) },
      { id: "symbol", label: "A symbol (for example ! @ # $ %)", met: /[^\p{L}\p{N}\s]/u.test(pw) },
    ];
  }
  const LEVELS = ["", "Weak", "Fair", "Good", "Strong"];

  function bindPasswordWidget(prefix) {
    const input = $(`#${prefix}-password`);
    const list = $(`#${prefix}-rules`);
    const meter = $(`#${prefix}-meter`);
    const render = () => {
      const pw = input.value;
      const rules = evaluate(pw);
      list.replaceChildren(...rules.map((r) => {
        const li = document.createElement("li");
        li.className = r.met ? "met" : "";
        li.textContent = r.label;
        const sr = document.createElement("span");
        sr.className = "sr-only";
        sr.textContent = r.met ? " (done)" : " (not yet)";
        li.append(sr);
        return li;
      }));
      meter.hidden = pw.length === 0;
      if (pw.length) {
        const met = rules.filter((r) => r.met).length;
        const level = met === 5 ? (pw.length >= 12 ? 4 : 3) : met >= 3 ? 2 : 1;
        meter.dataset.level = level;
        $(".pw-level", meter).textContent = LEVELS[level];
      }
    };
    input.addEventListener("input", render);
    render();
    return render;
  }

  /* show / hide password */
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".pw-toggle");
    if (!btn) return;
    const input = document.getElementById(btn.getAttribute("aria-controls"));
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    btn.textContent = show ? "Hide" : "Show";
    btn.setAttribute("aria-pressed", show);
    btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
  });

  /* ------------------------------------------------------------------ form helpers */
  function clearErrors(form) {
    $$("[data-error-for]", form).forEach((p) => { p.hidden = true; p.textContent = ""; });
    $$("input", form).forEach((i) => i.removeAttribute("aria-invalid"));
    const top = $(".form-error", form);
    if (top) { top.hidden = true; top.textContent = ""; }
  }

  function showFieldErrors(form, fields, fallback) {
    clearErrors(form);
    let first = null;
    for (const [name, msg] of Object.entries(fields || {})) {
      const input = $(`[name="${name}"]`, form);
      const p = $(`[data-error-for="${name}"]`, form);
      if (p) { p.textContent = msg; p.hidden = false; }
      if (input) { input.setAttribute("aria-invalid", "true"); first = first || input; }
    }
    if (!first && fallback) {
      const top = $(".form-error", form);
      top.textContent = fallback; top.hidden = false;
    }
    if (first) first.focus();
  }

  async function submitWith(form, work) {
    const btn = $('button[type="submit"]', form);
    const idle = btn.textContent;
    btn.disabled = true; btn.textContent = "Please wait…";
    try { await state.ready; await work(); }
    catch (err) {
      if (err instanceof ApiError) showFieldErrors(form, err.fields, err.message);
      else { console.error(err); showFieldErrors(form, null, "Something went wrong. Please try again."); }
    } finally { btn.disabled = false; btn.textContent = idle; }
  }

  const val = (form, name) => $(`[name="${name}"]`, form).value;

  /* ------------------------------------------------------------------ views */
  function show(name, { notice } = {}) {
    PANELS.forEach((p) => { $(`[data-auth="${p}"]`).hidden = p !== name; });
    $("#boot").hidden = true;
    $("#auth-shell").hidden = false;
    $("#auth-shell").classList.toggle("about-mode", name === "about");
    document.querySelector(".auth-aside").hidden = name === "about";
    document.title = `${TITLES[name]} | Smart Agriculture`;

    const panel = $(`[data-auth="${name}"]`);
    $$("form", panel).forEach(clearErrors);

    if (name === "signin") {
      const n = $("#signin-notice");
      n.textContent = notice || ""; n.hidden = !notice;
    }
    if (name === "forgot") {
      $("#forgot-form").hidden = false;
      $("#forgot-sent").hidden = true;
      const fp = $("#fp-email");
      if (!fp.value) fp.value = $("#si-email").value;
    }
    const first = $("input:not([type=checkbox]):not([type=hidden])", panel);
    if (first && !first.closest("[hidden]")) first.focus();
  }

  function openPortal(user) {
    const path = user && ({
      farmer: "/farmer",
      super_admin: "/admin",
      expert: "/expert",
    })[user.role];
    if (!path) {
      show("signin", { notice: user
        ? "This account does not have portal access. Contact a Super Administrator."
        : "Sign in to continue." });
      return false;
    }
    location.replace(path);
    return true;
  }

  function route() {
    if (location.pathname === "/reset-password") return showReset();
    const name = location.hash.slice(1);
    show(PANELS.includes(name) && name !== "reset" ? name : "about");
  }

  function go(name) {
    history.pushState(null, "", `/#${name}`);
    route();
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-go]");
    if (btn) { e.preventDefault(); go(btn.dataset.go); }
  });
  window.addEventListener("popstate", route);
  window.addEventListener("hashchange", route);

  /* ------------------------------------------------------------------ sign in */
  const signinForm = $("#signin-form");
  signinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const errors = {};
    if (!val(signinForm, "email").trim()) errors.email = "Enter your email address.";
    if (!val(signinForm, "password")) errors.password = "Enter your password.";
    if (Object.keys(errors).length) return showFieldErrors(signinForm, errors);
    clearErrors(signinForm);
    submitWith(signinForm, async () => {
      const data = await call("/api/auth/login", { method: "POST", body: {
        email: val(signinForm, "email").trim(), password: val(signinForm, "password"),
        remember: $('[name="remember"]', signinForm).checked,
      } });
      state.csrf = data.csrf;
      openPortal(data.user);
    });
  });

  /* ------------------------------------------------------------------ create account */
  const signupForm = $("#signup-form");
  const renderSignupRules = bindPasswordWidget("su");
  signupForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const name = val(signupForm, "name").trim().replace(/\s+/g, " ");
    const email = val(signupForm, "email").trim();
    const pw = val(signupForm, "password");
    const errors = {};
    if (name.length < 2) errors.name = "Enter your full name (at least 2 characters).";
    if (!EMAIL_RE.test(email)) errors.email = "Enter a valid email address, for example name@example.com.";
    if (!evaluate(pw).every((r) => r.met)) errors.password = "Meet every rule in the checklist below.";
    if (val(signupForm, "confirm") !== pw) errors.confirm = "The passwords do not match.";
    if (Object.keys(errors).length) return showFieldErrors(signupForm, errors);
    clearErrors(signupForm);
    submitWith(signupForm, async () => {
      const data = await call("/api/auth/register", { method: "POST", body: {
        name, email, password: pw, confirm: val(signupForm, "confirm"), remember: true,
      } });
      state.csrf = data.csrf;
      openPortal(data.user);
      signupForm.reset(); renderSignupRules();
    });
  });

  /* ------------------------------------------------------------------ forgotten password */
  const forgotForm = $("#forgot-form");
  forgotForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const email = val(forgotForm, "email").trim();
    if (!EMAIL_RE.test(email)) return showFieldErrors(forgotForm, { email: "Enter a valid email address." });
    clearErrors(forgotForm);
    submitWith(forgotForm, async () => {
      const data = await call("/api/auth/forgot", { method: "POST", body: { email } });
      $("#forgot-sent-text").textContent = data.message;
      const box = $("#dev-link-box");
      box.hidden = !data.dev_reset_link;
      if (data.dev_reset_link) { const a = $("#dev-link"); a.href = data.dev_reset_link; a.textContent = data.dev_reset_link; }
      forgotForm.hidden = true;
      $("#forgot-sent").hidden = false;
      $("#h-forgot-sent").focus();
    });
  });

  /* ------------------------------------------------------------------ choose a new password */
  const resetForm = $("#reset-form");
  const renderResetRules = bindPasswordWidget("rs");

  async function showReset() {
    state.resetToken = new URLSearchParams(location.search).get("token") || "";
    show("reset");
    let valid = false;
    if (state.resetToken) {
      try { valid = (await call(`/api/auth/reset-check?token=${encodeURIComponent(state.resetToken)}`)).valid; } catch { valid = false; }
    }
    resetForm.hidden = !valid;
    $("#reset-bad").hidden = valid;
    (valid ? $("#rs-password") : $("#h-reset-bad")).focus();
  }

  resetForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const pw = val(resetForm, "password");
    const errors = {};
    if (!evaluate(pw).every((r) => r.met)) errors.password = "Meet every rule in the checklist below.";
    if (val(resetForm, "confirm") !== pw) errors.confirm = "The passwords do not match.";
    if (Object.keys(errors).length) return showFieldErrors(resetForm, errors);
    clearErrors(resetForm);
    submitWith(resetForm, async () => {
      try {
        const data = await call("/api/auth/reset", { method: "POST", body: {
          token: state.resetToken, password: pw, confirm: val(resetForm, "confirm"),
        } });
        state.csrf = data.csrf;
        resetForm.reset(); renderResetRules();
        history.replaceState(null, "", "/#signin");
        show("signin", { notice: data.message });
      } catch (err) {
        if (err instanceof ApiError && !Object.keys(err.fields).length && err.status === 400) {
          resetForm.hidden = true; $("#reset-bad").hidden = false; $("#h-reset-bad").focus();
        } else throw err;
      }
    });
  });

  /* ------------------------------------------------------------------ start */
  async function boot() {
    $("#boot-retry").hidden = true;
    $("#boot-text").textContent = "Loading…";
    try {
      const me = await refreshSession();
      state.ready = Promise.resolve();
      if (location.pathname === "/reset-password") return showReset();
      if (me.authenticated || !me.auth_required) return openPortal(me.user);
      route();
    } catch (err) {
      $("#boot-text").textContent = err.message;
      $("#boot-retry").hidden = false;
    }
  }
  $("#boot-retry").addEventListener("click", boot);
  boot();
})();
