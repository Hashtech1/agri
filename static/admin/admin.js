/* Admin Console front end. Plain JavaScript. Staff use only, so English only. All dynamic text goes through esc(). */
(() => {
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
const num = (v, d = 0) => (v === null || v === undefined || v === "" ? "–" : Number(v).toLocaleString("en", { maximumFractionDigits: d }));
const dt = (v) => (v ? String(v).replace("T", " ").slice(0, 16) : "–");
const day = (v) => (v ? String(v).slice(0, 10) : "–");
const state = { user: null, csrf: "", isSuper: false };
class ApiError extends Error { constructor(m, status, fields) { super(m); this.status = status; this.fields = fields || {}; } }

async function api(path, { method = "GET", body } = {}) {
  const opts = { method, headers: {}, credentials: "same-origin" };
  if (method !== "GET") opts.headers["X-CSRF-Token"] = state.csrf;
  if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
  let res;
  try { res = await fetch(path, opts); } catch { throw new ApiError("No connection. Check the network and try again.", 0); }
  let data = {}; try { data = await res.json(); } catch { /* not JSON */ }
  if (data.csrf) state.csrf = data.csrf;
  if (!res.ok || data.ok === false) {
    if (res.status === 401 && state.user) { state.user = null; showLogin("Your session ended. Sign in again."); }
    throw new ApiError(data.error || "Something went wrong.", res.status, data.fields);
  }
  return data;
}
function toast(msg, kind = "") { const box = $("#toast"), el = document.createElement("div"); el.textContent = msg; if (kind) el.className = kind; box.appendChild(el); setTimeout(() => el.remove(), kind ? 6000 : 3000); }

// ---------- icons and forms ----------
const ICON = { grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", users: "M9 11a3 3 0 100-6 3 3 0 000 6zM3 20a6 6 0 0112 0M17 11a2.5 2.5 0 100-5M21 20a5 5 0 00-4-4.9", farm: "M3 7l6-3 6 3 6-3v13l-6 3-6-3-6 3zM9 4v13M15 7v13",
  leaf: "M5 19c0-9 5-14 15-14 0 9-5 14-15 14zM5 19l7-7", virus: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2", book: "M4 5a2 2 0 012-2h13v16H6a2 2 0 00-2 2zM4 19V5",
  spark: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z", cpu: "M7 7h10v10H7zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4", chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3", file: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", log: "M5 4h14v16H5zM9 9h6M9 13h6M9 17h4", cog: "M12 9a3 3 0 100 6 3 3 0 000-6zM19 12a7 7 0 00-.1-1.2l2-1.5-2-3.4-2.3.9a7 7 0 00-2-1.2L14 3h-4l-.6 2.6a7 7 0 00-2 1.2l-2.3-.9-2 3.4 2 1.5A7 7 0 005 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-.9a7 7 0 002 1.2L10 21h4l.6-2.6a7 7 0 002-1.2l2.3.9 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z", out: "M9 4H5v16h4M16 8l4 4-4 4M20 12H9" };
const ic = (n) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[n] || ""}"/></svg>`;

function fieldHTML(f, value) {
  const id = "f-" + f.name, v = value ?? f.default ?? "";
  const label = f.type === "checkbox" ? "" : `<label for="${id}">${esc(f.label)}${f.required ? "" : ' <span class="opt">(optional)</span>'}</label>`;
  const hint = f.hint ? `<p class="hint">${esc(f.hint)}</p>` : "", err = `<p class="err" data-err="${esc(f.name)}" role="alert"></p>`;
  const common = `id="${id}" name="${esc(f.name)}" ${f.required ? "required" : ""} ${f.disabled ? "disabled" : ""} ${f.autocomplete ? `autocomplete="${f.autocomplete}"` : ""}`;
  if (f.type === "checkbox") return `<label class="check"><input type="checkbox" name="${esc(f.name)}" ${v ? "checked" : ""} ${f.disabled ? "disabled" : ""}> ${esc(f.label)}</label>${hint}`;
  let c;
  if (f.type === "select") c = `<select ${common}>${f.required ? "" : '<option value="">None</option>'}${(f.options || []).map(([val, lab]) => `<option value="${esc(val)}" ${String(val) === String(v) ? "selected" : ""}>${esc(lab)}</option>`).join("")}</select>`;
  else if (f.type === "textarea") c = `<textarea ${common} rows="${f.rows || 4}">${esc(v)}</textarea>`;
  else c = `<input ${common} type="${f.type || "text"}" value="${esc(v)}" ${f.min !== undefined ? `min="${f.min}"` : ""} ${f.max !== undefined ? `max="${f.max}"` : ""} ${f.step ? `step="${f.step}"` : ""}>`;
  return `<div class="field ${f.bad ? "bad" : ""}">${label}${c}${hint}${err}</div>`;
}
function showErrors(form, e) {
  $$(".field", form).forEach((f) => f.classList.remove("bad")); $$("[data-err]", form).forEach((p) => (p.textContent = ""));
  let first = null;
  Object.entries(e.fields || {}).forEach(([name, msg]) => { const p = $(`[data-err="${CSS.escape(name)}"]`, form); if (p) { p.textContent = msg; p.closest(".field")?.classList.add("bad"); first = first || p.closest(".field")?.querySelector("input,select,textarea"); } });
  first?.focus(); return Boolean(first);
}
function readForm(form) {
  const out = {};
  new FormData(form).forEach((v, k) => { out[k] = typeof v === "string" ? v.trim() : v; });
  $$("input[type=checkbox]", form).forEach((c) => { out[c.name] = c.checked; });
  return out;
}

// ---------- modal ----------
let lastFocus = null;
function closeModal() { const m = $("#modal"); m.hidden = true; m.innerHTML = ""; lastFocus?.focus?.(); }
function openModal(html, wide = false) {
  lastFocus = document.activeElement; const m = $("#modal");
  m.innerHTML = `<div class="box ${wide ? "wide" : ""}" role="dialog" aria-modal="true">${html}</div>`; m.hidden = false;
  m.onclick = (e) => { if (e.target === m) closeModal(); };
  $("input:not([type=hidden]):not([disabled]),select,textarea,button", m)?.focus(); return m;
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) closeModal(); });
function openForm({ title, fields, values = {}, submit = "Save", onSubmit, wide = false, extra = "", onOpen }) {
  const m = openModal(`<h2>${esc(title)}</h2><form novalidate>${fields.map((f) => (f.html ? f.html : fieldHTML(f, values[f.name]))).join("")}${extra}<div class="alert" data-form-err hidden></div>
    <div class="actions"><button type="button" class="btn ghost" data-cancel>Cancel</button><button class="btn" type="submit">${esc(submit)}</button></div></form>`, wide);
  const form = $("form", m); $("[data-cancel]", m).onclick = closeModal; onOpen?.(form, m);
  form.onsubmit = async (e) => {
    e.preventDefault(); const btn = $("button[type=submit]", form), box = $("[data-form-err]", form); box.hidden = true; btn.disabled = true;
    try { await onSubmit(readForm(form), form); closeModal(); }
    catch (err) { if (!(err instanceof ApiError)) throw err; if (!showErrors(form, err) || err.status !== 400) { box.textContent = err.message; box.hidden = false; } }
    finally { btn.disabled = false; }
  };
}
function confirmBox(message, label = "Delete") {
  return new Promise((resolve) => {
    const m = openModal(`<h2>Are you sure?</h2><p>${esc(message)}</p><div class="actions"><button class="btn ghost" data-no>Cancel</button><button class="btn danger" data-yes>${esc(label)}</button></div>`);
    $("[data-no]", m).onclick = () => { closeModal(); resolve(false); }; $("[data-yes]", m).onclick = () => { closeModal(); resolve(true); };
  });
}

