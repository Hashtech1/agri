/* Expert Portal sign-in and dashboard shell. */
(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
  const state = { csrf: "", user: null };
  class ApiError extends Error {
    constructor(message, status) { super(message); this.status = status; }
  }

  async function api(path, { method = "GET", body } = {}) {
    const options = { method, credentials: "same-origin", headers: {} };
    if (method !== "GET") options.headers["X-CSRF-Token"] = state.csrf;
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    let response;
    try { response = await fetch(path, options); }
    catch { throw new ApiError("Cannot reach the server. Check your connection and try again.", 0); }
    let data;
    try { data = await response.json(); }
    catch { throw new ApiError("The server returned an invalid response.", response.status); }
    if (data.csrf) state.csrf = data.csrf;
    if (!response.ok || data.ok === false) throw new ApiError(data.error || "Something went wrong.", response.status);
    return data;
  }

  function showLogin(message = "") {
    $("#boot").hidden = true;
    const portal = $("#portal");
    portal.hidden = false;
    portal.innerHTML = `<div class="login-wrap"><section class="login-card">
      <div class="brand"><span class="brand-mark" aria-hidden="true">✦</span><span>Smart Agriculture<br>Expert Portal</span></div>
      <h1>Expert sign in</h1>
      <p class="muted">This workspace is for accounts provisioned as experts by a super administrator.</p>
      <form id="login-form" novalidate>
        <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="username" required></div>
        <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required></div>
        <p id="error" class="error" role="alert">${esc(message)}</p>
        <button id="submit" class="btn" type="submit">Sign in</button>
      </form>
      <a class="home-link" href="/#forgot">Forgot your password?</a>
      <a class="home-link" href="/">Back to Smart Agriculture home</a>
    </section></div>`;
    $("#login-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const button = $("#submit", form);
      const error = $("#error", form);
      button.disabled = true;
      error.textContent = "";
      try {
        const values = new FormData(form);
        const result = await api("/api/auth/login", {
          method: "POST",
          body: { email: values.get("email"), password: values.get("password"), remember: false },
        });
        if (result.user.role !== "expert") {
          await api("/api/auth/logout", { method: "POST" });
          throw new ApiError("This account is not an expert. Ask a super administrator to provision an expert account.", 403);
        }
        state.user = result.user;
        await showDashboard();
      } catch (err) {
        error.textContent = err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
      } finally {
        button.disabled = false;
      }
    });
  }

  async function signOut() {
    await api("/api/auth/logout", { method: "POST" });
    state.user = null;
    await start();
  }

  async function showDashboard() {
    const dashboard = await api("/api/expert/dashboard");
    const options = await api("/api/expert/options");
    const portal = $("#portal");
    portal.innerHTML = `<div class="shell">
      <aside class="side"><div class="brand"><span class="brand-mark" aria-hidden="true">✦</span><span>Expert Portal</span></div>
        <div class="nav-label">Workspace</div>
        <a class="nav-item active" href="#dashboard" data-section="dashboard">Overview</a>
        <a class="nav-item" href="#sources" data-section="sources">Knowledge sources</a>
        <a class="nav-item" href="#diagnoses" data-section="diagnoses">Diagnosis guides</a>
        <a class="nav-item" href="#treatments" data-section="treatments">Treatments</a>
        <a class="nav-item" href="#preventions" data-section="preventions">Prevention</a>
        <a class="nav-item" href="#recommendations" data-section="recommendations">Recommendations</a></aside>
      <div class="main">
        <header class="topbar"><span class="user">${esc(state.user.name)} · Expert</span><button id="signout" class="btn secondary">Sign out</button></header>
        <main id="expert-view" class="content">
          <h1>Expert dashboard</h1>
          <p class="muted">Manage verified agricultural guidance for the disease classes already recognized by the system.</p>
          <section class="cards" aria-label="Knowledge totals">
            ${[
              ["diagnoses", "Diagnosis guides"],
              ["treatments", "Treatment guides"],
              ["preventions", "Prevention guides"],
              ["sources", "Sources"],
            ].map(([key, label]) => `<div class="card"><strong>${Number(dashboard.knowledge[key]) || 0}</strong><span>${label}</span></div>`).join("")}
          </section>
          <section class="panel"><h2>Supported disease labels</h2>
            <p class="muted">Use only these existing classifier labels when adding knowledge. Crop-specific guidance must use a crop already in the system.</p>
            <div class="labels">${dashboard.disease_keys.map((key) => `<span class="label">${esc(key)}</span>`).join("")}</div>
          </section>
        </main>
      </div>
    </div>`;
    portal.querySelectorAll("[data-section]").forEach((link) => {
      link.addEventListener("click", async (event) => {
        event.preventDefault();
        portal.querySelectorAll("[data-section]").forEach((item) => item.classList.toggle("active", item === link));
        try {
          if (link.dataset.section === "dashboard") await renderDashboard(dashboard);
          else await renderSection(link.dataset.section, options);
        } catch (err) {
          $("#toast").textContent = err instanceof ApiError ? err.message : "Could not load this section.";
        }
      });
    });
    $("#signout").addEventListener("click", async (event) => {
      event.currentTarget.disabled = true;
      try { await signOut(); }
      catch (err) {
        event.currentTarget.disabled = false;
        $("#toast").textContent = err instanceof ApiError ? err.message : "Could not sign out.";
      }
    });
  }

  async function renderDashboard(dashboard) {
    const content = $("#expert-view");
    content.innerHTML = `<h1>Expert dashboard</h1>
      <p class="muted">Manage verified agricultural guidance for the disease classes already recognized by the system.</p>
      <section class="cards" aria-label="Knowledge totals">
        ${[
          ["diagnoses", "Diagnosis guides"],
          ["treatments", "Treatment guides"],
          ["preventions", "Prevention guides"],
          ["sources", "Sources"],
        ].map(([key, label]) => `<div class="card"><strong>${Number(dashboard.knowledge[key]) || 0}</strong><span>${label}</span></div>`).join("")}
      </section>
      <section class="panel"><h2>Supported disease labels</h2>
        <p class="muted">Use only these existing classifier labels. Crop-specific guidance must use a crop already in the system.</p>
        <div class="labels">${dashboard.disease_keys.map((key) => `<span class="label">${esc(key)}</span>`).join("")}</div>
      </section>`;
  }

  const SECTIONS = {
    sources: {
      title: "Knowledge sources", endpoint: "/api/expert/sources",
      fields: [
        ["title", "Title", "text", true], ["organization", "Organization", "text"],
        ["url", "URL", "url"], ["published_on", "Published on", "date"], ["notes", "Notes", "textarea"],
      ],
      summary: (item) => [item.organization, item.url, item.published_on, item.notes].filter(Boolean).join(" · "),
      label: (item) => item.title,
    },
    diagnoses: {
      title: "Diagnosis guides", endpoint: "/api/expert/diagnoses",
      fields: [
        ["disease_key", "Disease label", "disease", true], ["crop_id", "Crop (optional)", "crop"],
        ["scientific_name", "Scientific name", "text"], ["description", "Description", "textarea", true],
        ["affected_parts", "Affected parts (one per line)", "list"], ["symptoms", "Symptoms (one per line)", "list"],
        ["diagnostic_signs", "Diagnostic signs (one per line)", "list"], ["disease_patterns", "Disease patterns (one per line)", "list"],
        ["similar_diseases", "Similar diseases (one per line)", "list"], ["differential_guidance", "Differential guidance", "textarea"],
        ["identification_guidance", "Identification guidance", "textarea"], ["difficult_conditions", "Difficult conditions", "textarea"],
        ["source_id", "Source", "source"], ["active", "Active", "checkbox"],
      ],
      label: (item) => `${item.disease_key}${item.crop_name ? ` · ${item.crop_name}` : ""}`,
      summary: (item) => item.description,
    },
    treatments: {
      title: "Disease treatments", endpoint: "/api/expert/treatments",
      fields: [
        ["disease_key", "Disease label", "disease", true], ["crop_id", "Crop (optional)", "crop"],
        ["treatment_name", "Treatment name", "text", true], ["treatment_type", "Type", "treatment", true],
        ["description", "Description", "textarea", true], ["methods", "Methods (one per line)", "list"],
        ["application_instructions", "Application instructions", "textarea"], ["precautions", "Precautions", "textarea"],
        ["when_to_apply", "When to apply", "textarea"], ["safety_information", "Safety information (required for chemical)", "textarea"],
        ["source_id", "Source (required for chemical)", "source"], ["active", "Active", "checkbox"],
      ],
      label: (item) => `${item.treatment_name} · ${item.disease_key}`,
      summary: (item) => `${item.treatment_type}: ${item.description}`,
    },
    preventions: {
      title: "Disease prevention", endpoint: "/api/expert/preventions",
      fields: [
        ["disease_key", "Disease label", "disease", true], ["crop_id", "Crop (optional)", "crop"],
        ["category", "Category", "prevention", true], ["title", "Title", "text", true],
        ["guidance", "Guidance", "textarea", true], ["growth_stage", "Growth stage", "text"],
        ["conditions", "Conditions (JSON object)", "json"], ["source_id", "Source", "source"], ["active", "Active", "checkbox"],
      ],
      label: (item) => `${item.title} · ${item.disease_key}`,
      summary: (item) => item.guidance,
    },
    recommendations: {
      title: "Farming recommendations", endpoint: "/api/expert/recommendations",
      fields: [
        ["category", "Category", "recommendation", true], ["text_en", "Advice (English)", "textarea", true],
        ["text_rw", "Advice (Kinyarwanda)", "textarea"], ["crop_id", "Crop (optional)", "crop"],
        ["growth_stage", "Growth stage", "text"], ["environmental_conditions", "Environmental conditions (JSON object)", "json"],
        ["source_id", "Source", "source"], ["active", "Active", "checkbox"],
      ],
      label: (item) => `${item.category}: ${item.text_en}`,
      summary: (item) => `${item.crop_name || "All crops"}${item.growth_stage ? ` · ${item.growth_stage}` : ""}`,
    },
  };

  function fieldMarkup([name, label, kind, required], options, value) {
    const val = value ?? (name === "active" ? true : "");
    if (kind === "checkbox") return `<label class="field"><span>${esc(label)}</span><input name="${name}" type="checkbox" ${val ? "checked" : ""}></label>`;
    if (["disease", "crop", "source", "treatment", "prevention", "recommendation"].includes(kind)) {
      const entries = kind === "disease" ? options.disease_keys.map((v) => [v, v])
        : kind === "crop" ? options.crops.map((v) => [v.id, v.name_en])
          : kind === "source" ? options.sources.map((v) => [v.id, v.title])
            : kind === "treatment" ? options.treatment_types.map((v) => [v, v])
              : kind === "prevention" ? options.prevention_categories.map((v) => [v, v.replaceAll("_", " ")])
                : options.recommendation_categories.map((v) => [v, v.replaceAll("_", " ")]);
      return `<label class="field">${esc(label)}<select name="${name}" ${required ? "required" : ""}>
        ${required ? "" : '<option value="">Not specified</option>'}
        ${entries.map(([key, text]) => `<option value="${esc(key)}" ${String(key) === String(val) ? "selected" : ""}>${esc(text)}</option>`).join("")}
      </select></label>`;
    }
    if (kind === "textarea" || kind === "list" || kind === "json") {
      const content = kind === "list" ? (Array.isArray(val) ? val.join("\n") : val)
        : kind === "json" ? (typeof val === "object" ? JSON.stringify(val, null, 2) : val)
          : val;
      return `<label class="field">${esc(label)}<textarea name="${name}" rows="${kind === "textarea" ? 4 : 3}" ${required ? "required" : ""}>${esc(content)}</textarea></label>`;
    }
    return `<label class="field">${esc(label)}<input name="${name}" type="${kind}" value="${esc(val)}" ${required ? "required" : ""}></label>`;
  }

  function readKnowledgeForm(form, config) {
    const values = {};
    for (const [name, , kind] of config.fields) {
      const control = form.elements.namedItem(name);
      if (kind === "checkbox") values[name] = control.checked;
      else if (kind === "list") values[name] = control.value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
      else if (kind === "json") {
        try { values[name] = control.value.trim() ? JSON.parse(control.value) : {}; }
        catch { throw new ApiError(`Enter a valid JSON object for ${name.replaceAll("_", " ")}.`, 400); }
      } else values[name] = control.value.trim();
    }
    return values;
  }

  async function renderSection(sectionName, options) {
    const config = SECTIONS[sectionName];
    const response = await api(config.endpoint);
    const content = $("#expert-view");
    content.innerHTML = `<div class="section-head"><div><h1>${esc(config.title)}</h1><p class="muted">Expert-maintained guidance. Disease labels come from the existing model; sources and edits are recorded.</p></div>
      <button id="new-record" class="btn">Add entry</button></div>
      <div class="record-list">${response.items.length ? response.items.map((item) => `<article class="panel record">
        <div><h2>${esc(config.label(item))}</h2><p class="muted">${esc(config.summary(item) || "")}</p></div>
        <div class="record-actions"><button class="btn secondary" data-edit="${item.id}">Edit</button>
          ${item.active === false ? '<span class="muted">Inactive</span>' : `<button class="btn secondary" data-deactivate="${item.id}">Deactivate</button>`}
        </div></article>`).join("") : '<section class="panel"><p class="muted">No entries yet. Add one to begin building the knowledge base.</p></section>'}</div>`;
    $("#new-record").addEventListener("click", () => editRecord(sectionName, config, options));
    content.querySelectorAll("[data-edit]").forEach((button) => button.addEventListener("click", () => {
      const item = response.items.find((record) => String(record.id) === button.dataset.edit);
      editRecord(sectionName, config, options, item);
    }));
    content.querySelectorAll("[data-deactivate]").forEach((button) => button.addEventListener("click", async () => {
      if (!confirm(`Deactivate this ${sectionName.slice(0, -1)} entry?`)) return;
      try {
        await api(`/api/expert/${sectionName}/${button.dataset.deactivate}`, { method: "DELETE" });
        const fresh = await api("/api/expert/dashboard");
        await renderDashboard(fresh);
      } catch (err) {
        $("#toast").textContent = err instanceof ApiError ? err.message : "Could not deactivate this entry.";
      }
    }));
  }

  function editRecord(sectionName, config, options, item = null) {
    const content = $("#expert-view");
    content.innerHTML = `<h1>${item ? "Edit" : "Add"} ${esc(config.title.toLowerCase())}</h1>
      <p class="muted">A source is required, together with safety information, for chemical treatments.</p>
      <form id="knowledge-form" class="panel knowledge-form">
        ${config.fields.map((field) => fieldMarkup(field, options, item && item[field[0]])).join("")}
        <p id="form-error" class="error" role="alert"></p>
        <div class="form-actions"><button type="button" class="btn secondary" id="cancel-form">Cancel</button><button type="submit" class="btn">Save entry</button></div>
      </form>`;
    $("#cancel-form").addEventListener("click", () => renderSection(sectionName, options));
    $("#knowledge-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const button = form.querySelector('[type="submit"]');
      button.disabled = true;
      try {
        const values = readKnowledgeForm(form, config);
        await api(item ? `${config.endpoint}/${item.id}` : config.endpoint, {
          method: item ? "PUT" : "POST", body: values,
        });
        const dashboard = await api("/api/expert/dashboard");
        await renderDashboard(dashboard);
        document.querySelectorAll("[data-section]").forEach((link) => {
          link.classList.toggle("active", link.dataset.section === sectionName);
        });
        await renderSection(sectionName, options);
        $("#toast").textContent = "Knowledge entry saved.";
      } catch (err) {
        $("#form-error").textContent = err instanceof ApiError ? err.message : "Could not save this entry.";
      } finally {
        button.disabled = false;
      }
    });
  }

  async function start() {
    try {
      const me = await api("/api/auth/me");
      if (!me.user) return showLogin();
      if (me.user.role !== "expert") return showLogin("This signed-in account does not have Expert Portal access.");
      state.user = me.user;
      await showDashboard();
      $("#boot").hidden = true;
      $("#portal").hidden = false;
    } catch (err) {
      $("#boot").textContent = err instanceof ApiError ? err.message : "The Expert Portal could not start.";
    }
  }
  start();
})();
