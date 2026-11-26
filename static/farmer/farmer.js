/* Farmer Portal front end. Plain JavaScript, no build step. English and Kinyarwanda.
   Every visible string goes through t(); every piece of user text goes through esc(). */
(() => {
"use strict";

// ====================================================================== language
const I18N = window.AGRI_I18N || { rw: {}, patterns: [] };
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } } };
let lang = store.get("agri.lang") === "rw" ? "rw" : "en";

function t(key, p) {
  let s = (lang === "rw" && I18N.rw[key]) || key;
  if (p) s = s.replace(/\{(\w+)\}/g, (m, k) => (p[k] !== undefined ? p[k] : m));
  return s;
}
/** Messages that come from the server are English. Translate the known ones. */
function tErr(msg) {
  if (lang !== "rw" || !msg) return msg;
  if (I18N.rw[msg]) return I18N.rw[msg];
  for (const [re, fn] of I18N.patterns || []) { const m = String(msg).match(re); if (m) return fn(...m.slice(1)); }
  return msg;
}
const RW_MONTHS = ["Mutarama", "Gashyantare", "Werurwe", "Mata", "Gicurasi", "Kamena", "Nyakanga", "Kanama", "Nzeri", "Ukwakira", "Ugushyingo", "Ukuboza"];
const RW_DAYS = ["Ku cyumweru", "Kuwa mbere", "Kuwa kabiri", "Kuwa gatatu", "Kuwa kane", "Kuwa gatanu", "Kuwa gatandatu"];
const EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// ====================================================================== helpers
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
const tc = (s) => (s ? t(cap(s)) : ""); // translate a stored value such as "growing" or "loam"
const normKey = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
const num = (v, d = 1) => (v === null || v === undefined || v === "" ? "" : Number(v).toLocaleString(lang === "rw" ? "en" : "en", { maximumFractionDigits: d }));
const todayISO = () => { const x = new Date(); return new Date(x.getTime() - x.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const addDays = (iso, n) => { const d = new Date(iso + "T00:00:00"); d.setDate(d.getDate() + n); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const fmtDate = (iso) => {
  if (!iso) return "";
  const d = new Date(String(iso).slice(0, 10) + "T00:00:00");
  return `${d.getDate()} ${(lang === "rw" ? RW_MONTHS : EN_MONTHS)[d.getMonth()]} ${d.getFullYear()}`;
};
const longToday = () => { const d = new Date(); return lang === "rw" ? `${RW_DAYS[d.getDay()]}, ${d.getDate()} ${RW_MONTHS[d.getMonth()]}`
  : d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }); };
const diffDays = (iso) => Math.round((new Date(iso + "T00:00:00") - new Date(todayISO() + "T00:00:00")) / 864e5);
const rel = (iso) => { const n = diffDays(iso); return n === 0 ? t("today") : n === 1 ? t("tomorrow") : n === -1 ? t("yesterday") : n > 0 ? t("in {n} days", { n }) : t("{n} days ago", { n: -n }); };

const ICONS = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10", farm: "M3 7l6-3 6 3 6-3v13l-6 3-6-3-6 3zM9 4v13M15 7v13",
  sprout: "M12 21v-8M12 13c0-4 3-6 7-6 0 4-3 6-7 6zM12 15c0-3-2-5-6-5 0 3 2 5 6 5z",
  camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 100-8 4 4 0 000 8z", tasks: "M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2",
  growth: "M3 20h18M6 20v-6M12 20V9M18 20V4", basket: "M4 10h16l-2 10H6zM8 10l3-6M16 10l-3-6",
  bulb: "M9 18h6M10 21h4M12 3a6 6 0 00-4 10.5V15h8v-1.5A6 6 0 0012 3z", report: "M5 4h14v16H5zM9 9h6M9 13h6M9 17h3",
  clock: "M12 7v5l3 2M12 3a9 9 0 100 18 9 9 0 000-18z", bell: "M6 16v-5a6 6 0 1112 0v5l2 2H4zM10 21h4",
  plus: "M12 5v14M5 12h14", more: "M5 12h.01M12 12h.01M19 12h.01", out: "M9 4H5v16h4M16 8l4 4-4 4M20 12H9",
  check: "M5 12l4 4 10-10", user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0", leaf: "M5 19c0-9 5-14 15-14 0 9-5 14-15 14zM5 19l7-7",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", book: "M4 5a2 2 0 012-2h13v16H6a2 2 0 00-2 2zM4 19V5M9 7h6",
};
const icon = (n) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[n] || ""}"/></svg>`;

const state = { user: null, csrf: "", policy: { min_length: 10 }, meta: null, catalog: [], farms: [], crops: [], profile: {}, unread: 0, config: {} };

class ApiError extends Error { constructor(msg, status, fields) { super(msg); this.status = status; this.fields = fields || {}; } }

async function api(path, { method = "GET", body, form } = {}) {
  const opts = { method, headers: { "X-Lang": lang }, credentials: "same-origin" };
  if (method !== "GET") opts.headers["X-CSRF-Token"] = state.csrf;
  if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
  if (form) opts.body = form;
  let res;
  try { res = await fetch(path, opts); } catch { throw new ApiError(t("No connection. Check your internet and try again."), 0); }
  let data = {};
  try { data = await res.json(); } catch { /* not JSON */ }
  if (data.csrf) state.csrf = data.csrf;
  if (path.startsWith("/api/auth/") && data.user && typeof data.user === "object") state.user = data.user;
  if (!res.ok || data.ok === false) {
    if (res.status === 401 && state.user) { state.user = null; showAuth("signin"); toast(t("Your session ended. Please sign in again."), "bad"); }
    const fields = {}; Object.entries(data.fields || {}).forEach(([k, v]) => { fields[k] = tErr(v); });
    throw new ApiError(tErr(data.error) || t("Something went wrong. Please try again."), res.status, fields);
  }
  return data;
}

function toast(msg, kind = "") {
  const box = $("#toast"), el = document.createElement("div");
  el.textContent = msg; if (kind) el.className = kind; box.appendChild(el);
  setTimeout(() => el.remove(), kind === "bad" ? 6000 : 3500);
}

// ---------- form fields ----------
function fieldHTML(f, value) {
  const id = "f-" + f.name, v = value ?? f.default ?? "";
  const label = `<label for="${id}">${esc(t(f.label))}${f.required ? "" : ` <span class="opt">(${esc(t("optional"))})</span>`}</label>`;
  const hint = f.hint ? `<p class="hint" id="${id}-h">${esc(t(f.hint, f.hintParams))}</p>` : "";
  const err = `<p class="err" data-err="${esc(f.name)}" role="alert"></p>`;
  const common = `id="${id}" name="${esc(f.name)}" ${f.required ? "required" : ""} ${f.autocomplete ? `autocomplete="${f.autocomplete}"` : ""}`;
  if (f.type === "checkbox") return `<label class="check"><input type="checkbox" name="${esc(f.name)}" ${v ? "checked" : ""}> ${esc(t(f.label))}</label>`;
  let control;
  if (f.type === "select") {
    control = `<select ${common}>${f.required ? "" : `<option value="">${esc(t("None"))}</option>`}${(f.options || []).map(([val, lab]) =>
      `<option value="${esc(val)}" ${String(val) === String(v) ? "selected" : ""}>${esc(f.rawOptions ? lab : t(lab))}</option>`).join("")}</select>`;
  } else if (f.type === "textarea") {
    control = `<textarea ${common} maxlength="500" rows="3">${esc(v)}</textarea>`;
  } else if (f.type === "password") {
    control = `<div class="pw"><input ${common} type="password" value="" minlength="${state.policy.min_length}"><button type="button" data-toggle-pw>${esc(t("Show"))}</button></div>`;
  } else {
    const extra = ["step", "min", "max", "list", "inputmode"].map((k) => (f[k] !== undefined ? `${k}="${esc(f[k])}"` : "")).join(" ");
    const ph = f.placeholder ? `placeholder="${esc(t(f.placeholder))}"` : "";
    control = `<input ${common} type="${f.type || "text"}" value="${esc(v)}" ${extra} ${ph}>`;
  }
  return `<div class="field">${label}${control}${hint}${err}</div>`;
}
function showErrors(form, e) {
  $$(".field", form).forEach((f) => f.classList.remove("bad"));
  $$("[data-err]", form).forEach((p) => (p.textContent = ""));
  let first = null;
  Object.entries(e.fields || {}).forEach(([name, msg]) => {
    const p = $(`[data-err="${CSS.escape(name)}"]`, form);
    if (p) { p.textContent = msg; p.closest(".field")?.classList.add("bad"); first = first || p.closest(".field")?.querySelector("input,select,textarea"); }
  });
  if (first) first.focus();
  return Boolean(first);
}
function readForm(form) {
  const out = {};
  new FormData(form).forEach((v, k) => { out[k] = typeof v === "string" ? v.trim() : v; });
  $$("input[type=checkbox]", form).forEach((c) => { out[c.name] = c.checked; });
  return out;
}
document.addEventListener("click", (ev) => {
  const tg = ev.target.closest("[data-toggle-pw]");
  if (!tg) return;
  const input = tg.previousElementSibling, show = input.type === "password";
  input.type = show ? "text" : "password"; tg.textContent = show ? t("Hide") : t("Show");
});

// ---------- modal ----------
let lastFocus = null;
function closeModal() { const m = $("#modal"); m.hidden = true; m.innerHTML = ""; lastFocus?.focus?.(); }
function openModal(html) {
  lastFocus = document.activeElement;
  const m = $("#modal");
  m.innerHTML = `<div class="box" role="dialog" aria-modal="true">${html}</div>`; m.hidden = false;
  m.onclick = (e) => { if (e.target === m) closeModal(); };
  $("input:not([type=hidden]),select,textarea,button.btn", m)?.focus();
  return m;
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) closeModal(); });