// ---------- charts and tables ----------
function lineChart(values, labels) {
  const W = 600, H = 150, pad = 22, max = Math.max(1, ...values), step = (W - pad * 2) / Math.max(1, values.length - 1);
  const pts = values.map((v, i) => [pad + i * step, H - pad - (v / max) * (H - pad * 2)]);
  const line = pts.map((p) => p.join(",")).join(" "), area = `${pad},${H - pad} ${line} ${pad + (values.length - 1) * step},${H - pad}`;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Line chart"><line x1="${pad}" y1="${H - pad}" x2="${W - pad}" y2="${H - pad}" stroke="#dde3ec"/>
    <polygon points="${area}" fill="#2457ff22"/><polyline points="${line}" fill="none" stroke="#2457ff" stroke-width="2"/>
    <text x="${pad}" y="${H - 6}">${esc(labels[0])}</text><text x="${W - pad}" y="${H - 6}" text-anchor="end">${esc(labels[labels.length - 1])}</text><text x="${pad}" y="12">max ${max}</text></svg>`;
}
function barChart(values, labels) {
  const W = 600, H = 150, pad = 22, max = Math.max(1, ...values), bw = (W - pad * 2) / values.length;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Bar chart">${values.map((v, i) => { const h = (v / max) * (H - pad * 2);
    return `<rect x="${pad + i * bw + 4}" y="${H - pad - h}" width="${bw - 8}" height="${h}" rx="2" fill="#2457ff"/><text x="${pad + i * bw + bw / 2}" y="${H - 7}" text-anchor="middle">${esc(labels[i])}</text><text x="${pad + i * bw + bw / 2}" y="${H - pad - h - 4}" text-anchor="middle">${v}</text>`; }).join("")}</svg>`;
}
function bars(rows, key = "name", val = "n") {
  if (!rows.length) return '<p class="muted">No data for this period.</p>';
  const max = Math.max(1, ...rows.map((r) => r[val]));
  return rows.map((r) => `<div class="barrow"><span class="lbl" title="${esc(r[key])}">${esc(r[key])}</span><span class="track"><i style="width:${(r[val] / max) * 100}%"></i></span><span class="num">${num(r[val])}</span></div>`).join("");
}
const tag = (text, kind = "") => `<span class="tag ${kind}">${esc(text)}</span>`;
const head = (title, sub = "", action = "") => `<div class="head"><div><h1>${esc(title)}</h1>${sub ? `<p>${esc(sub)}</p>` : ""}</div><div>${action}</div></div>`;
const table = (cols, rows, empty = "Nothing to show.") => (rows.length ? `<div class="tablewrap"><table><thead><tr>${cols.map(([l, c]) => `<th class="${c || ""}">${esc(l)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>` : `<div class="empty">${esc(empty)}</div>`);
const pager = (page, pages, total) => `<div class="pager"><span>${num(total)} result${total === 1 ? "" : "s"}</span><span><button class="btn line sm" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>Previous</button> Page ${page} of ${pages} <button class="btn line sm" data-page="${page + 1}" ${page >= pages ? "disabled" : ""}>Next</button></span></div>`;
function on(root, attr, fn) { $$(`[${attr}]`, root).forEach((b) => (b.onclick = (ev) => { ev.stopPropagation(); fn(b.getAttribute(attr), b); })); }

// ====================================================================== sign in, shell, router
function showLogin(message = "") {
  $("#app").hidden = true; $("#boot").hidden = true; $("#login").hidden = false; document.title = "Sign in · Admin Console";
  $("#login").innerHTML = `<div class="login-card"><span class="logo"><b>A</b> Admin Console</span><h1>Administrator sign in</h1><p>Authorised staff only. Every action is recorded.</p>
    <form id="lf" novalidate>${fieldHTML({ name: "email", label: "Email", type: "email", required: true, autocomplete: "username" })}${fieldHTML({ name: "password", label: "Password", type: "password", required: true, autocomplete: "current-password" })}
    <div class="alert ${message && !/ended/.test(message) ? "" : "info"}" id="lerr" ${message ? "" : "hidden"}>${esc(message)}</div><button class="btn" style="width:100%;justify-content:center" type="submit">Sign in</button></form>
    <a class="home-link" href="/#forgot">Forgot your password?</a>
    <a class="home-link" href="/">Back to Smart Agriculture home</a></div>`;
  $("#lf").onsubmit = async (e) => {
    e.preventDefault(); const f = readForm(e.target), box = $("#lerr"), btn = $("button", e.target); box.hidden = true; btn.disabled = true;
    try {
      await api("/api/auth/login", { method: "POST", body: { email: f.email, password: f.password, remember: false } });
      await enter();
    } catch (err) {
      if (!(err instanceof ApiError)) throw err;
      box.className = "alert"; box.textContent = err.message; box.hidden = false;
    } finally { btn.disabled = false; }
  };
  $("input", $("#lf")).focus();
}
const NAV = [
  ["Overview", [["dashboard", "Dashboard", "grid"]]],
  ["People", [["farmers", "Farmers", "users"], ["farms", "Farms", "farm"]]],
  ["Content", [["crops", "Crop catalog", "leaf"], ["diseases", "Disease catalog", "virus"], ["knowledge", "Knowledge", "book"], ["recommendations", "Recommendations", "spark"]]],
  ["Intelligence", [["models", "AI models", "cpu"], ["analytics", "Detection analytics", "chart"], ["reports", "Reports", "file"]]],
  ["System", [["admins", "Staff accounts", "shield"], ["audit", "Audit log", "log"], ["settings", "Settings", "cog"]]],
];
const VIEWS = {}; const ui = { q: "", page: 1, status: "", days: 30, year: new Date().getFullYear(), action: "" };

async function enter() {
  let me;
  try { me = await api("/api/admin/me"); }
  catch (err) {
    if (err.status === 403) { await api("/api/auth/logout", { method: "POST" }).catch(() => {}); state.user = null; return showLogin("This account is not an administrator."); }
    throw err;
  }
  state.user = me.user; state.isSuper = me.super; $("#login").hidden = true; $("#boot").hidden = true; $("#app").hidden = false;
  $("#side").innerHTML = `<span class="logo"><b>A</b> Admin Console</span>` + NAV.map(([g, items]) => `<h6>${esc(g)}</h6>` + items.map(([id, label, i]) => `<a href="#/${id}" data-nav="${id}">${ic(i)} ${esc(label)}</a>`).join("")).join("");
  $("#bar").innerHTML = `<h2 id="title"></h2><div class="who"><span><b>${esc(me.user.name)}</b> ${tag(me.super ? "Super administrator" : "Administrator", me.super ? "blue" : "")}</span><button class="btn line sm" id="out">${ic("out")} Sign out</button></div>`;
  $("#out").onclick = async () => { try { await api("/api/auth/logout", { method: "POST" }); } catch { /* ignore */ } state.user = null; history.replaceState(null, "", "/admin"); showLogin(); };
  if (!location.hash || !VIEWS[location.hash.replace(/^#\//, "").split("/")[0]]) history.replaceState(null, "", "/admin#/dashboard");
  route();
}
async function route(keep) {
  if (!state.user) return;
  const name = location.hash.replace(/^#\//, "").split("/")[0] || "dashboard", known = VIEWS[name] ? name : "dashboard";
  $$("[data-nav]").forEach((a) => (a.dataset.nav === known ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  const label = NAV.flatMap(([, i]) => i).find(([id]) => id === known)[1]; $("#title").textContent = label; document.title = `${label} · Admin Console`;
  const el = $("#view");
  try { await VIEWS[known](el); }
  catch (err) { if (!(err instanceof ApiError)) console.error(err); el.innerHTML = `<div class="panel empty">${esc(err.message || "Could not load this page.")}<p style="margin-top:10px"><button class="btn" id="retry">Try again</button></p></div>`; $("#retry").onclick = () => route(); }
  if (!keep) window.scrollTo(0, 0);
}
const rerender = () => route(true);
window.addEventListener("hashchange", () => { ui.q = ""; ui.page = 1; ui.status = ""; ui.action = ""; route(); });

// ====================================================================== views
VIEWS.dashboard = async (el) => {
  const d = await api("/api/admin/dashboard"), s = d.stats;
  const kpi = (v, l) => `<div class="kpi"><b>${num(v)}</b><span>${esc(l)}</span></div>`;
  el.innerHTML = head("Dashboard", "What is happening across the platform.") +
    `<div class="kpis">${kpi(s.farmers, "Farmers")}${kpi(s.new_farmers_7d, "New farmers (7 days)")}${kpi(s.farms, "Farms")}${kpi(Math.round(s.area_ha), "Hectares registered")}${kpi(s.crops_growing, "Crops growing")}${kpi(s.checks_30d, "Plant checks (30 days)")}${kpi(s.unrecognised_30d, "Not recognised (30 days)")}${kpi(s.harvest_kg_year, "Kg harvested this year")}</div>
    <div class="grid2"><section class="panel"><h3>Plant checks per day (30 days)</h3><div class="pad">${lineChart(d.checks_per_day.map((x) => x.count), d.checks_per_day.map((x) => x.date.slice(5)))}</div></section>
      <section class="panel"><h3>New farmers per week (8 weeks)</h3><div class="pad">${barChart(d.signups_per_week, d.signups_per_week.map((_, i) => (i === 7 ? "now" : `-${7 - i}w`)))}</div></section></div>
    <div class="grid3" style="margin-top:14px"><section class="panel"><h3>Top problems found (30 days)</h3><div class="pad">${bars(d.top_diseases.map((x) => ({ name: x.title, n: x.n })))}</div></section>
      <section class="panel"><h3>Most planted crops</h3><div class="pad">${bars(d.top_crops.map((x) => ({ name: cap(x.crop), n: x.n })))}</div></section>
      <section class="panel"><h3>Recent admin activity</h3><div class="pad">${d.recent_audit.length ? d.recent_audit.map((a) => `<div class="act"><b>${esc(a.action)}</b><span class="mono">${esc(dt(a.created_at).slice(5))}</span><span class="who2">${esc(a.actor_email || "system")}</span></div>`).join("") : '<p class="muted">Nothing yet.</p>'}<p style="margin-top:8px"><a href="#/audit">Open the audit log</a></p></div></section></div>`;
};

function listView(el, { title, sub, path, cols, row, filters = "", onRow, action = "" }) {
  return (async () => {
    const params = new URLSearchParams({ page: ui.page, ...(ui.q ? { q: ui.q } : {}), ...(ui.status ? { status: ui.status } : {}) });
    const r = await api(`${path}?${params}`);
    el.innerHTML = head(title, sub, action) + `<div class="filter"><input id="q" type="search" placeholder="Search…" value="${esc(ui.q)}" aria-label="Search">${filters}<button class="btn line" id="go">Search</button></div>
      <section class="panel">${table(cols, r.items.map(row), "No matches.")}${pager(r.page, r.pages, r.total)}</section>`;
    const search = () => { ui.q = $("#q").value.trim(); const st = $("#st"); if (st) ui.status = st.value; ui.page = 1; rerender(); };
    $("#go").onclick = search; $("#q").onkeydown = (e) => { if (e.key === "Enter") search(); }; $("#st")?.addEventListener("change", search);
    $$("[data-page]", el).forEach((b) => (b.onclick = () => { ui.page = Number(b.dataset.page); rerender(); }));
    if (onRow) $$("tr[data-id]", el).forEach((tr) => (tr.onclick = () => onRow(tr.dataset.id, r)));
    return r;
  })();
}
const activeTag = (a) => (a ? tag("Active", "green") : tag("Disabled", "red"));

VIEWS.farmers = (el) => listView(el, {
  title: "Farmers", sub: "Registered farmer accounts.", path: "/api/admin/farmers",
  filters: `<select id="st" aria-label="Status"><option value="">All statuses</option><option value="active" ${ui.status === "active" ? "selected" : ""}>Active</option><option value="disabled" ${ui.status === "disabled" ? "selected" : ""}>Disabled</option></select>`,
  cols: [["Name"], ["Phone"], ["District"], ["Farms", "num"], ["Checks", "num"], ["Status"], ["Last sign-in"], ["Joined"]],
  row: (f) => `<tr class="click" data-id="${f.id}"><td>${esc(f.name)}<span class="sub">${esc(f.email)}</span></td><td>${esc(f.phone || "–")}</td><td>${esc(f.district || "–")}</td><td class="num">${f.farms}</td><td class="num">${f.checks}</td><td>${activeTag(f.is_active)}</td><td class="mono">${esc(dt(f.last_login_at))}</td><td class="mono">${esc(day(f.created_at))}</td></tr>`,
  onRow: farmerDetail,
});
async function farmerDetail(id) {
  const d = await api(`/api/admin/farmers/${id}`), u = d.user;
  const m = openModal(`<h2>${esc(u.name)} ${activeTag(u.is_active)}</h2><dl class="dl"><dt>Email</dt><dd>${esc(u.email)}</dd><dt>Phone</dt><dd>${esc(d.profile.phone || "–")}</dd><dt>District</dt><dd>${esc(d.profile.district || "–")}</dd>
    <dt>Language</dt><dd>${d.profile.language === "rw" ? "Kinyarwanda" : "English"}</dd><dt>Reminders</dt><dd>${d.profile.notify_email ? "Email " : ""}${d.profile.notify_sms ? "SMS" : ""}${!d.profile.notify_email && !d.profile.notify_sms ? "Off" : ""}</dd>
    <dt>Joined</dt><dd class="mono">${esc(dt(u.created_at))}</dd><dt>Last sign-in</dt><dd class="mono">${esc(dt(u.last_login_at))}</dd></dl>
    <h3 style="margin:16px 0 6px">Farms (${d.farms.length})</h3>${table([["Name"], ["District"], ["Hectares", "num"]], d.farms.map((f) => `<tr><td>${esc(f.name)}</td><td>${esc(f.district || "–")}</td><td class="num">${num(f.size_ha, 2)}</td></tr>`), "No farms.")}
    <h3 style="margin:16px 0 6px">Crops</h3>${table([["Crop"], ["Farm"], ["Status"], ["Planted"]], d.crops.map((c) => `<tr><td>${esc(cap(c.crop))}</td><td>${esc(c.farm_name)}</td><td>${esc(cap(c.status))}</td><td class="mono">${esc(day(c.planting_date))}</td></tr>`), "No crops.")}
    <h3 style="margin:16px 0 6px">Latest plant checks</h3>${table([["When"], ["Result"], ["Confidence", "num"]], d.checks.map((c) => `<tr><td class="mono">${esc(dt(c.created_at))}</td><td>${esc(c.title)}${c.crop ? ` <span class="muted">· ${esc(c.crop)}</span>` : ""}</td><td class="num">${Math.round((c.confidence || 0) * 100)}%</td></tr>`), "No checks yet.")}
    <div class="actions"><button class="btn ghost" data-close>Close</button>${state.isSuper ? `<button class="btn line" data-role>Make Super Administrator</button><button class="btn danger line" data-del>Delete account</button>` : ""}
      <button class="btn ${u.is_active ? "danger line" : ""}" data-toggle>${u.is_active ? "Disable account" : "Enable account"}</button></div>`, true);
  $("[data-close]", m).onclick = closeModal;
  $("[data-toggle]", m).onclick = async () => { await api(`/api/admin/farmers/${id}/active`, { method: "POST", body: { active: !u.is_active } }); toast(u.is_active ? "Account disabled." : "Account enabled."); closeModal(); rerender(); };
  $("[data-role]", m)?.addEventListener("click", async () => { closeModal(); if (await confirmBox(`Give ${u.name} full Super Administrator access?`, "Make Super Administrator")) { await api(`/api/admin/users/${id}/role`, { method: "PUT", body: { role: "super_admin" } }); toast("Role changed."); rerender(); } });
  $("[data-del]", m)?.addEventListener("click", async () => { closeModal(); if (await confirmBox(`Delete ${u.name} and all their farms, crops, tasks, harvests and plant checks? This cannot be undone.`, "Delete account")) { await api(`/api/admin/farmers/${id}`, { method: "DELETE" }); toast("Account deleted."); rerender(); } });
}

VIEWS.farms = (el) => listView(el, {
  title: "Farms", sub: "Every farm registered by farmers.", path: "/api/admin/farms",
  cols: [["Farm"], ["Owner"], ["District"], ["Hectares", "num"], ["Soil"], ["Crops", "num"], ["Created"]],
  row: (f) => `<tr class="click" data-id="${f.id}"><td>${esc(f.name)}</td><td>${esc(f.owner_name)}<span class="sub">${esc(f.owner_email)}</span></td><td>${esc(f.district || "–")}</td><td class="num">${num(f.size_ha, 2)}</td><td>${esc(cap(f.soil_type || "–"))}</td><td class="num">${f.crops}</td><td class="mono">${esc(day(f.created_at))}</td></tr>`,
  onRow: async (id) => {
    const d = await api(`/api/admin/farms/${id}`), f = d.farm;
    const m = openModal(`<h2>${esc(f.name)}</h2><dl class="dl"><dt>Owner</dt><dd>${esc(f.owner_name)} (${esc(f.owner_email)})</dd><dt>Place</dt><dd>${esc([f.sector, f.district].filter(Boolean).join(", ") || "–")}</dd><dt>Size</dt><dd>${num(f.size_ha, 2)} ha</dd><dt>Soil / water</dt><dd>${esc(cap(f.soil_type || "–"))} · ${esc(cap(f.water_source || "–"))}</dd></dl>
      <h3 style="margin:16px 0 6px">Crops</h3>${table([["Crop"], ["Variety"], ["Hectares", "num"], ["Planted"], ["Harvest due"], ["Status"]], d.crops.map((c) => `<tr><td>${esc(cap(c.crop))}</td><td>${esc(c.variety || "–")}</td><td class="num">${num(c.area_ha, 2)}</td><td class="mono">${esc(day(c.planting_date))}</td><td class="mono">${esc(day(c.expected_harvest_date))}</td><td>${esc(cap(c.status))}</td></tr>`), "No crops on this farm.")}
      <div class="actions"><button class="btn ghost" data-close>Close</button>${state.isSuper ? '<button class="btn danger line" data-del>Delete farm</button>' : ""}</div>`, true);
    $("[data-close]", m).onclick = closeModal;
    $("[data-del]", m)?.addEventListener("click", async () => { closeModal(); if (await confirmBox(`Delete ${f.name} with its crops, tasks, growth notes and harvests?`, "Delete farm")) { await api(`/api/admin/farms/${id}`, { method: "DELETE" }); toast("Farm deleted."); rerender(); } });
  },
});

// ---------- crop catalog ----------
const FEATURES = [["N", "Nitrogen (kg/ha)"], ["P", "Phosphorus (kg/ha)"], ["K", "Potassium (kg/ha)"], ["temperature", "Temperature (°C)"], ["humidity", "Humidity (%)"], ["ph", "Soil pH"], ["rainfall", "Rainfall (mm/month)"]];
VIEWS.crops = async (el) => {
  const r = await api("/api/admin/catalog/crops");
  el.innerHTML = head("Crop catalog", "Crops farmers can pick, in English and Kinyarwanda. Crops the AI model knows also have ideal ranges used by the crop advisor.", '<button class="btn" id="add">Add crop</button>') +
    `<section class="panel">${table([["Crop"], ["Kinyarwanda"], ["Category"], ["Days to maturity", "num"], ["AI model"], ["Status"]], r.items.map((c) => `<tr class="click" data-id="${c.id}"><td>${esc(c.name_en)}</td><td>${esc(c.name_rw || "–")}</td><td>${esc(cap(c.category || "–"))}</td><td class="num">${c.days_to_maturity ?? "–"}</td><td>${c.is_model_crop ? tag("Model crop", "blue") + (c.requirements ? " " + tag("Custom ranges", "amber") : "") : "–"}</td><td>${c.active ? tag("Active", "green") : tag("Hidden", "")}</td></tr>`))}</section>`;
  const open = (c) => {
    const reqHtml = c && c.is_model_crop ? `<h3 style="margin:14px 0 6px">Ideal ranges (crop advisor)</h3><p class="hint" style="margin-bottom:8px">Leave as they are to use the built-in ranges${c.requirements ? ". Custom ranges are in use now" : ""}.</p>` +
      FEATURES.map(([k, l]) => { const cur = (c.requirements && c.requirements[k]) || c.defaults[k]; const dflt = c.defaults[k];
        return `<div class="row3" style="align-items:end"><div class="field"><label>${esc(l)}</label><input type="number" step="any" name="req_${k}_low" value="${cur.low}" aria-label="${esc(l)} low"></div><div class="field"><label>&nbsp;</label><input type="number" step="any" name="req_${k}_high" value="${cur.high}" aria-label="${esc(l)} high"></div><p class="hint" style="padding-bottom:16px">built-in ${dflt.low} to ${dflt.high}</p></div>`; }).join("") + '<p class="err" data-err="requirements"></p>' : "";
    openForm({ title: c ? `Edit ${c.name_en}` : "Add crop", wide: Boolean(c && c.is_model_crop), values: c || { active: true },
      fields: [{ name: "name_en", label: "Name (English)", required: true, disabled: Boolean(c) && c.is_model_crop }, { name: "name_rw", label: "Name (Kinyarwanda)" },
        { name: "category", label: "Category", type: "select", options: r.categories.map((x) => [x, cap(x)]) }, { name: "days_to_maturity", label: "Typical days from planting to harvest", type: "number", min: 1, max: 1500, hint: "Fills in the expected harvest date for farmers when they add this crop." },
        { name: "notes_en", label: "Notes (English)", type: "textarea", rows: 2 }, { name: "notes_rw", label: "Notes (Kinyarwanda)", type: "textarea", rows: 2 }, { name: "active", label: "Show to farmers", type: "checkbox" }], extra: reqHtml,
      onSubmit: async (d) => {
        const body = { ...d }; if (c && c.is_model_crop) { const reqs = {}; let changed = false;
          FEATURES.forEach(([k]) => { const lo = Number(d[`req_${k}_low`]), hi = Number(d[`req_${k}_high`]); reqs[k] = { low: lo, high: hi }; if (lo !== c.defaults[k].low || hi !== c.defaults[k].high) changed = true; delete body[`req_${k}_low`]; delete body[`req_${k}_high`]; });
          body.requirements = changed ? reqs : {}; if (c.name_en) body.name_en = c.name_en; }
        if (body.days_to_maturity === "") body.days_to_maturity = null;
        await api(c ? `/api/admin/catalog/crops/${c.id}` : "/api/admin/catalog/crops", { method: c ? "PUT" : "POST", body }); toast("Saved."); rerender(); } });
  };
  $("#add", el).onclick = () => open(null);
  $$("tr[data-id]", el).forEach((tr) => (tr.onclick = () => { const c = r.items.find((x) => String(x.id) === tr.dataset.id); open(c); }));
};

// ---------- disease catalog ----------
const D_TEXT = [["summary", "Summary"], ["spread", "How it spreads"], ["causes", "Causes"], ["see_expert_if", "Talk to an extension officer if"], ["risk_note", "Weather note"]];
const D_LISTS = [["symptoms", "Symptoms (one per line)"], ["immediate_actions", "What to do now"], ["organic_options", "Natural and organic options"], ["chemical_options", "Chemical options"], ["prevention", "Prevention"]];
VIEWS.diseases = async (el) => {
  const r = await api("/api/admin/catalog/diseases");
  el.innerHTML = head("Disease catalog", "The advice farmers see after a plant check. Edit the wording in English and Kinyarwanda. The disease list itself comes from the AI model and cannot be changed here.") +
    `<section class="panel">${table([["Disease"], ["Type"], ["English"], ["Kinyarwanda"]], r.items.map((x) => `<tr class="click" data-id="${esc(x.key)}"><td>${esc(x.en.display_name || x.key)}<span class="sub">${esc(x.rw.display_name || "")}</span></td><td>${esc(cap(x.category))}</td><td>${x.custom_en ? tag("Edited", "amber") : tag("Built-in")}</td><td>${x.custom_rw ? tag("Edited", "amber") : tag("Built-in draft")}</td></tr>`))}</section>
    <p class="muted" style="margin-top:10px">The built-in Kinyarwanda text is a draft. Ask a Kinyarwanda speaker and an agronomist to review it, then correct it here.</p>`;
  $$("tr[data-id]", el).forEach((tr) => (tr.onclick = () => editDisease(r.items.find((x) => x.key === tr.dataset.id))));
};
function editDisease(item) {
  let lang = "en";
  const m = openModal(`<h2>${esc(item.en.display_name || item.key)}</h2><div class="tabs" role="tablist"><button role="tab" data-tab="en" aria-selected="true">English</button><button role="tab" data-tab="rw" aria-selected="false">Kinyarwanda</button></div><div id="dform"></div>`, true);
  const draw = () => {
    const cur = item[lang], customised = lang === "en" ? item.custom_en : item.custom_rw;
    $("#dform", m).innerHTML = `<form novalidate>${lang === "rw" ? fieldHTML({ name: "display_name", label: "Name shown to farmers", required: true }, cur.display_name) : ""}
      ${D_TEXT.map(([k, l]) => fieldHTML({ name: k, label: l, type: "textarea", rows: 2, required: k === "summary" }, cur[k])).join("")}
      ${D_LISTS.map(([k, l]) => fieldHTML({ name: k, label: l, type: "textarea", rows: 4 }, (cur[k] || []).join("\n"))).join("")}
      <div class="alert" data-form-err hidden></div><div class="actions"><button type="button" class="btn ghost" data-cancel>Close</button>${customised ? '<button type="button" class="btn danger line" data-reset>Reset to built-in</button>' : ""}<button class="btn" type="submit">Save ${lang === "en" ? "English" : "Kinyarwanda"}</button></div></form>`;
    const form = $("form", m); $("[data-cancel]", m).onclick = closeModal;
    $("[data-reset]", m)?.addEventListener("click", async () => { if (await confirmBox("Go back to the built-in text for this language?", "Reset")) { await api(`/api/admin/catalog/diseases/${encodeURIComponent(item.key)}?lang=${lang}`, { method: "DELETE" }); toast("Reset."); closeModal(); rerender(); } });
    form.onsubmit = async (e) => {
      e.preventDefault(); const data = readForm(form), box = $("[data-form-err]", form); box.hidden = true;
      try { await api(`/api/admin/catalog/diseases/${encodeURIComponent(item.key)}`, { method: "PUT", body: { lang, data } }); toast("Saved. Farmers see it within seconds."); closeModal(); rerender(); }
      catch (err) { if (!(err instanceof ApiError)) throw err; if (!showErrors(form, err) || err.status !== 400) { box.textContent = err.message; box.hidden = false; } }
    };
  };
  $$("[data-tab]", m).forEach((b) => (b.onclick = () => { lang = b.dataset.tab; $$("[data-tab]", m).forEach((x) => x.setAttribute("aria-selected", String(x === b))); draw(); }));
  draw();
}

// ---------- knowledge and recommendations ----------
VIEWS.knowledge = async (el) => {
  const r = await api("/api/admin/knowledge");
  el.innerHTML = head("Agricultural knowledge", "Short guides published to farmers under Farming tips.", '<button class="btn" id="add">New article</button>') +
    `<section class="panel">${table([["Title"], ["Category"], ["Kinyarwanda"], ["Status"], ["Updated"]], r.items.map((a) => `<tr class="click" data-id="${a.id}"><td>${esc(a.title_en)}</td><td>${esc(a.category || "–")}</td><td>${a.title_rw ? tag("Yes", "green") : tag("Missing", "amber")}</td><td>${a.published ? tag("Published", "green") : tag("Draft")}</td><td class="mono">${esc(dt(a.updated_at))}</td></tr>`), "No articles yet.")}</section>`;
  const open = (a) => openForm({ title: a ? "Edit article" : "New article", wide: true, values: a || {}, submit: "Save",
    fields: [{ name: "title_en", label: "Title (English)", required: true }, { name: "title_rw", label: "Title (Kinyarwanda)" }, { name: "category", label: "Category", hint: "For example soil, pests, water." },
      { name: "body_en", label: "Text (English)", type: "textarea", rows: 7, required: true }, { name: "body_rw", label: "Text (Kinyarwanda)", type: "textarea", rows: 7 }, { name: "published", label: "Published (visible to farmers)", type: "checkbox" }],
    onSubmit: async (d) => { await api(a ? `/api/admin/knowledge/${a.id}` : "/api/admin/knowledge", { method: a ? "PUT" : "POST", body: d }); toast("Saved."); rerender(); },
    extra: a ? '<p><button type="button" class="btn danger line sm" data-del>Delete article</button></p>' : "",
    onOpen: (form) => $("[data-del]", form)?.addEventListener("click", async () => { if (await confirmBox("Delete this article?")) { await api(`/api/admin/knowledge/${a.id}`, { method: "DELETE" }); toast("Deleted."); closeModal(); rerender(); } }) });
  $("#add", el).onclick = () => open(null);
  $$("tr[data-id]", el).forEach((tr) => (tr.onclick = () => open(r.items.find((x) => String(x.id) === tr.dataset.id))));
};

VIEWS.recommendations = async (el) => {
  const [r, cat] = await Promise.all([api("/api/admin/recommendations"), api("/api/admin/catalog/crops")]);
  el.innerHTML = head("Recommendations", "Short advice shown on matching farmers' home page. Leave crop and district empty to show it to everyone.", '<button class="btn" id="add">New recommendation</button>') +
    `<section class="panel">${table([["Advice"], ["Crop"], ["District"], ["Window"], ["Status"]], r.items.map((x) => `<tr class="click" data-id="${x.id}"><td class="wrap">${esc(x.text_en)}</td><td>${esc(x.crop_key ? cap(x.crop_key) : "Any")}</td><td>${esc(x.district || "Any")}</td><td class="mono">${esc(x.starts_on ? day(x.starts_on) : "…")} → ${esc(x.ends_on ? day(x.ends_on) : "…")}</td><td>${x.active ? tag("Active", "green") : tag("Off")}</td></tr>`), "No recommendations yet.")}</section>`;
  const open = (x) => openForm({ title: x ? "Edit recommendation" : "New recommendation", values: x ? { ...x, starts_on: day(x.starts_on).replace("–", ""), ends_on: day(x.ends_on).replace("–", "") } : { active: true },
    fields: [{ name: "text_en", label: "Advice (English)", type: "textarea", rows: 2, required: true }, { name: "text_rw", label: "Advice (Kinyarwanda)", type: "textarea", rows: 2 },
      { name: "crop_key", label: "Only for farmers growing", type: "select", options: cat.items.filter((c) => c.active).map((c) => [c.key, c.name_en]) }, { name: "district", label: "Only in district" },
      { name: "starts_on", label: "Show from", type: "date" }, { name: "ends_on", label: "Show until", type: "date" }, { name: "active", label: "Active", type: "checkbox" }],
    onSubmit: async (d) => { await api(x ? `/api/admin/recommendations/${x.id}` : "/api/admin/recommendations", { method: x ? "PUT" : "POST", body: d }); toast("Saved."); rerender(); },
    extra: x ? '<p><button type="button" class="btn danger line sm" data-del>Delete</button></p>' : "",
    onOpen: (form) => $("[data-del]", form)?.addEventListener("click", async () => { if (await confirmBox("Delete this recommendation?")) { await api(`/api/admin/recommendations/${x.id}`, { method: "DELETE" }); toast("Deleted."); closeModal(); rerender(); } }) });
  $("#add", el).onclick = () => open(null);
  $$("tr[data-id]", el).forEach((tr) => (tr.onclick = () => open(r.items.find((y) => String(y.id) === tr.dataset.id))));
};

// ---------- AI models ----------
VIEWS.models = async (el) => {
  const r = await api("/api/admin/models"), u = r.usage, m = r.crop_metrics;
  const total = u.by_status_30d.reduce((a, x) => a + x.n, 0) || 0;
  el.innerHTML = head("AI models", "The model files the portal runs, how they are performing, and your own notes. Replacing a model file is done on the server by your technical team (the portal does not load uploaded files, for safety), followed by a restart.") +
    `<div class="kpis"><div class="kpi"><b>${num(u.disease_checks_30d)}</b><span>Plant checks (30 days)</span></div><div class="kpi"><b>${u.avg_confidence_30d == null ? "–" : Math.round(u.avg_confidence_30d * 100) + "%"}</b><span>Average confidence</span></div>
      <div class="kpi"><b>${num(u.crop_advice_30d)}</b><span>Crop advice requests</span></div><div class="kpi"><b>${r.disease_classes.length}</b><span>Disease classes</span></div>
      <div class="kpi"><b>${Math.round(r.thresholds.confident * 100)}% / ${Math.round(r.thresholds.uncertain * 100)}%</b><span>Confident / uncertain thresholds</span></div></div>
    <section class="panel"><h3>Model files</h3>${table([["File"], ["Type"], ["Version"], ["Size", "num"], ["Modified"], ["SHA-256"], ["Notes"]], r.items.map((f) => `<tr class="click" data-file="${esc(f.file_name)}"><td>${esc(f.file_name)}</td><td>${esc(cap(f.kind))}</td><td>${esc(f.version || "–")}</td><td class="num">${num(f.size_kb, 1)} KB</td><td class="mono">${esc(dt(f.modified))}</td><td class="mono" title="${esc(f.sha256)}">${esc(f.sha256.slice(0, 12))}…</td><td class="wrap">${esc(f.notes || "–")}</td></tr>`))}</section>
    <div class="grid2" style="margin-top:14px"><section class="panel"><h3>Plant check outcomes (30 days)</h3><div class="pad">${bars(u.by_status_30d.map((x) => ({ name: cap(x.status), n: x.n })))}${total ? "" : ""}</div></section>
      <section class="panel"><h3>Crop recommender (held-out test)</h3><div class="pad">${m ? `<dl class="dl">${Object.entries(m).filter(([, v]) => typeof v !== "object").map(([k, v]) => `<dt>${esc(cap(k.replace(/_/g, " ")))}</dt><dd>${typeof v === "number" ? (v <= 1 ? (v * 100).toFixed(1) + "%" : num(v, 2)) : esc(v)}</dd>`).join("")}</dl>` : '<p class="muted">No metrics file found.</p>'}</div></section></div>
    <section class="panel" style="margin-top:14px"><h3>Disease classes the model can recognise</h3><div class="pad">${r.disease_classes.map((c) => tag(c.replace(/_/g, " "))).join(" ")}</div></section>`;
  $$("tr[data-file]", el).forEach((tr) => (tr.onclick = () => { const f = r.items.find((x) => x.file_name === tr.dataset.file);
    openForm({ title: f.file_name, values: f, fields: [{ name: "version", label: "Version label", hint: "For example v2 or 2026-11 retrain." }, { name: "notes", label: "Notes", type: "textarea", rows: 4, hint: "What data it was trained on, accuracy, who approved it." }],
      extra: `<p class="mono muted" style="word-break:break-all">SHA-256 ${esc(f.sha256)}</p>`, onSubmit: async (d) => { await api(`/api/admin/models/${encodeURIComponent(f.file_name)}`, { method: "PUT", body: d }); toast("Saved."); rerender(); } }); }));
};

// ---------- analytics and reports ----------
VIEWS.analytics = async (el) => {
  const r = await api(`/api/admin/analytics?days=${ui.days}`);
  el.innerHTML = head("Disease detection analytics", "Plant checks run by farmers. Names and emails are never included.", `<span class="no-print"><select id="days" aria-label="Period" class="filter-select">${[7, 30, 90, 365].map((d) => `<option value="${d}" ${d === ui.days ? "selected" : ""}>Last ${d} days</option>`).join("")}</select> <a class="btn line" href="/api/admin/analytics/export?days=${ui.days}" download>Export CSV</a></span>`) +
    `<div class="kpis"><div class="kpi"><b>${num(r.total)}</b><span>Plant checks</span></div><div class="kpi"><b>${num(r.linked)}</b><span>Saved to a crop record</span></div><div class="kpi"><b>${r.total ? Math.round((r.by_status.find((x) => x.name === "unrecognised")?.n || 0) / r.total * 100) : 0}%</b><span>Not recognised</span></div></div>
    <div class="grid2"><section class="panel"><h3>By problem</h3><div class="pad">${bars(r.by_disease)}</div></section><section class="panel"><h3>By outcome</h3><div class="pad">${bars(r.by_status.map((x) => ({ name: cap(x.name), n: x.n })))}</div></section>
      <section class="panel"><h3>By crop</h3><div class="pad">${bars(r.by_crop.map((x) => ({ name: cap(x.name), n: x.n })))}</div></section><section class="panel"><h3>By district</h3><div class="pad">${bars(r.by_district)}</div></section>
      <section class="panel"><h3>Model confidence</h3><div class="pad">${bars(["0-50%", "50-70%", "70-85%", "85-100%"].map((b) => ({ name: b, n: r.confidence.find((x) => x.name === b)?.n || 0 })))}<p class="hint" style="margin-top:8px">Many results below 50% can mean poor photos or diseases the model was not trained on.</p></div></section></div>`;
  $("#days", el).onchange = (e) => { ui.days = Number(e.target.value); rerender(); };
};

VIEWS.reports = async (el) => {
  const r = await api(`/api/admin/reports/summary?year=${ui.year}`), years = Array.from({ length: 6 }, (_, i) => new Date().getFullYear() - i);
  el.innerHTML = head(`Reports · ${r.year}`, "System-wide totals.", `<span class="no-print"><select id="yr" aria-label="Year">${years.map((y) => `<option ${y === ui.year ? "selected" : ""}>${y}</option>`).join("")}</select> <button class="btn line" id="print">Print / PDF</button></span>`) +
    `<div class="kpis"><div class="kpi"><b>${num(r.new_farmers)}</b><span>New farmers in ${r.year}</span></div></div>
    <div class="grid2"><section class="panel"><h3>Farms by district</h3>${table([["District"], ["Farmers", "num"], ["Farms", "num"], ["Hectares", "num"]], r.districts.map((d) => `<tr><td>${esc(d.district)}</td><td class="num">${d.farmers}</td><td class="num">${d.farms}</td><td class="num">${num(d.area_ha, 1)}</td></tr>`), "No farms yet.")}</section>
      <section class="panel"><h3>Crops planted in ${r.year}</h3>${table([["Crop"], ["Plantings", "num"], ["Hectares", "num"]], r.crops.map((c) => `<tr><td>${esc(cap(c.crop))}</td><td class="num">${c.plantings}</td><td class="num">${num(c.area_ha, 1)}</td></tr>`), "No plantings.")}</section>
      <section class="panel"><h3>Harvests in ${r.year}</h3>${table([["Crop"], ["Kg", "num"], ["Income", "num"]], r.harvests.map((h) => `<tr><td>${esc(cap(h.crop))}</td><td class="num">${num(h.quantity_kg)}</td><td class="num">${num(h.revenue)}</td></tr>`), "No harvests.")}</section>
      <section class="panel no-print"><h3>Download data (CSV)</h3><div class="pad"><p class="muted" style="margin-bottom:10px">The farmers file contains names, emails and phone numbers. Downloads are written to the audit log.</p>${["farmers", "farms", "crops", "harvests"].map((t) => `<a class="btn line" style="margin:0 6px 6px 0" href="/api/admin/reports/export?type=${t}" download>${cap(t)}</a>`).join("")}</div></section></div>`;
  $("#yr", el).onchange = (e) => { ui.year = Number(e.target.value); rerender(); }; $("#print", el).onclick = () => window.print();
};

// ---------- administrators, audit, settings ----------
VIEWS.admins = async (el) => {
  const [r, experts] = await Promise.all([api("/api/admin/admins"), api("/api/admin/experts")]);
  const actions = state.isSuper ? '<button class="btn line" id="add-expert">Add expert</button> <button class="btn" id="add">Add Super Administrator</button>' : "";
  el.innerHTML = head("Super administrators and experts", "Manage full administrator access and expert accounts.", actions) +
    `<section class="panel">${table([["Name"], ["Role"], ["Status"], ["Last sign-in"], ["Created"], [""]], r.items.map((a) => `<tr><td>${esc(a.name)}<span class="sub">${esc(a.email)}</span></td><td>${tag("Super administrator", "blue")}</td><td>${activeTag(a.is_active)}</td><td class="mono">${esc(dt(a.last_login_at))}</td><td class="mono">${esc(day(a.created_at))}</td>
      <td class="num">${state.isSuper && a.id !== state.user.id ? `<button class="btn line sm ${a.is_active ? "danger" : ""}" data-active="${a.id}" data-now="${a.is_active ? 1 : 0}">${a.is_active ? "Disable" : "Enable"}</button> <button class="btn ghost sm" data-remove="${a.id}">Remove access</button>` : a.id === state.user.id ? '<span class="muted">You</span>' : ""}</td></tr>`))}</section>
    <section class="panel" style="margin-top:16px"><h3 style="padding:16px 16px 0">Experts</h3>${table([["Name"], ["Role"], ["Status"], ["Last sign-in"], ["Created"], [""]], experts.items.map((a) => `<tr><td>${esc(a.name)}<span class="sub">${esc(a.email)}</span></td><td>${tag("Expert", "blue")}</td><td>${activeTag(a.is_active)}</td><td class="mono">${esc(dt(a.last_login_at))}</td><td class="mono">${esc(day(a.created_at))}</td><td class="num">${state.isSuper ? `<button class="btn line sm ${a.is_active ? "danger" : ""}" data-expert-active="${a.id}" data-now="${a.is_active ? 1 : 0}">${a.is_active ? "Disable" : "Enable"}</button> <button class="btn ghost sm" data-remove-expert="${a.id}" data-name="${esc(a.name)}">Remove access</button>` : ""}</td></tr>`), "No expert accounts.")}</section>
    ${state.isSuper ? "" : '<p class="muted" style="margin-top:10px">Only a super administrator can add or change staff roles or access.</p>'}`;
  $("#add", el)?.addEventListener("click", () => openForm({ title: "Add Super Administrator", submit: "Create account",
    fields: [{ name: "name", label: "Full name", required: true }, { name: "email", label: "Email", type: "email", required: true },
      { name: "password", label: "Temporary password", type: "password", required: true, hint: "At least 10 characters with upper and lower case, a number and a symbol. Ask them to change it." }],
    onSubmit: async (d) => { await api("/api/admin/admins", { method: "POST", body: d }); toast("Super Administrator created."); rerender(); } }));
  $("#add-expert", el)?.addEventListener("click", () => openForm({ title: "Add expert", submit: "Create account",
    fields: [{ name: "name", label: "Full name", required: true }, { name: "email", label: "Email", type: "email", required: true },
      { name: "password", label: "Temporary password", type: "password", required: true, hint: "At least 10 characters with upper and lower case, a number and a symbol. Ask them to change it." }],
    onSubmit: async (d) => { await api("/api/admin/experts", { method: "POST", body: d }); toast("Expert account created."); rerender(); } }));
  on(el, "data-active", async (id, b) => { await api(`/api/admin/admins/${id}/active`, { method: "POST", body: { active: b.dataset.now !== "1" } }); toast("Updated."); rerender(); });
  on(el, "data-remove", async (id) => { if (await confirmBox("Remove administrator access? The account becomes an ordinary farmer account.", "Remove access")) { await api(`/api/admin/users/${id}/role`, { method: "PUT", body: { role: "farmer" } }); toast("Access removed."); rerender(); } });
  on(el, "data-expert-active", async (id, b) => { await api(`/api/admin/experts/${id}/active`, { method: "POST", body: { active: b.dataset.now !== "1" } }); toast("Expert account updated."); rerender(); });
  on(el, "data-remove-expert", async (id) => { if (await confirmBox("Remove expert access? The account becomes an ordinary farmer account.", "Remove access")) { await api(`/api/admin/users/${id}/role`, { method: "PUT", body: { role: "farmer" } }); toast("Expert access removed."); rerender(); } });
};

VIEWS.audit = async (el) => {
  const params = new URLSearchParams({ page: ui.page, ...(ui.q ? { q: ui.q } : {}), ...(ui.action ? { action: ui.action } : {}) });
  const r = await api(`/api/admin/audit?${params}`);
  el.innerHTML = head("Audit log", "Every administrator action, newest first. Entries cannot be edited or deleted.") +
    `<div class="filter"><input id="q" type="search" placeholder="Search person, target or detail…" value="${esc(ui.q)}" aria-label="Search"><select id="act" aria-label="Action"><option value="">All actions</option>${r.actions.map((a) => `<option ${a === ui.action ? "selected" : ""}>${esc(a)}</option>`).join("")}</select><button class="btn line" id="go">Search</button></div>
    <section class="panel">${table([["When"], ["Who"], ["Action"], ["Target"], ["Detail"], ["IP"]], r.items.map((a) => `<tr><td class="mono">${esc(dt(a.created_at))}</td><td>${esc(a.actor_email || "system")}</td><td>${tag(a.action, "blue")}</td><td class="mono">${esc([a.target_type, a.target_id].filter(Boolean).join(" #") || "–")}</td><td class="wrap mono" title="${esc(a.detail || "")}">${esc((a.detail || "–").slice(0, 160))}</td><td class="mono">${esc(a.ip || "–")}</td></tr>`), "No entries.")}${pager(r.page, r.pages, r.total)}</section>`;
  const search = () => { ui.q = $("#q").value.trim(); ui.action = $("#act").value; ui.page = 1; rerender(); };
  $("#go", el).onclick = search; $("#q", el).onkeydown = (e) => { if (e.key === "Enter") search(); }; $("#act", el).onchange = search;
  $$("[data-page]", el).forEach((b) => (b.onclick = () => { ui.page = Number(b.dataset.page); rerender(); }));
};

VIEWS.settings = async (el) => {
  const [s, st] = await Promise.all([api("/api/admin/settings"), api("/api/admin/reminders/status")]);
  const groups = [["Registration and language", ["registration_open", "default_language"]], ["Announcement banner (shown to farmers)", ["announcement_en", "announcement_rw"]], ["Reminders", ["reminders_enabled", "email_reminders", "sms_reminders", "sms_daily_limit", "reminder_lead_days"]]];
  const field = (k) => { const def = s.definitions[k], v = s.values[k], dis = !state.isSuper;
    if (def.type === "bool") return fieldHTML({ name: k, label: def.label, type: "checkbox", disabled: dis }, v);
    if (def.type === "choice") return fieldHTML({ name: k, label: def.label, type: "select", required: true, disabled: dis, options: def.options.map((o) => [o, o === "rw" ? "Kinyarwanda" : "English"]) }, v);
    if (def.type === "int") return fieldHTML({ name: k, label: def.label, type: "number", min: def.min, max: def.max, disabled: dis }, v);
    return fieldHTML({ name: k, label: def.label, type: "textarea", rows: 2, disabled: dis, required: true }, v); };
  el.innerHTML = head("Settings", state.isSuper ? "Changes take effect within a few seconds." : "Only a super administrator can change settings.") +
    `<div class="grid2"><form class="panel pad" id="sf" novalidate>${groups.map(([t, keys]) => `<h3 style="margin:${t.startsWith("Reg") ? 0 : 16}px 0 8px">${esc(t)}</h3>${keys.map(field).join("")}`).join("")}<div class="alert" data-form-err hidden></div>${state.isSuper ? '<button class="btn" type="submit">Save settings</button>' : ""}</form>
      <section class="panel pad"><h3 style="margin-bottom:8px">Reminder delivery</h3><dl class="dl"><dt>Email</dt><dd>${st.email_configured ? tag("Configured", "green") : tag("Not configured", "amber")}</dd><dt>SMS provider</dt><dd>${esc(st.sms_provider)} ${st.sms_ready ? tag("Ready", "green") : tag("Not ready", "amber")}</dd>
        <dt>Scheduler</dt><dd>${st.scheduler ? `On, daily after ${String(st.hour).padStart(2, "0")}:00 (${esc(st.timezone)})` : "Off. Run scripts/send_reminders.py from cron, or set REMINDER_SCHEDULER=1."}</dd><dt>Last run</dt><dd>${esc(st.last_run || "Never")}</dd></dl>
        <p class="hint" style="margin:10px 0">Email and SMS credentials are set on the server (.env), never in this console.</p>${state.isSuper ? '<button class="btn line" id="run">Send reminders now</button><div id="runout" style="margin-top:10px"></div>' : ""}</section></div>`;
  const form = $("#sf", el);
  form.onsubmit = async (e) => {
    e.preventDefault(); const box = $("[data-form-err]", form); box.hidden = true; const data = readForm(form);
    try { await api("/api/admin/settings", { method: "PUT", body: data }); toast("Settings saved."); }
    catch (err) { if (!(err instanceof ApiError)) throw err; if (!showErrors(form, err) || err.status !== 400) { box.textContent = err.message; box.hidden = false; } }
  };
  $("#run", el)?.addEventListener("click", async (ev) => { ev.target.disabled = true; try { const r = await api("/api/admin/reminders/run", { method: "POST" }); const x = r.stats;
    $("#runout", el).innerHTML = `<div class="alert ok">Done. Farmers checked: ${x.farmers}. New reminders: ${x.created}. Emails sent: ${x.emails}. SMS sent: ${x.sms}.${x.email_failed || x.sms_failed ? ` Failed: ${x.email_failed + x.sms_failed}.` : ""}</div>`; } finally { ev.target.disabled = false; } });
};

// ====================================================================== start
(async () => {
  try {
    const me = await api("/api/auth/me"); state.csrf = me.csrf; state.user = me.user;
    if (me.user) return enter();
    showLogin();
  } catch (err) { $("#boot").textContent = err.message || "The console could not start."; }
})();
})();