function openForm({ title, fields, values = {}, submit = "Save", onSubmit, onOpen }) {
  const m = openModal(`<h2>${esc(t(title))}</h2><form novalidate>${fields.map((f) => fieldHTML(f, values[f.name])).join("")}
    <div class="alert" data-form-err hidden></div>
    <div class="actions"><button type="button" class="btn ghost" data-cancel>${esc(t("Cancel"))}</button><button class="btn" type="submit">${esc(t(submit))}</button></div></form>`);
  const form = $("form", m);
  $("[data-cancel]", m).onclick = closeModal;
  onOpen?.(form);
  form.onsubmit = async (e) => {
    e.preventDefault();
    const btn = $("button[type=submit]", form), box = $("[data-form-err]", form);
    box.hidden = true; btn.disabled = true;
    try { await onSubmit(readForm(form)); closeModal(); }
    catch (err) {
      if (!(err instanceof ApiError)) throw err;
      if (!showErrors(form, err) || err.status !== 400) { box.textContent = err.message; box.hidden = false; }
    } finally { btn.disabled = false; }
  };
}
function confirmBox(message, label = "Delete") {
  return new Promise((resolve) => {
    const m = openModal(`<h2>${esc(t("Are you sure?"))}</h2><p>${esc(message)}</p><div class="actions"><button class="btn ghost" data-no>${esc(t("Cancel"))}</button><button class="btn danger" data-yes>${esc(t(label))}</button></div>`);
    $("[data-no]", m).onclick = () => { closeModal(); resolve(false); };
    $("[data-yes]", m).onclick = () => { closeModal(); resolve(true); };
  });
}

// ---------- language switch ----------
const langSwitch = () => `<div class="lang" role="group" aria-label="${esc(t("Language"))}">
  <button type="button" data-lang="en" aria-pressed="${lang === "en"}" lang="en">English</button><button type="button" data-lang="rw" aria-pressed="${lang === "rw"}" lang="rw">Kinyarwanda</button></div>`;
async function setLang(next) {
  if (next === lang) return;
  lang = next; store.set("agri.lang", next); document.documentElement.lang = next;
  if (state.user) {
    api("/api/farmer/profile", { method: "PUT", body: { ...state.profile, language: next } }).then(() => { state.profile.language = next; }).catch(() => {});
    state.catalog = []; await loadCatalog(); buildShell(); route(true);
  } else if (location.pathname.replace(/\/$/, "") === "/farmer/reset") { startFromUrl(); }
  else routeAuth();
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-lang]"); if (b) setLang(b.dataset.lang); });

// ====================================================================== sign in / create account / reset
const authEl = () => $("#auth");

function showAuth(mode = "signin", opts = {}) {
  $("#app").hidden = true; $("#boot").hidden = true; authEl().hidden = false;
  document.documentElement.lang = lang;
  document.title = { signin: t("Sign in"), signup: t("Create account"), forgot: t("Forgot your password?"), reset: t("Choose a new password") }[mode] + " · " + t("Farmer Portal");
  const tabs = mode === "signin" || mode === "signup"
    ? `<nav class="seg" aria-label="${esc(t("Account"))}"><a href="#/signin" ${mode === "signin" ? 'aria-current="page"' : ""}>${esc(t("Sign in"))}</a><a href="#/signup" ${mode === "signup" ? 'aria-current="page"' : ""}>${esc(t("Create account"))}</a></nav>` : "";
  const closed = state.config.registration_open === false;
  const banner = state.config.announcement ? `<div class="banner">${esc(state.config.announcement)}</div>` : "";
  const forms = {
    signin: `<h2>${esc(t("Welcome back"))}</h2><p class="muted">${esc(t("Sign in to see your farms, tasks and plant checks."))}</p>
      <form id="f-auth" novalidate>${fieldHTML({ name: "email", label: "Email", type: "email", required: true, autocomplete: "email" })}
      ${fieldHTML({ name: "password", label: "Password", type: "password", required: true, autocomplete: "current-password" })}
      <label class="check"><input type="checkbox" name="remember" checked> ${esc(t("Keep me signed in on this device"))}</label>
      <div class="alert" data-form-err hidden></div><button class="btn block" type="submit">${esc(t("Sign in"))}</button></form>
      <div class="links"><a href="#/forgot">${esc(t("Forgot your password?"))}</a><a href="#/signup">${esc(t("New here? Create an account"))}</a></div>`,
    signup: closed ? `<h2>${esc(t("Create your farmer account"))}</h2><div class="alert info">${esc(t("New registrations are closed right now. Please try again later."))}</div><div class="links"><a href="#/signin">${esc(t("I already have an account"))}</a></div>` :
      `<h2>${esc(t("Create your farmer account"))}</h2><p class="muted">${esc(t("Free. It takes a minute, and your records stay private to you."))}</p>
      <form id="f-auth" novalidate>${fieldHTML({ name: "name", label: "Full name", required: true, autocomplete: "name" })}
      ${fieldHTML({ name: "email", label: "Email", type: "email", required: true, autocomplete: "email" })}
      <div class="row2">${fieldHTML({ name: "phone", label: "Phone", type: "tel", autocomplete: "tel", placeholder: "+250 788 123 456" })}
      ${fieldHTML({ name: "district", label: "District or area", placeholder: "e.g. Musanze" })}</div>
      ${fieldHTML({ name: "password", label: "Password", type: "password", required: true, autocomplete: "new-password", hint: "At least {n} characters. A short sentence works well.", hintParams: { n: state.policy.min_length } })}
      ${fieldHTML({ name: "confirm", label: "Repeat password", type: "password", required: true, autocomplete: "new-password" })}
      <div class="alert" data-form-err hidden></div><button class="btn block" type="submit">${esc(t("Create account"))}</button></form>
      <div class="links"><a href="#/signin">${esc(t("I already have an account"))}</a></div>`,
    forgot: `<h2>${esc(t("Reset your password"))}</h2><p class="muted">${esc(t("Enter your email and we will send you a link to choose a new password."))}</p>
      <form id="f-auth" novalidate>${fieldHTML({ name: "email", label: "Email", type: "email", required: true, autocomplete: "email" })}
      <div class="alert" data-form-err hidden></div><div class="alert ok" data-form-ok hidden></div>
      <button class="btn block" type="submit">${esc(t("Send reset link"))}</button></form>
      <p class="alert info" data-dev hidden></p><div class="links"><a href="#/signin">${esc(t("Back to sign in"))}</a></div>`,
    reset: `<h2>${esc(t("Choose a new password"))}</h2><p class="muted">${esc(t("Pick a password you have not used on this account before."))}</p>
      <form id="f-auth" novalidate>${fieldHTML({ name: "password", label: "New password", type: "password", required: true, autocomplete: "new-password", hint: "At least {n} characters.", hintParams: { n: state.policy.min_length } })}
      ${fieldHTML({ name: "confirm", label: "Repeat new password", type: "password", required: true, autocomplete: "new-password" })}
      <div class="alert" data-form-err hidden></div><button class="btn block" type="submit">${esc(t("Save new password"))}</button></form>`,
    badlink: `<h2>${esc(t("This link has expired"))}</h2><p class="muted">${esc(t("Reset links work once and for a short time. Ask for a new one."))}</p>
      <p style="margin-top:18px"><a class="btn" href="/farmer#/forgot">${esc(t("Send a new link"))}</a></p>`,
  };
  authEl().innerHTML = `<div class="auth">
    <section class="auth-hero scene"><span class="orb" aria-hidden="true"></span><div class="rows" aria-hidden="true"></div>
      <div class="on-scene"><div class="brand"><span class="mark">${icon("leaf")}</span> ${esc(t("Farmer Portal"))}</div>
        <h1>${esc(t("Know your fields. Catch problems early."))}</h1>
        <p class="lead">${esc(t("Keep your farms, crops and tasks in one place, and check a sick leaf with your phone camera."))}</p></div>
      <div class="on-scene bottom"><ul class="facts"><li>${icon("camera")} ${esc(t("Photo check for 10 common crop problems"))}</li><li>${icon("tasks")} ${esc(t("Reminders for tasks and harvest dates"))}</li><li>${icon("shield")} ${esc(t("Your records are private to your account"))}</li></ul></div>
    </section>
    <section class="auth-panel"><div class="auth-card">${langSwitch()}${banner}${tabs}${forms[opts.bad ? "badlink" : mode]}</div></section></div>`;
  const form = $("#f-auth");
  if (!form) return;
  form.onsubmit = (e) => { e.preventDefault(); submitAuth(mode, form, opts); };
  $("input", form)?.focus();
}

async function submitAuth(mode, form, opts) {
  const btn = $("button[type=submit]", form), box = $("[data-form-err]", form), data = readForm(form);
  box.hidden = true; $$(".field", form).forEach((f) => f.classList.remove("bad")); $$("[data-err]", form).forEach((p) => (p.textContent = ""));
  btn.disabled = true; const label = btn.textContent; btn.textContent = t("Please wait…");
  try {
    if (mode === "signin") {
      await api("/api/auth/login", { method: "POST", body: { email: data.email, password: data.password, remember: data.remember } });
      await enterApp();
    } else if (mode === "signup") {
      await api("/api/auth/register", { method: "POST", body: { name: data.name, email: data.email, password: data.password, confirm: data.confirm, remember: true } });
      try { await api("/api/farmer/profile", { method: "PUT", body: { phone: data.phone, district: data.district, language: lang, notify_email: true, notify_sms: Boolean(data.phone) } }); } catch { /* optional */ }
      await enterApp(true);
    } else if (mode === "forgot") {
      const r = await api("/api/auth/forgot", { method: "POST", body: { email: data.email } });
      const ok = $("[data-form-ok]", form); ok.textContent = tErr(r.message); ok.hidden = false;
      if (r.dev_reset_link) { const p = $("[data-dev]"); p.innerHTML = `${esc(t("Demo mode:"))} <a href="${esc(r.dev_reset_link)}">${esc(t("open the reset link"))}</a>`; p.hidden = false; }
    } else if (mode === "reset") {
      await api("/api/auth/reset", { method: "POST", body: { token: opts.token, password: data.password, confirm: data.confirm } });
      history.replaceState(null, "", "/farmer#/signin"); showAuth("signin"); toast(t("Password changed. Sign in with your new password."));
    }
  } catch (err) {
    if (!(err instanceof ApiError)) throw err;
    if (!showErrors(form, err) || err.status !== 400) { box.textContent = err.message; box.hidden = false; }
  } finally { btn.disabled = false; btn.textContent = label; }
}

async function startFromUrl() {
  try { const c = await api(`/api/public-config`); state.config = c; if (!store.get("agri.lang") && c.default_language) { lang = c.default_language; } } catch { /* the page still works */ }
  const me = await api("/api/auth/me");
  state.csrf = me.csrf; state.policy = me.policy || state.policy; state.user = me.user;
  if (location.pathname.replace(/\/$/, "") === "/farmer/reset") {
    const token = new URLSearchParams(location.search).get("token") || "";
    let valid = false;
    if (token) { try { valid = (await api(`/api/auth/reset-check?token=${encodeURIComponent(token)}`)).valid; } catch { /* */ } }
    return showAuth("reset", { token, bad: !valid });
  }
  if (state.user) return enterApp();
  routeAuth();
}
function routeAuth() {
  const m = (location.hash.match(/^#\/(signin|signup|forgot)/) || [])[1];
  showAuth(m || "signin");
}

// ====================================================================== app shell + router
const NAV = [
  { id: "dashboard", label: "Home", icon: "home", group: "Farm" },
  { id: "farms", label: "My farms", icon: "farm", group: "Farm" },
  { id: "crops", label: "My crops", icon: "sprout", group: "Farm" },
  { id: "activities", label: "Tasks", icon: "tasks", group: "Farm" },
  { id: "growth", label: "Growth notes", icon: "growth", group: "Farm" },
  { id: "harvests", label: "Harvests", icon: "basket", group: "Farm" },
  { id: "diagnose", label: "Diagnose a plant", icon: "camera", group: "Plant health" },
  { id: "history", label: "Past diagnoses", icon: "clock", group: "Plant health" },
  { id: "advisor", label: "Crop advisor", icon: "bulb", group: "Plant health" },
  { id: "learn", label: "Farming tips", icon: "book", group: "Plant health" },
  { id: "reports", label: "Reports", icon: "report", group: "Records" },
];
const PRIMARY = ["dashboard", "crops", "diagnose", "activities"];
const VIEWS = {};
const ui = { cropStatus: "", taskTab: "open", farmFilter: "", cropFilter: "", year: new Date().getFullYear() };

function buildShell() {
  const groups = [...new Set(NAV.map((n) => n.group))];
  $("#rail").innerHTML = `<div class="brand"><span class="mark">${icon("leaf")}</span> ${esc(t("Farmer Portal"))}</div>` +
    groups.map((g) => `<h5>${esc(t(g))}</h5>` + NAV.filter((n) => n.group === g).map((n) => `<a href="#/${n.id}" data-nav="${n.id}">${icon(n.icon)} ${esc(t(n.label))}</a>`).join("")).join("");
  $("#topbar").innerHTML = `<div class="brand"><span class="mark">${icon("leaf")}</span> ${esc(t("Farmer Portal"))}</div><h2 id="page-title"></h2>
    <div class="top-actions">${langSwitch()}<a class="icon-btn" href="#/notifications" aria-label="${esc(t("Notifications"))}" data-nav="notifications">${icon("bell")}<span class="dot" id="badge" hidden></span></a>
    <a class="icon-btn" href="#/profile" aria-label="${esc(t("My profile"))}" data-nav="profile">${esc((state.user?.name || "?").charAt(0).toUpperCase())}</a></div>`;
  const tab = (n) => `<a href="#/${n.id}" data-nav="${n.id}" ${n.id === "diagnose" ? 'class="go"' : ""}>${icon(n.icon)}<span>${esc(n.id === "diagnose" ? t("Diagnose") : t(n.label.replace("My ", "").replace(/^./, (c) => c.toUpperCase())) )}</span></a>`;
  $("#tabbar").innerHTML = PRIMARY.map((id) => tab(NAV.find((n) => n.id === id))).join("") + `<button type="button" id="more-btn" aria-haspopup="dialog">${icon("more")}<span>${esc(t("More"))}</span></button>`;
  const rest = NAV.filter((n) => !PRIMARY.includes(n.id));
  $("#more").innerHTML = `<div role="dialog" aria-label="${esc(t("More"))}">${rest.map((n) => `<a href="#/${n.id}" data-nav="${n.id}">${icon(n.icon)} ${esc(t(n.label))}</a>`).join("")}
    <a href="#/notifications" data-nav="notifications">${icon("bell")} ${esc(t("Notifications"))}</a><a href="#/profile" data-nav="profile">${icon("user")} ${esc(t("My profile"))}</a>
    <button type="button" data-signout>${icon("out")} ${esc(t("Sign out"))}</button></div>`;
  $("#more-btn").onclick = () => { $("#more").hidden = false; };
  $("#more").onclick = (e) => { if (e.target.id === "more" || e.target.closest("a")) $("#more").hidden = true; };
  $$("[data-signout]").forEach((b) => (b.onclick = signOut));
}
async function signOut() {
  try { await api("/api/auth/logout", { method: "POST" }); } catch { /* ignore */ }
  state.user = null; history.replaceState(null, "", "/farmer#/signin"); showAuth("signin");
}
function updateBadge() { const b = $("#badge"); if (!b) return; b.hidden = !state.unread; b.textContent = state.unread > 9 ? "9+" : state.unread; }
async function refreshBadge() { try { state.unread = (await api("/api/farmer/notifications")).unread; updateBadge(); } catch { /* ignore */ } }

async function loadCatalog() {
  try { state.catalog = (await api("/api/farmer/catalog/crops")).items; } catch { state.catalog = state.catalog || []; }
  let dl = $("#crop-list");
  if (!dl) { dl = document.createElement("datalist"); dl.id = "crop-list"; document.body.appendChild(dl); }
  // the stored value is always the English name; the label shows the Kinyarwanda name
  dl.innerHTML = state.catalog.map((c) => `<option value="${esc(c.name_en)}" label="${esc(c.name)}"></option>`).join("");
}
function cropName(text) {
  const k = normKey(text), hit = state.catalog.find((c) => normKey(c.name_en) === k || normKey(c.key) === k);
  return hit ? hit.name : cap(String(text || ""));
}
async function loadRefs() {
  const [farms, crops] = await Promise.all([api("/api/farmer/farms"), api("/api/farmer/crops")]);
  state.farms = farms.items; state.crops = crops.items;
  if (!state.meta) { try { state.meta = await api("/api/meta"); } catch { state.meta = { crops: [], max_upload_mb: 8 }; } }
  if (!state.catalog.length) await loadCatalog();
}
async function enterApp(isNew = false) {
  authEl().hidden = true; $("#boot").hidden = true; $("#app").hidden = false;
  try { state.profile = (await api("/api/farmer/profile")).profile; } catch { state.profile = {}; }
  if (!isNew && state.profile.language && state.profile.language !== lang) { lang = state.profile.language; store.set("agri.lang", lang); }
  document.documentElement.lang = lang;
  await loadRefs();
  buildShell();
  if (!location.hash || /^#\/(signin|signup|forgot)/.test(location.hash) || location.pathname !== "/farmer") history.replaceState(null, "", "/farmer#/dashboard");
  if (isNew) history.replaceState(null, "", "/farmer#/dashboard");
  route();
}
function rerender() { return route(true); }

async function route(keepScroll) {
  if (!state.user) return routeAuth();
  const [name, arg] = (location.hash.replace(/^#\//, "") || "dashboard").split("/");
  const known = VIEWS[name] ? name : "dashboard";
  const nav = NAV.find((n) => n.id === known);
  $$("[data-nav]").forEach((a) => (a.getAttribute("data-nav") === known ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  const title = t(nav ? nav.label : { notifications: "Notifications", profile: "My profile" }[known]);
  $("#page-title").textContent = title; document.title = `${title} · ${t("Farmer Portal")}`;
  const el = $("#view");
  try { await VIEWS[known](el, arg); }
  catch (err) {
    if (!(err instanceof ApiError)) { console.error(err); }
    el.innerHTML = `<div class="empty"><h2>${esc(t("We could not load this page"))}</h2><p>${esc(err.message || t("Please try again."))}</p><button class="btn" id="retry">${esc(t("Try again"))}</button></div>`;
    $("#retry").onclick = () => route();
  }
  if (!keepScroll) { window.scrollTo(0, 0); el.focus({ preventScroll: true }); }
  if (known !== "notifications") refreshBadge();
}
window.addEventListener("hashchange", () => (state.user ? route() : routeAuth()));

// ====================================================================== shared view helpers
const head = (title, sub = "", action = "") => `<div class="page-head"><div><h1>${esc(t(title))}</h1>${sub ? `<p>${esc(t(sub))}</p>` : ""}</div>${action}</div>`;
const addBtn = (label, attr) => `<button class="btn" ${attr}>${icon("plus")} ${esc(t(label))}</button>`;
const empty = (title, text, btn = "") => `<div class="empty"><h2>${esc(t(title))}</h2><p>${esc(t(text))}</p>${btn}</div>`;
const statusChip = (s) => `<span class="chip ${{ growing: "", planned: "blue", harvested: "grey", failed: "bad" }[s] || ""}">${esc(tc(s))}</span>`;
const farmOptions = () => state.farms.map((f) => [f.id, f.name]);
const cropOptions = () => state.crops.map((c) => [c.id, `${cropName(c.crop)} (${c.farm_name})`]);
const banner = (text) => (text ? `<div class="banner">${esc(text)}</div>` : "");
function on(root, attr, fn) { $$(`[${attr}]`, root).forEach((b) => (b.onclick = () => fn(b.getAttribute(attr), b))); }
const need = (el, what, route, label) => { el.innerHTML = head(what.title) + empty(what.empty, what.text, `<a class="btn" href="${route}">${esc(t(label))}</a>`); };

// ---------- field sets ----------
const SOIL = ["clay", "loam", "sandy", "silt", "peat", "other"].map((s) => [s, cap(s)]);
const WATER = ["rain-fed", "irrigated", "river or stream", "borehole or well", "other"].map((s) => [s, cap(s)]);
const farmFields = () => [
  { name: "name", label: "Farm name", required: true, placeholder: "e.g. Hillside plot" },
  { name: "district", label: "District" }, { name: "sector", label: "Sector or village" },
  { name: "size_ha", label: "Size (hectares)", type: "number", step: "any", min: 0, inputmode: "decimal", hint: "1 hectare = 10,000 square metres." },
  { name: "soil_type", label: "Soil type", type: "select", options: SOIL }, { name: "water_source", label: "Water source", type: "select", options: WATER },
  { name: "notes", label: "Notes", type: "textarea" },
];
const cropFields = () => [
  { name: "farm_id", label: "Farm", type: "select", required: true, options: farmOptions(), rawOptions: true },
  { name: "crop", label: "Crop", required: true, list: "crop-list", placeholder: "Start typing, e.g. Maize" },
  { name: "variety", label: "Variety" }, { name: "area_ha", label: "Area planted (hectares)", type: "number", step: "any", min: 0 },
  { name: "planting_date", label: "Planting date", type: "date", required: true, default: todayISO() },
  { name: "expected_harvest_date", label: "Expected harvest date", type: "date" },
  { name: "status", label: "Status", type: "select", required: true, default: "growing", options: [["planned", "Planned"], ["growing", "Growing"], ["harvested", "Harvested"], ["failed", "Failed"]] },
  { name: "notes", label: "Notes", type: "textarea" },
];
const activityFields = () => [
  { name: "farm_id", label: "Farm", type: "select", required: true, options: farmOptions(), rawOptions: true },
  { name: "planting_id", label: "Crop", type: "select", options: cropOptions(), rawOptions: true },
  { name: "type", label: "Type of task", type: "select", required: true, default: "watering", options: ["watering", "fertilising", "weeding", "spraying", "pruning", "planting", "harvesting", "other"].map((s) => [s, cap(s)]) },
  { name: "title", label: "What needs doing", required: true, placeholder: "e.g. Weed the maize rows" },
  { name: "due_date", label: "Due date", type: "date", required: true, default: todayISO() }, { name: "notes", label: "Notes", type: "textarea" },
];
const growthFields = () => [
  { name: "planting_id", label: "Crop", type: "select", required: true, options: cropOptions(), rawOptions: true },
  { name: "recorded_on", label: "Date", type: "date", required: true, default: todayISO() },
  { name: "stage", label: "Growth stage", type: "select", required: true, options: ["germination", "seedling", "vegetative", "flowering", "fruiting", "maturity"].map((s) => [s, cap(s)]) },
  { name: "height_cm", label: "Plant height (cm)", type: "number", step: "any", min: 0 },
  { name: "health", label: "How do the plants look?", type: "select", options: [["good", "Good"], ["fair", "Fair"], ["poor", "Poor"]] }, { name: "notes", label: "Notes", type: "textarea" },
];
const harvestFields = (withMark = true) => [
  { name: "planting_id", label: "Crop", type: "select", required: true, options: cropOptions(), rawOptions: true },
  { name: "harvested_on", label: "Harvest date", type: "date", required: true, default: todayISO() },
  { name: "quantity_kg", label: "Quantity (kg)", type: "number", step: "any", min: 0, required: true, inputmode: "decimal" },
  { name: "quality", label: "Quality", type: "select", options: [["good", "Good"], ["average", "Average"], ["poor", "Poor"]] },
  { name: "price_per_kg", label: "Selling price per kg", type: "number", step: "any", min: 0 }, { name: "notes", label: "Notes", type: "textarea" },
  ...(withMark ? [{ name: "mark_harvested", label: "Mark this crop as harvested", type: "checkbox", default: true }] : []),
];
function crud(path, fields, title, extra = {}) {
  return {
    add: (values = {}) => openForm({ title: `Add ${title}`, fields: fields(), values, submit: "Save", onOpen: extra.onOpen,
      onSubmit: async (d) => { await api(path, { method: "POST", body: d }); toast(t("Saved.")); await loadRefs(); rerender(); } }),
    edit: (item) => openForm({ title: `Edit ${title}`, fields: fields().filter((f) => f.type !== "checkbox"), values: item, onOpen: extra.onOpen,
      onSubmit: async (d) => { await api(`${path}/${item.id}`, { method: "PUT", body: d }); toast(t("Changes saved.")); await loadRefs(); rerender(); } }),
    del: async (item, msg) => { if (!(await confirmBox(msg))) return; await api(`${path}/${item.id}`, { method: "DELETE" }); toast(t("Deleted.")); await loadRefs(); rerender(); },
  };
}
const farmCrud = crud("/api/farmer/farms", farmFields, "farm");
const cropCrud = crud("/api/farmer/crops", cropFields, "crop", {
  onOpen(form) { // fill the expected harvest date from the catalog's typical days to maturity
    const crop = $("[name=crop]", form), planted = $("[name=planting_date]", form), exp = $("[name=expected_harvest_date]", form);
    let auto = "";
    const fill = () => {
      const k = normKey(crop.value), item = state.catalog.find((c) => normKey(c.name_en) === k || normKey(c.name) === k);
      if (item && item.days_to_maturity && planted.value) { const v = addDays(planted.value, item.days_to_maturity); if (!exp.value || exp.value === auto) { exp.value = v; auto = v; } }
    };
    ["input", "change"].forEach((ev) => crop.addEventListener(ev, fill)); planted.addEventListener("change", fill);
  },
});
const growthCrud = crud("/api/farmer/growth", growthFields, "growth note");
const harvestCrud = crud("/api/farmer/harvests", harvestFields, "harvest");
const taskCrud = crud("/api/farmer/activities", activityFields, "task", {
  onOpen(form) { // only offer crops that belong to the chosen farm
    const farm = $("[name=farm_id]", form), crop = $("[name=planting_id]", form);
    const fill = () => { const keep = crop.value; crop.innerHTML = `<option value="">${esc(t("None"))}</option>` + state.crops.filter((c) => String(c.farm_id) === farm.value)
      .map((c) => `<option value="${c.id}" ${String(c.id) === keep ? "selected" : ""}>${esc(cropName(c.crop))}</option>`).join(""); };
    farm.addEventListener("change", fill); fill();
  },
});

// ====================================================================== views
VIEWS.dashboard = async (el) => {
  const d = await api("/api/farmer/dashboard");
  state.unread = d.stats.unread; updateBadge();
  const hr = new Date().getHours(), greet = hr < 12 ? t("Good morning") : hr < 17 ? t("Good afternoon") : t("Good evening");
  const s = d.stats;
  const taskRow = (a) => `<li><button class="tick" data-done="${a.id}" aria-label="${esc(t("Mark done: {title}", { title: a.title }))}">${icon("check")}</button>
    <div class="grow"><b>${esc(a.title)}</b><span class="meta">${esc(a.farm_name)}${a.crop ? " · " + esc(cropName(a.crop)) : ""}</span></div>
    <span class="chip ${a.due_date < d.today ? "bad" : ""}">${a.due_date < d.today ? esc(t("Overdue")) : esc(rel(a.due_date))}</span></li>`;
  el.innerHTML = banner(d.announcement) + `<section class="hero scene"><span class="orb" aria-hidden="true"></span><div class="rows" aria-hidden="true"></div>
      <div class="on-scene"><p class="when">${esc(longToday())}</p><h1>${esc(greet)}, ${esc(d.name.split(" ")[0])}</h1>
      <a class="btn" href="#/diagnose">${icon("camera")} ${esc(t("Check a plant"))}</a> <a class="btn sun" href="#/activities">${icon("plus")} ${esc(t("Add a task"))}</a></div></section>
    <div class="ledger"><div><b>${num(s.farms, 0)}</b><span>${esc(s.farms === 1 ? t("farm") : t("farms"))}${s.area_ha ? ` · ${num(s.area_ha)} ha` : ""}</span></div>
      <div><b>${num(s.active_crops, 0)}</b><span>${esc(t("crops growing"))}</span></div>
      <div><b class="${s.overdue_tasks ? "bad" : ""}">${num(s.open_tasks, 0)}</b><span>${esc(t("open tasks"))}${s.overdue_tasks ? ` · ${esc(t("{n} overdue", { n: s.overdue_tasks }))}` : ""}</span></div>
      <div><b>${num(s.harvest_kg_year, 0)}</b><span>${esc(t("kg harvested this year"))}</span></div></div>
    ${s.farms === 0 ? `<section class="card"><h2>${esc(t("Set up your farm in three steps"))}</h2><ol class="steps" style="margin-top:16px">
      <li><div><b>${esc(t("Register your farm"))}</b><p class="muted">${esc(t("Name, place and size. You can add more farms later."))}</p></div></li>
      <li><div><b>${esc(t("Add the crops you grow"))}</b><p class="muted">${esc(t("Planting date and expected harvest, so we can remind you."))}</p></div></li>
      <li><div><b>${esc(t("Check plants and plan tasks"))}</b><p class="muted">${esc(t("Photograph a sick leaf for advice, and schedule work."))}</p></div></li></ol>
      <div class="actions"><a class="btn" href="#/farms">${icon("farm")} ${esc(t("Register my farm"))}</a></div></section>` : ""}
    ${d.recommendations.length ? `<section class="card" style="margin-top:16px"><h3>${esc(t("Advice for you"))}</h3>${d.recommendations.map((r) => `<div class="tip">${esc(r.text)}</div>`).join("")}</section>` : ""}
    <div class="cols" style="margin-top:16px">
      <section class="card"><h3>${esc(t("Needs your attention"))}</h3>${d.tips.length ? d.tips.map((x) => `<a class="tip ${x.level === "warn" ? "warn" : ""}" href="${esc(x.link)}">${esc(x.text)}</a>`).join("") : `<p class="muted">${esc(t("Nothing urgent. Nice work."))}</p>`}</section>
      <section class="card"><h3>${esc(t("Coming up"))}</h3>${d.upcoming.length ? `<ul class="list">${d.upcoming.map(taskRow).join("")}</ul>` : `<p class="muted">${esc(t("No tasks due this week."))}</p>`}
        <div class="actions"><a class="btn line small" href="#/activities">${esc(t("All tasks"))}</a></div></section>
      <section class="card"><h3>${esc(t("Harvest soon"))}</h3>${d.harvest_soon.length ? `<ul class="list">${d.harvest_soon.map((p) => `<li><div class="grow"><b>${esc(cropName(p.crop))}</b><span class="meta">${esc(p.farm_name)}</span></div><span class="chip warn">${esc(fmtDate(p.expected_harvest_date))}</span></li>`).join("")}</ul>` : `<p class="muted">${esc(t("No harvests expected in the next 30 days."))}</p>`}</section>
      <section class="card"><h3>${esc(t("Recent plant checks"))}</h3>${d.recent_diagnoses.length ? `<ul class="list">${d.recent_diagnoses.map((i) => `<li><div class="grow"><b>${esc(t(i.title))}</b><span class="meta">${i.crop ? esc(cropName(i.crop)) + " · " : ""}${esc(fmtDate(i.created_at))}</span></div><a class="btn ghost small" href="#/history/${i.id}">${esc(t("View"))}</a></li>`).join("")}</ul>` : `<p class="muted">${esc(t("You have not checked a plant yet."))}</p>`}</section>
    </div>`;
  on(el, "data-done", async (id) => { await api(`/api/farmer/activities/${id}/done`, { method: "POST", body: { done: true } }); toast(t("Task done. Well done!")); rerender(); });
};

VIEWS.farms = async (el) => {
  await loadRefs();
  el.innerHTML = head("My farms", "Every crop, task and harvest belongs to a farm.", state.farms.length ? addBtn("Add a farm", "data-add") : "") +
    (state.farms.length ? `<div class="grid">${state.farms.map((f) => `<article class="card"><div class="item-title"><h3>${esc(f.name)}</h3><span class="chip">${esc(f.crop_count === 1 ? t("{n} crop", { n: f.crop_count }) : t("{n} crops", { n: f.crop_count }))}</span></div>
      <p class="meta">${[f.sector, f.district].filter(Boolean).map(esc).join(", ") || esc(t("Location not set"))}</p>
      <p class="meta"><b>${f.size_ha ? num(f.size_ha) + " ha" : esc(t("Size not set"))}</b>${f.soil_type ? " · " + esc(t("{soil} soil", { soil: tc(f.soil_type) })) : ""}${f.water_source ? " · " + esc(tc(f.water_source)) : ""}</p>
      ${f.notes ? `<p class="meta">${esc(f.notes)}</p>` : ""}
      <div class="actions"><button class="btn line small" data-edit="${f.id}">${esc(t("Edit"))}</button><button class="btn ghost small" data-del="${f.id}">${esc(t("Delete"))}</button></div></article>`).join("")}</div>`
      : empty("No farms yet", "Register your first farm to start adding crops and tasks.", addBtn("Register my farm", "data-add")));
  $$("[data-add]", el).forEach((b) => (b.onclick = () => farmCrud.add({ district: state.profile.district || "" })));
  on(el, "data-edit", (id) => farmCrud.edit(state.farms.find((f) => String(f.id) === id)));
  on(el, "data-del", (id) => { const f = state.farms.find((x) => String(x.id) === id); farmCrud.del(f, t("Delete {name}? Its crops, tasks, growth notes and harvest records will be deleted too.", { name: f.name })); });
};

VIEWS.crops = async (el) => {
  await loadRefs();
  if (!state.farms.length) return need(el, { title: "My crops", empty: "Register a farm first", text: "Crops are planted on a farm, so add your farm before your crops." }, "#/farms", "Register my farm");
  const list = state.crops.filter((c) => (!ui.cropStatus || c.status === ui.cropStatus) && (!ui.farmFilter || String(c.farm_id) === ui.farmFilter));
  el.innerHTML = head("My crops", "What you are growing, where, and when it should be ready.", addBtn("Add a crop", "data-add")) +
    `<div class="tabs" role="group" aria-label="${esc(t("Filter"))}">${[["", "All"], ["growing", "Growing"], ["planned", "Planned"], ["harvested", "Harvested"], ["failed", "Failed"]].map(([v, l]) => `<button aria-pressed="${ui.cropStatus === v}" data-status="${v}">${esc(t(l))}</button>`).join("")}
    ${state.farms.length > 1 ? `<select id="farm-filter" aria-label="${esc(t("Farm"))}"><option value="">${esc(t("All farms"))}</option>${state.farms.map((f) => `<option value="${f.id}" ${String(f.id) === ui.farmFilter ? "selected" : ""}>${esc(f.name)}</option>`).join("")}</select>` : ""}</div>` +
    (list.length ? `<div class="grid">${list.map((c) => `<article class="card"><div class="item-title"><h3>${esc(cropName(c.crop))}${c.variety ? ` <span class="muted small">${esc(c.variety)}</span>` : ""}</h3>${statusChip(c.status)}</div>
      <p class="meta"><b>${esc(c.farm_name)}</b>${c.area_ha ? " · " + num(c.area_ha) + " ha" : ""}</p>
      <p class="meta">${esc(t("Planted {date}", { date: fmtDate(c.planting_date) }))}</p>
      ${c.expected_harvest_date ? `<p class="meta">${esc(t("Harvest expected {date}", { date: fmtDate(c.expected_harvest_date) }))}${c.status === "growing" ? ` (${esc(rel(c.expected_harvest_date))})` : ""}</p>` : ""}
      ${c.check_count ? `<p class="meta"><button class="linkbtn" data-checks="${c.id}">${esc(c.check_count === 1 ? t("{n} plant check", { n: c.check_count }) : t("{n} plant checks", { n: c.check_count }))}</button> · ${esc(t("last: {name}, {when}", { name: t(c.last_check), when: rel(String(c.last_check_at).slice(0, 10)) }))}</p>` : ""}
      <div class="actions"><button class="btn small" data-grow="${c.id}">${icon("growth")} ${esc(t("Growth note"))}</button><button class="btn line small" data-harvest="${c.id}">${esc(t("Record harvest"))}</button>
      <button class="btn line small" data-check="${c.id}">${icon("camera")} ${esc(t("Check plant"))}</button></div>
      <div class="actions sub"><button class="btn ghost small" data-edit="${c.id}">${esc(t("Edit"))}</button><button class="btn ghost small" data-del="${c.id}">${esc(t("Delete"))}</button></div></article>`).join("")}</div>`
      : empty("No crops here", ui.cropStatus || ui.farmFilter ? "Try a different filter." : "Add the crops you are growing.", addBtn("Add a crop", "data-add")));
  $$("[data-add]", el).forEach((b) => (b.onclick = () => cropCrud.add()));
  $$("[data-status]", el).forEach((b) => (b.onclick = () => { ui.cropStatus = b.dataset.status; rerender(); }));
  const ff = $("#farm-filter", el); if (ff) ff.onchange = () => { ui.farmFilter = ff.value; rerender(); };
  const find = (id) => state.crops.find((c) => String(c.id) === id);
  on(el, "data-grow", (id) => growthCrud.add({ planting_id: id }));
  on(el, "data-harvest", (id) => harvestCrud.add({ planting_id: id }));
  on(el, "data-check", (id) => { ui.diagnoseCrop = id; location.hash = "#/diagnose"; });
  on(el, "data-checks", async (id) => {
    const r = await api(`/api/farmer/crops/${id}/checks`), c = find(id);
    const m = openModal(`<h2>${esc(t("Plant checks for {crop}", { crop: cropName(c.crop) }))}</h2><ul class="list">${r.items.map((i) => `<li><div class="grow"><b>${esc(t(i.title))}</b><span class="meta">${esc(fmtDate(i.created_at))} · ${Math.round((i.confidence || 0) * 100)}%</span></div><a class="btn ghost small" href="#/history/${i.id}" data-close>${esc(t("View"))}</a></li>`).join("")}</ul>
      <div class="actions"><button class="btn ghost" data-cancel>${esc(t("Close"))}</button></div>`);
    $("[data-cancel]", m).onclick = closeModal; $$("[data-close]", m).forEach((a) => a.addEventListener("click", closeModal));
  });
  on(el, "data-edit", (id) => cropCrud.edit(find(id)));
  on(el, "data-del", (id) => cropCrud.del(find(id), t("Delete {name}? Its growth notes and harvest records will be deleted too.", { name: cropName(find(id).crop) })));
};

VIEWS.activities = async (el) => {
  await loadRefs();
  if (!state.farms.length) return need(el, { title: "Tasks", empty: "Register a farm first", text: "Tasks belong to a farm." }, "#/farms", "Register my farm");
  const items = (await api(`/api/farmer/activities?state=${ui.taskTab}`)).items, today = todayISO();
  el.innerHTML = head("Tasks", "Plan the work and tick it off. We remind you when a task is close.", addBtn("Add a task", "data-add")) +
    `<div class="tabs" role="group" aria-label="${esc(t("Show"))}">${[["open", "To do"], ["done", "Done"]].map(([v, l]) => `<button aria-pressed="${ui.taskTab === v}" data-tab="${v}">${esc(t(l))}</button>`).join("")}</div>` +
    (items.length ? `<div class="card"><ul class="list">${items.map((a) => `<li><button class="tick ${a.done_at ? "on" : ""}" data-toggle="${a.id}" data-now="${a.done_at ? 1 : 0}" aria-label="${esc(a.done_at ? t("Mark as not done: {title}", { title: a.title }) : t("Mark done: {title}", { title: a.title }))}">${icon("check")}</button>
      <div class="grow"><b>${esc(a.title)}</b><span class="meta">${esc(tc(a.type))} · ${esc(a.farm_name)}${a.crop ? " · " + esc(cropName(a.crop)) : ""}</span></div>
      <span class="chip ${!a.done_at && a.due_date < today ? "bad" : "grey"}">${a.done_at ? esc(t("Done")) : a.due_date < today ? esc(t("Overdue")) : esc(fmtDate(a.due_date))}</span>
      <button class="btn ghost small" data-edit="${a.id}">${esc(t("Edit"))}</button><button class="btn ghost small" data-del="${a.id}" aria-label="${esc(t("Delete"))} ${esc(a.title)}">${esc(t("Delete"))}</button></li>`).join("")}</ul></div>`
      : empty(ui.taskTab === "open" ? "Nothing to do" : "No finished tasks yet", ui.taskTab === "open" ? "Add a task such as watering, weeding or spraying." : "Tasks you tick off appear here.", ui.taskTab === "open" ? addBtn("Add a task", "data-add") : ""));
  $$("[data-add]", el).forEach((b) => (b.onclick = () => taskCrud.add()));
  $$("[data-tab]", el).forEach((b) => (b.onclick = () => { ui.taskTab = b.dataset.tab; rerender(); }));
  on(el, "data-toggle", async (id, b) => { await api(`/api/farmer/activities/${id}/done`, { method: "POST", body: { done: b.dataset.now !== "1" } }); rerender(); });
  on(el, "data-edit", (id) => taskCrud.edit(items.find((a) => String(a.id) === id)));
  on(el, "data-del", (id) => taskCrud.del(items.find((a) => String(a.id) === id), t("Delete this task?")));
};

VIEWS.growth = async (el) => {
  await loadRefs();
  if (!state.crops.length) return need(el, { title: "Growth notes", empty: "Add a crop first", text: "Growth notes are written for a crop you have registered." }, "#/crops", "Add a crop");
  const items = (await api(`/api/farmer/growth${ui.cropFilter ? "?planting_id=" + encodeURIComponent(ui.cropFilter) : ""}`)).items;
  const healthChip = (h) => (h ? `<span class="chip ${{ good: "", fair: "warn", poor: "bad" }[h]}">${esc(tc(h))}</span>` : "");
  el.innerHTML = head("Growth notes", "Short notes on how each crop is doing. Patterns show up over weeks.", addBtn("Add a note", "data-add")) +
    `<div class="tabs"><select id="crop-filter" aria-label="${esc(t("Crop"))}"><option value="">${esc(t("All crops"))}</option>${cropOptions().map(([v, l]) => `<option value="${v}" ${String(v) === ui.cropFilter ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>` +
    (items.length ? `<div class="card"><ul class="list">${items.map((g) => `<li><div class="grow"><b>${esc(cropName(g.crop))} · ${esc(tc(g.stage))}</b>
      <span class="meta">${esc(fmtDate(g.recorded_on))} · ${esc(g.farm_name)}${g.height_cm ? " · " + num(g.height_cm) + " cm" : ""}</span>${g.notes ? `<span class="meta">${esc(g.notes)}</span>` : ""}</div>
      ${healthChip(g.health)}<button class="btn ghost small" data-edit="${g.id}">${esc(t("Edit"))}</button><button class="btn ghost small" data-del="${g.id}" aria-label="${esc(t("Delete"))}">${esc(t("Delete"))}</button></li>`).join("")}</ul></div>`
      : empty("No growth notes yet", "Note the stage, height and health of a crop now and then.", addBtn("Add a note", "data-add")));
  $$("[data-add]", el).forEach((b) => (b.onclick = () => growthCrud.add(ui.cropFilter ? { planting_id: ui.cropFilter } : {})));
  $("#crop-filter", el).onchange = (e) => { ui.cropFilter = e.target.value; rerender(); };
  on(el, "data-edit", (id) => growthCrud.edit(items.find((g) => String(g.id) === id)));
  on(el, "data-del", (id) => growthCrud.del(items.find((g) => String(g.id) === id), t("Delete this growth note?")));
};

VIEWS.harvests = async (el) => {
  await loadRefs();
  if (!state.crops.length) return need(el, { title: "Harvests", empty: "Add a crop first", text: "Harvests are recorded against a crop." }, "#/crops", "Add a crop");
  const items = (await api("/api/farmer/harvests")).items, yr = String(new Date().getFullYear());
  const thisYear = items.filter((h) => h.harvested_on.startsWith(yr));
  const kg = thisYear.reduce((a, h) => a + h.quantity_kg, 0), rev = thisYear.reduce((a, h) => a + (h.revenue || 0), 0);
  el.innerHTML = head("Harvests", "What you picked, how much, and what it earned.", addBtn("Record a harvest", "data-add")) +
    `<div class="ledger" style="grid-template-columns:repeat(2,1fr)"><div><b>${num(kg, 0)}</b><span>${esc(t("kg harvested in {year}", { year: yr }))}</span></div><div><b>${num(rev, 0)}</b><span>${esc(t("income in {year} (from prices you entered)", { year: yr }))}</span></div></div>` +
    (items.length ? `<div class="card"><ul class="list">${items.map((h) => `<li><div class="grow"><b>${esc(cropName(h.crop))} · ${num(h.quantity_kg)} kg</b>
      <span class="meta">${esc(fmtDate(h.harvested_on))} · ${esc(h.farm_name)}${h.quality ? " · " + esc(t("{q} quality", { q: tc(h.quality) })) : ""}${h.price_per_kg ? " · " + esc(t("{p} per kg", { p: num(h.price_per_kg) })) : ""}</span></div>
      <button class="btn ghost small" data-edit="${h.id}">${esc(t("Edit"))}</button><button class="btn ghost small" data-del="${h.id}" aria-label="${esc(t("Delete"))}">${esc(t("Delete"))}</button></li>`).join("")}</ul></div>`
      : empty("No harvests recorded", "When you harvest, record the quantity to track yield and income.", addBtn("Record a harvest", "data-add")));
  $$("[data-add]", el).forEach((b) => (b.onclick = () => harvestCrud.add()));
  on(el, "data-edit", (id) => harvestCrud.edit(items.find((h) => String(h.id) === id)));
  on(el, "data-del", (id) => harvestCrud.del(items.find((h) => String(h.id) === id), t("Delete this harvest record?")));
};

// ====================================================================== plant health
const bullets = (items) => (items && items.length ? `<ul class="bullets">${items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>` : "");
const block = (title, inner) => (inner ? `<section class="block"><h4>${esc(t(title))}</h4>${inner}</section>` : "");
const statusInfo = { confident: ["", "Confident match"], uncertain: ["warn", "Not sure"], unrecognised: ["grey", "Not recognised"] };

function expertKnowledgeBlock(knowledge, uncertain) {
  if (!knowledge) return "";
  const source = (item) => item.source ? `<p class="meta">${esc(t("Source"))}: ${
    item.source.url ? `<a href="${esc(item.source.url)}" target="_blank" rel="noopener noreferrer">${esc(item.source.title || item.source.organization || item.source.url)}</a>`
      : esc(item.source.title || item.source.organization || "")
  }</p>` : "";
  const guide = knowledge.diagnosis;
  const diagnosis = guide ? `<section class="expert-entry"><b>${esc(t("Diagnosis guide"))}</b>
    ${guide.scientific_name ? `<p><i>${esc(guide.scientific_name)}</i></p>` : ""}<p>${esc(guide.description)}</p>
    ${guide.symptoms?.length ? `<p><b>${esc(t("Reported symptoms"))}</b></p>${bullets(guide.symptoms)}` : ""}
    ${guide.diagnostic_signs?.length ? `<p><b>${esc(t("Diagnostic signs"))}</b></p>${bullets(guide.diagnostic_signs)}` : ""}
    ${guide.differential_guidance ? `<p>${esc(guide.differential_guidance)}</p>` : ""}${source(guide)}</section>` : "";
  const treatments = (uncertain ? [] : knowledge.treatments || []).map((item) => `<section class="expert-entry">
    <b>${esc(item.treatment_name)} · ${esc(tc(item.treatment_type))}</b><p>${esc(item.description)}</p>
    ${item.methods?.length ? bullets(item.methods) : ""}
    ${item.application_instructions ? `<p>${esc(item.application_instructions)}</p>` : ""}
    ${item.precautions ? `<p><b>${esc(t("Precautions"))}:</b> ${esc(item.precautions)}</p>` : ""}
    ${item.safety_information ? `<p><b>${esc(t("Safety information"))}:</b> ${esc(item.safety_information)}</p>` : ""}${source(item)}</section>`).join("");
  const prevention = (knowledge.preventions || []).map((item) => `<section class="expert-entry">
    <b>${esc(item.title)} · ${esc(tc(item.category))}</b><p>${esc(item.guidance)}</p>
    ${item.growth_stage ? `<p>${esc(t("Growth stage"))}: ${esc(item.growth_stage)}</p>` : ""}${source(item)}</section>`).join("");
  const recommendations = (knowledge.recommendations || []).map((item) => `<section class="expert-entry">
    <b>${esc(tc(item.category))}</b><p>${esc(item.text)}</p>${source(item)}</section>`).join("");
  const entries = diagnosis + treatments + prevention + recommendations;
  return entries ? `<section class="block expert-guidance"><h4>${esc(t("Expert guidance"))}</h4>
    <p class="meta">${esc(t("Supplemental information from agricultural experts. It does not change the image model result."))}${uncertain ? ` ${esc(t("Treatments are hidden because this result is uncertain."))}` : ""}</p>${entries}</section>` : "";
}

function renderDiagnosis(d, a, { images = true, crop = null, planting = null } = {}) {
  const [cls, label] = statusInfo[d.status] || ["grey", d.status];
  const pct = Math.round((d.confidence || 0) * 100), risk = a.risk || {};
  const notes = [...(a.weather_alerts || []), ...(a.crop_notes || []), ...(a.soil_notes || [])];
  const alts = (a.alternatives || []).map((x) => `${esc(x.display_name || x.label)}${x.confidence != null ? " (" + Math.round(x.confidence * 100) + "%)" : ""}`);
  return `<article class="card" id="dx-result"><div class="result-head"><div><h2>${esc(d.status === "unrecognised" ? t("We could not recognise this") : d.display_name)}</h2>
      <p class="meta">${crop ? esc(t("Crop: {crop}", { crop: cropName(crop) })) + " · " : ""}${d.category ? esc(tc(d.category)) : ""}</p></div><span class="chip ${cls}">${esc(t(label))}</span></div>
    ${planting ? `<p class="meta"><b>${icon("sprout")} ${esc(t("Saved to {crop} on {farm}", { crop: cropName(planting.crop), farm: planting.farm_name }))}</b></p>` : ""}
    <p class="meta"><b>${esc(t("Confidence {pct}%", { pct }))}</b></p><div class="bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
    ${d.status_reason ? `<p class="meta" style="margin-top:8px">${esc(d.status_reason)}</p>` : ""}
    ${(d.quality_warnings || []).map((w) => `<div class="note">${esc(w)}</div>`).join("")}
    ${images && d.preview ? `<div class="photos"><figure style="margin:0"><img src="${esc(d.preview)}" alt="${esc(t("The photo you uploaded"))}"><figcaption class="small muted">${esc(t("Your photo"))}</figcaption></figure>
      ${d.heatmap ? `<figure style="margin:0"><img src="${esc(d.heatmap)}" alt="${esc(t("Areas the model focused on"))}"><figcaption class="small muted">${esc(t("Where the model looked"))}</figcaption></figure>` : ""}</div>` : ""}
    ${a.summary ? `<p class="block">${esc(a.summary)}</p>` : ""}
    ${risk.label && risk.level !== "none" ? `<p class="block"><span class="chip ${risk.level === "high" ? "bad" : "warn"}">${esc(risk.label)}</span> ${esc((risk.reasons || []).join(" "))}</p>` : ""}
    ${notes.map((n) => `<div class="note">${esc(n)}</div>`).join("")}
    ${block("What to do now", bullets(a.immediate_actions))}${block("Symptoms to look for", bullets(a.symptoms))}${block("Natural and organic options", bullets(a.organic_options))}
    ${block("Chemical options", bullets(a.chemical_options))}${block("How to stop it coming back", bullets(a.prevention))}
    ${block("Follow up", a.follow_up ? `<p>${esc(a.follow_up)}</p>` : "")}${block("Talk to an extension officer if", a.see_expert_if ? `<p>${esc(a.see_expert_if)}</p>` : "")}
    ${d.status !== "confident" && alts.length ? block("Other possibilities", `<p>${alts.join(", ")}</p>`) : ""}
    ${expertKnowledgeBlock(a.expert_knowledge, d.status !== "confident")}
    <p class="meta block">${esc(a.safety_notice || "")}</p></article>`;
}

VIEWS.diagnose = async (el) => {
  await loadRefs();
  const active = state.crops.filter((c) => c.status === "growing" || c.status === "planned");
  const maxMb = (state.meta && state.meta.max_upload_mb) || 8, preset = ui.diagnoseCrop; ui.diagnoseCrop = null;
  el.innerHTML = head("Diagnose a plant", "Photograph one affected leaf in daylight. Fill the frame with the leaf and keep it in focus.") +
    `<form class="card" id="dx" novalidate><label class="drop" for="dx-file"><span id="drop-text">${icon("camera")} ${esc(t("Take or choose a leaf photo"))}</span><img id="drop-img" alt="${esc(t("Your chosen photo"))}" hidden></label>
      <input id="dx-file" class="sr" type="file" accept="image/jpeg,image/png,image/webp" capture="environment">
      <div class="field" style="margin-top:16px"><label for="dx-crop">${esc(t("Which crop is it?"))} <span class="opt">(${esc(t("save the result to one of your crops"))})</span></label>
      <select id="dx-crop"><option value="">${esc(t("Not sure or not listed"))}</option>${active.map((c) => `<option value="${c.id}" ${String(c.id) === String(preset) ? "selected" : ""}>${esc(cropName(c.crop))} (${esc(c.farm_name)})</option>`).join("")}</select></div>
      <div class="alert" id="dx-err" hidden></div><button class="btn" type="submit" id="dx-go">${icon("camera")} ${esc(t("Check this plant"))}</button></form><div id="dx-out" style="margin-top:16px" aria-live="polite"></div>`;
  const file = $("#dx-file", el), img = $("#drop-img", el);
  file.onchange = () => {
    const f = file.files[0]; if (!f) return;
    $("#dx-err", el).hidden = true; img.src = URL.createObjectURL(f); img.hidden = false; $("#drop-text", el).textContent = t("Choose a different photo");
  };
  $("#dx", el).onsubmit = async (e) => {
    e.preventDefault();
    const err = $("#dx-err", el), out = $("#dx-out", el), btn = $("#dx-go", el), f = file.files[0];
    err.hidden = true;
    if (!f) { err.textContent = t("Choose or take a photo first."); err.hidden = false; return; }
    if (f.size > maxMb * 1024 * 1024) { err.textContent = t("This photo is larger than {mb} MB. Take it again at a lower quality.", { mb: maxMb }); err.hidden = false; return; }
    const planting = state.crops.find((c) => String(c.id) === $("#dx-crop", el).value);
    const form = new FormData(); form.append("image", f); form.append("heatmap", "1");
    if (planting) form.append("planting_id", planting.id);
    btn.disabled = true; btn.innerHTML = `<span class="spin"></span> ${esc(t("Checking…"))}`; out.innerHTML = "";
    try {
      const r = await api("/api/analyze", { method: "POST", form });
      out.innerHTML = renderDiagnosis(r.diagnosis, r.advice, { crop: planting ? planting.crop : r.crop, planting: r.planting });
      if (r.diagnosis.status !== "unrecognised" && r.diagnosis.label !== "Healthy" && state.farms.length) {
        $("#dx-result", out).insertAdjacentHTML("beforeend", `<div class="actions no-print"><button class="btn sun" id="dx-remind">${icon("clock")} ${esc(t("Remind me to re-check in a week"))}</button></div>`);
        $("#dx-remind", out).onclick = () => taskCrud.add({ farm_id: planting ? planting.farm_id : state.farms[0].id, planting_id: planting ? planting.id : "", type: "other",
          title: t("Re-check {crop} for {disease}", { crop: planting ? cropName(planting.crop) : t("plants"), disease: r.diagnosis.display_name }), due_date: addDays(todayISO(), 7) });
      }
      out.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (ex) { if (!(ex instanceof ApiError)) throw ex; err.textContent = ex.message; err.hidden = false; }
    finally { btn.disabled = false; btn.innerHTML = `${icon("camera")} ${esc(t("Check this plant"))}`; }
  };
};

function renderCrop(r) {
  const top = r.details || {}, pct = (v) => Math.round((v || 0) * 100);
  const stateText = { ok: "In range", low: "Too low", high: "Too high" };
  const factorRows = (top.factors || []).map((f) => `<tr><td>${esc(f.label)}</td><td class="n">${num(f.value)} ${esc(f.unit)}</td><td class="n">${num(f.ideal_low)} ${esc(t("to"))} ${num(f.ideal_high)}</td><td class="state-${esc(f.state)}">${esc(t(stateText[f.state] || f.state))}</td></tr>`).join("");
  return `<article class="card"><h2>${esc(t("Best match for your conditions"))}</h2><p class="big-crop">${esc(cropName(r.recommended))}</p>
    <p class="meta"><b>${esc(t("Confidence {pct}%", { pct: pct(r.confidence) }))}</b></p><div class="bar" aria-hidden="true"><i style="width:${pct(r.confidence)}%"></i></div>
    ${r.agreement_note ? `<p class="meta" style="margin-top:8px">${esc(r.agreement_note)}</p>` : ""}
    ${factorRows ? block("How your conditions compare", `<div class="scroll-x"><table class="table"><thead><tr><th>${esc(t("Measure"))}</th><th class="n">${esc(t("Yours"))}</th><th class="n">${esc(t("Ideal"))}</th><th>${esc(t("Result"))}</th></tr></thead><tbody>${factorRows}</tbody></table></div>`) : ""}
    ${block("Soil advice", bullets(top.soil_advice))}${block("Climate notes", bullets(top.climate_notes))}
    ${r.alternatives && r.alternatives.length ? block("Other crops that could work", `<ul class="list">${r.alternatives.map((a) => `<li><div class="grow"><b>${esc(cropName(a.crop))}</b>
      <span class="meta">${esc(t("Fit to your conditions {pct}%", { pct: pct(a.fit_score) }))}</span>${[...(a.climate_notes || []), ...(a.soil_advice || [])].slice(0, 2).map((n) => `<span class="meta">${esc(n)}</span>`).join("")}</div></li>`).join("")}</ul>`) : ""}</article>`;
}

VIEWS.advisor = async (el) => {
  await loadRefs();
  const city = (state.farms[0] && state.farms[0].district) || state.profile.district || "";
  const F = (name, label, min, max) => fieldHTML({ name, label, type: "number", step: "any", min, max, required: true, inputmode: "decimal" });
  el.innerHTML = head("Crop advisor", "Enter your soil test results and local weather to see which crop suits them best.") +
    `<form class="card" id="adv" novalidate><div class="field"><label for="city">${esc(t("Fill the weather from a town"))} <span class="opt">(${esc(t("optional"))})</span></label>
      <div style="display:flex;gap:8px"><input id="city" type="text" value="${esc(city)}" placeholder="${esc(t("e.g. Musanze"))}" style="flex:1;min-height:50px;border:2px solid var(--line);border-radius:12px;padding:0 .9em;font:inherit">
      <button type="button" class="btn line" id="wx">${esc(t("Fill"))}</button></div><p class="hint" id="wx-note">${esc(t("Uses the last few weeks of weather there."))}</p></div>
      <div class="row2">${F("N", "Nitrogen (kg/ha)", 0, 200)}${F("P", "Phosphorus (kg/ha)", 0, 200)}${F("K", "Potassium (kg/ha)", 0, 250)}${F("ph", "Soil pH", 3, 10)}
      ${F("temperature", "Temperature (°C)", 0, 50)}${F("humidity", "Humidity (%)", 0, 100)}</div>${F("rainfall", "Rainfall (mm per month)", 0, 400)}
      <div class="alert" data-form-err hidden></div><button class="btn" type="submit">${icon("bulb")} ${esc(t("Recommend a crop"))}</button></form><div id="adv-out" style="margin-top:16px" aria-live="polite"></div>`;
  const form = $("#adv", el);
  $("#wx", el).onclick = async () => {
    const q = $("#city", el).value.trim(), note = $("#wx-note", el); if (!q) { note.textContent = t("Type a town first."); return; }
    note.textContent = t("Looking up the weather…");
    try {
      const w = await api(`/api/weather?city=${encodeURIComponent(q)}`);
      ["temperature", "humidity", "rainfall"].forEach((k) => { if (w.climate[k] != null) form.elements[k].value = w.climate[k]; });
      note.textContent = t("Filled from recent weather near {place}. Check the numbers, and enter your own soil values.", { place: w.location.name });
    } catch (ex) { note.textContent = ex.message; }
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    const box = $("[data-form-err]", form), out = $("#adv-out", el), btn = $("button[type=submit]", form); box.hidden = true;
    if (!form.checkValidity()) { form.reportValidity(); return; }
    const body = {}; ["N", "P", "K", "ph", "temperature", "humidity", "rainfall"].forEach((k) => (body[k] = form.elements[k].value));
    btn.disabled = true;
    try { out.innerHTML = renderCrop(await api("/api/crop", { method: "POST", body })); out.scrollIntoView({ behavior: "smooth", block: "start" }); }
    catch (ex) { if (!(ex instanceof ApiError)) throw ex; box.textContent = ex.message; box.hidden = false; }
    finally { btn.disabled = false; }
  };
};

VIEWS.history = async (el, arg) => {
  await loadRefs();
  if (arg) {
    const item = (await api(`/api/history/${encodeURIComponent(arg)}`)).item, p = item.payload || {};
    el.innerHTML = `<p style="margin-bottom:12px"><a class="btn ghost small" href="#/history">${esc(t("Back to the list"))}</a></p>` +
      (item.kind === "disease" ? renderDiagnosis(p.diagnosis, p.advice, { images: false, crop: item.crop, planting: p.planting }) : renderCrop(p));
    return;
  }
  const items = (await api("/api/history?limit=60")).items;
  el.innerHTML = head("Past diagnoses", "Every plant check and crop recommendation you have run.", items.length ? `<button class="btn line small" id="clear">${esc(t("Clear all"))}</button>` : "") +
    (items.length ? `<div class="card"><ul class="list">${items.map((i) => { const link = i.planting_id && state.crops.find((c) => c.id === i.planting_id);
      return `<li><div class="grow"><b>${esc(i.kind === "disease" ? t(i.title) : cropName(i.title))}</b><span class="meta">${esc(i.kind === "disease" ? t("Plant check") : t("Crop advice"))}${i.crop ? " · " + esc(cropName(i.crop)) : ""}${link ? " · " + esc(t("saved to {farm}", { farm: link.farm_name })) : ""} · ${esc(fmtDate(i.created_at))}</span></div>
      <span class="chip ${i.status === "confident" ? "" : "warn"}">${Math.round((i.confidence || 0) * 100)}%</span><a class="btn ghost small" href="#/history/${i.id}">${esc(t("View"))}</a></li>`; }).join("")}</ul></div>`
      : empty("Nothing here yet", "Your plant checks and crop recommendations are saved here.", `<a class="btn" href="#/diagnose">${esc(t("Check a plant"))}</a>`));
  const clear = $("#clear", el);
  if (clear) clear.onclick = async () => { if (await confirmBox(t("Delete your whole diagnosis history? This cannot be undone."), "Clear all")) { await api("/api/history", { method: "DELETE" }); toast(t("History cleared.")); rerender(); } };
};

VIEWS.learn = async (el) => {
  const items = (await api("/api/farmer/learn")).items;
  el.innerHTML = head("Farming tips", "Short guides from your agriculture office.") +
    (items.length ? items.map((a) => `<details class="card article"><summary><b>${esc(a.title)}</b>${a.category ? ` <span class="chip grey">${esc(a.category)}</span>` : ""}</summary><div class="body">${esc(a.body)}</div></details>`).join("")
      : empty("No guides yet", "New farming tips will appear here when they are published."));
};

// ====================================================================== reports, notifications, profile
VIEWS.reports = async (el) => {
  await loadRefs();
  const years = Array.from({ length: 6 }, (_, i) => new Date().getFullYear() - i);
  const q = `year=${ui.year}${ui.farmFilter ? "&farm_id=" + ui.farmFilter : ""}`;
  const r = await api(`/api/farmer/reports/summary?${q}`);
  const tbl = (cols, rows) => (rows.length ? `<div class="scroll-x"><table class="table"><thead><tr>${cols.map(([l, n]) => `<th class="${n ? "n" : ""}">${esc(t(l))}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>` : `<p class="muted">${esc(t("Nothing recorded for this period."))}</p>`);
  el.innerHTML = `<div class="page-head"><div><h1>${esc(t("Farm report"))} · ${ui.year}</h1></div><button class="btn line small no-print" id="print">${esc(t("Print or save as PDF"))}</button></div>` +
    `<div class="tabs no-print"><select id="yr" aria-label="${esc(t("Year"))}">${years.map((y) => `<option ${y === ui.year ? "selected" : ""}>${y}</option>`).join("")}</select>
      <select id="fm" aria-label="${esc(t("Farm"))}"><option value="">${esc(t("All farms"))}</option>${state.farms.map((f) => `<option value="${f.id}" ${String(f.id) === ui.farmFilter ? "selected" : ""}>${esc(f.name)}</option>`).join("")}</select></div>
    <div class="ledger" style="grid-template-columns:repeat(2,1fr)"><div><b>${num(r.totals.quantity_kg, 0)}</b><span>${esc(t("kg harvested"))}</span></div><div><b>${num(r.totals.revenue, 0)}</b><span>${esc(t("income from prices entered"))}</span></div></div>
    <div class="cols"><section class="card"><h3>${esc(t("Crops planted"))}</h3>${tbl([["Crop"], ["Plantings", 1], ["Hectares", 1]], r.crops.map((c) => `<tr><td>${esc(cropName(c.crop))}</td><td class="n">${c.plantings}</td><td class="n">${num(c.area_ha)}</td></tr>`))}</section>
      <section class="card"><h3>${esc(t("Harvests"))}</h3>${tbl([["Crop"], ["Kg", 1], ["Income", 1]], r.harvests.map((h) => `<tr><td>${esc(cropName(h.crop))}</td><td class="n">${num(h.quantity_kg, 0)}</td><td class="n">${num(h.revenue, 0)}</td></tr>`))}</section>
      <section class="card"><h3>${esc(t("Farm tasks"))}</h3>${tbl([["Type"], ["Done", 1], ["Planned", 1]], r.activities.map((a) => `<tr><td>${esc(tc(a.type))}</td><td class="n">${a.done}</td><td class="n">${a.total}</td></tr>`))}<p class="meta" style="margin-top:10px">${esc(t("{n} growth notes recorded.", { n: r.growth_records }))}</p></section>
      <section class="card"><h3>${esc(t("Plant problems found"))}</h3>${tbl([["Problem"], ["Times", 1]], r.diagnoses.map((d) => `<tr><td>${esc(t(d.disease))}</td><td class="n">${d.count}</td></tr>`))}</section></div>
    <section class="card no-print" style="margin-top:16px"><h3>${esc(t("Download your records"))}</h3><p class="muted">${esc(t("CSV files open in Excel or Google Sheets."))}</p><div class="actions">
      ${[["farms", "Farms"], ["crops", "Crops"], ["activities", "Tasks"], ["growth", "Growth notes"], ["harvests", "Harvests"]].map(([k, l]) => `<a class="btn line small" href="/api/farmer/reports/export?type=${k}" download>${esc(t(l))}</a>`).join("")}</div></section>`;
  $("#print", el).onclick = () => window.print();
  $("#yr", el).onchange = (e) => { ui.year = Number(e.target.value); rerender(); };
  $("#fm", el).onchange = (e) => { ui.farmFilter = e.target.value; rerender(); };
};

VIEWS.notifications = async (el) => {
  const r = await api("/api/farmer/notifications");
  state.unread = r.unread; updateBadge();
  el.innerHTML = head("Notifications", "Reminders for tasks and harvests that are close.", r.unread ? `<button class="btn line small" id="readall">${esc(t("Mark all as read"))}</button>` : "") +
    (r.items.length ? `<div class="card"><ul class="list">${r.items.map((n) => `<li><span class="chip ${n.read_at ? "grey" : n.kind === "overdue" ? "bad" : "warn"}">${esc(n.read_at ? t("Read") : t("New"))}</span>
      <div class="grow"><b>${esc(n.title)}</b><span class="meta">${esc(n.body || "")}</span></div>${n.link ? `<a class="btn ghost small" href="${esc(n.link)}" data-read="${n.id}">${esc(t("Open"))}</a>` : ""}</li>`).join("")}</ul></div>`
      : empty("You are all caught up", "Reminders appear here when a task or harvest is coming up."));
  const all = $("#readall", el); if (all) all.onclick = async () => { await api("/api/farmer/notifications/read-all", { method: "POST" }); rerender(); };
  $$("[data-read]", el).forEach((a) => a.addEventListener("click", () => api(`/api/farmer/notifications/${a.dataset.read}/read`, { method: "POST" }).catch(() => {})));
};

VIEWS.profile = async (el) => {
  const p = (await api("/api/farmer/profile")).profile; state.profile = p;
  el.innerHTML = head("My profile", state.user.email) + `<form class="card" id="pf" novalidate style="max-width:560px">
    <p class="meta" style="margin-bottom:14px">${esc(t("Name"))}: <b>${esc(state.user.name)}</b></p>
    ${fieldHTML({ name: "phone", label: "Phone", type: "tel", autocomplete: "tel", placeholder: "+250 788 123 456" }, p.phone)}
    <div class="row2">${fieldHTML({ name: "district", label: "District" }, p.district)}${fieldHTML({ name: "sector", label: "Sector or village" }, p.sector)}</div>
    ${fieldHTML({ name: "language", label: "Language", type: "select", required: true, options: [["en", "English"], ["rw", "Kinyarwanda"]], rawOptions: true }, p.language)}
    <h3 style="margin:8px 0 10px">${esc(t("Reminders"))}</h3>
    <label class="check"><input type="checkbox" name="notify_email" ${p.notify_email ? "checked" : ""}> ${esc(t("Email me reminders for tasks and harvests"))}</label>
    <label class="check"><input type="checkbox" name="notify_sms" ${p.notify_sms ? "checked" : ""}> ${esc(t("Text (SMS) me reminders"))}</label>
    <p class="hint" style="margin:-6px 0 14px">${esc(t("SMS needs a phone number above. We send at most a short message a day."))}</p>
    <div class="alert" data-form-err hidden></div><div class="actions" style="justify-content:flex-start"><button class="btn" type="submit">${esc(t("Save profile"))}</button><button class="btn line" type="button" data-signout>${icon("out")} ${esc(t("Sign out"))}</button></div></form>`;
  $$("[data-signout]", el).forEach((b) => (b.onclick = signOut));
  const form = $("#pf", el);
  form.onsubmit = async (e) => {
    e.preventDefault(); const box = $("[data-form-err]", form); box.hidden = true;
    const data = readForm(form);
    try {
      await api("/api/farmer/profile", { method: "PUT", body: data }); state.profile = { ...state.profile, ...data };
      toast(t("Profile saved."));
      if (data.language !== lang) { lang = data.language; store.set("agri.lang", lang); state.catalog = []; await loadCatalog(); buildShell(); route(true); }
    } catch (ex) { if (!(ex instanceof ApiError)) throw ex; if (!showErrors(form, ex) || ex.status !== 400) { box.textContent = ex.message; box.hidden = false; } }
  };
};

// ====================================================================== start
startFromUrl().catch((err) => {
  $("#boot").textContent = err instanceof ApiError ? err.message : t("The portal could not start. Please reload the page.");
  console.error(err);
});
})();
