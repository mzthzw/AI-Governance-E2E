/* Manage: review settings (jurisdictions, scope, profile), activity (agent requests + change log), test runs (external red-team and evals). */
const REGION = {eu: "European Union", uk: "United Kingdom", us: "United States", apac: "Asia-Pacific", americas: "Americas", international: "International"};
const RSTATUS = {pending: ["Waiting for agent", "clock"], "in-progress": ["Agent working", "loader-circle"], done: ["Done", "circle-check"], failed: ["Failed", "circle-alert"], cancelled: ["Cancelled", "ban"]};
const ago = (iso) => { if (!iso) return ""; const s = (Date.now() - new Date(iso)) / 1000; if (s < 60) return "just now"; if (s < 3600) return `${Math.round(s / 60)} min ago`; if (s < 86400) return `${Math.round(s / 3600)} h ago`; return fmtDate(iso.slice(0, 10)); };
const rstat = (s) => `<span class="rst ${esc(s)}">${icon((RSTATUS[s] || [s, "circle"])[1], "sm")}${esc((RSTATUS[s] || [s])[0])}</span>`;
const actorLabel = (a) => a === "app" ? "Review app" : a === "cli" ? "Terminal" : /^agent:/.test(a) ? "Coding agent" : a;

// ---------------------------------------------------------------- settings
function settingsFromData() {
  const d = S.d, m = d.meta, p = d.profile || {};
  return {settings: {name: m.system, owner: m.owner || "", jurisdictions: m.jurisdictions || [], resolved: m.jurisdictions_resolved || [], tags: p.tags || [], roles: p.roles || [],
    scope: m.scope || {include: [], exclude: []}, target: m.target || "", overrides: d.provision_overrides || [], lifecycle: m.lifecycle || {}}, options: null};
}
function compressJur(sel, presets) {
  const out = [], left = new Set(sel);
  ["eu", "us", "apac", "americas"].forEach((k) => { const ids = presets[k] || []; if (ids.length > 1 && ids.every((i) => left.has(i))) { out.push(k); ids.forEach((i) => left.delete(i)); } });
  return out.concat(sel.filter((i) => left.has(i)));
}

PAGES.settings = {
  title: "Settings",
  async render(view) {
    renderTopbar([...baseCrumbs(), ["Settings"]]);
    const live = LIVE.editable();
    let src;
    view.innerHTML = `<div class="page"><div class="empty">${icon("loader-circle", "spin")}<div>Loading settings…</div></div></div>`;
    try { src = live ? await api(sysApi()) : settingsFromData(); } catch (e) { view.innerHTML = `<div class="page"><div class="empty">${esc(e.message)}</div></div>`; return; }
    const base = src.settings, opt = src.options;
    const st0 = {name: base.name, owner: base.owner || "", jur: base.resolved.slice(), tags: base.tags.slice(), roles: base.roles.slice(),
      inc: (base.scope.include || []).join("\n"), exc: (base.scope.exclude || []).join("\n"), overrides: base.overrides.slice(),
      stage: (base.lifecycle || {}).stage || "", launched: (base.lifecycle || {}).launched || "", every: String((base.lifecycle || {}).review_every_days || ""), next: (base.lifecycle || {}).next_review || ""};
    const cur = JSON.parse(JSON.stringify(st0));
    let etag = src.etag, queue = true, pvTimer = null, pvSeq = 0;
    const jurs = opt ? opt.jurisdictions : base.resolved.map((id) => ({id, name: rShort(id), region: ""}));
    const regions = uniq(jurs.map((j) => j.region));
    const ro = live ? "" : "disabled";
    const tile = (j) => `<button class="jt${cur.jur.includes(j.id) ? " on" : ""}" data-j="${esc(j.id)}" ${ro}>${flag(j.id, true)}<span class="t"><b>${esc(rShort(j.id))}</b><small>${esc((j.status || "").replace(/-/g, " "))}${j.confidence && j.confidence !== "high" ? ` · ${esc(j.confidence)} confidence` : ""}</small></span><span class="tick">${icon("check", "sm")}</span></button>`;
    const chips = (all, sel, key) => all.map((t) => `<button class="tchip${sel.includes(t) ? " on" : ""}" data-${key}="${esc(t)}" ${ro}>${esc(t)}</button>`).join("");
    view.innerHTML = `<div class="page settings">
      <div class="ph"><div><h1>Settings</h1><p class="lede">What this review covers. ${live ? `Saving writes <span class="mono">reviews/${esc(LIVE.slug())}/assessment.json</span> in the repository, logs the change and rebuilds the review.` : ""}</p></div></div>
      ${live ? "" : `<div class="callout" style="margin-bottom:24px">${icon("lock")}<div><b>Read-only here.</b> ${LIVE.snapshot() ? "Published snapshots never change." : "Open the app with <span class='mono'>./aigov serve</span> to edit, or use the terminal:"}
        ${cmdBlock(`./aigov set ${LIVE.cmdSys()} --add-jurisdiction us-co --include "src/agent/**" --preview`)}</div></div>`}
      <section class="sset"><div class="sset-h"><h2>Jurisdictions</h2><p>Where the system is offered or used. Each one adds its laws' obligations to the review.</p>
        ${opt ? `<div class="presets">${Object.keys(opt.presets).map((k) => `<button class="btn sm" data-preset="${k}" ${ro}>${esc(k === "global" ? "Global" : k.toUpperCase().replace("AMERICAS", "Americas").replace("APAC", "APAC"))}</button>`).join("")}<button class="btn sm ghost" data-preset="" ${ro}>Clear</button></div>` : ""}</div>
        <div>${regions.map((rg) => `<div class="jgroup"><div class="jgroup-h">${esc(REGION[rg] || rg || "Selected")}</div><div class="jgrid">${jurs.filter((j) => j.region === rg).map(tile).join("")}</div></div>`).join("")}</div></section>
      <section class="sset"><div class="sset-h"><h2>Code scope</h2><p>The part of the code base this review covers. The scanner and the coding agent look only here. Globs, relative to the target.</p></div>
        <div><div class="fld"><label>Target</label><div class="mono small" style="padding:7px 0">${esc(base.target || "not recorded")}</div></div>
          <div class="grid-2" style="gap:16px"><div class="fld"><label for="sinc">Include</label><textarea id="sinc" rows="4" class="mono" placeholder="Everything in the target" ${ro}>${esc(cur.inc)}</textarea></div>
          <div class="fld"><label for="sexc">Exclude</label><textarea id="sexc" rows="4" class="mono" placeholder="e.g. tests/**" ${ro}>${esc(cur.exc)}</textarea></div></div></div></section>
      <section class="sset"><div class="sset-h"><h2>Roles</h2><p>Your organisation's role under the laws. Providers and deployers carry different obligations.</p></div>
        <div class="tchips" id="sroles">${chips(opt ? opt.roles : cur.roles, cur.roles, "role")}</div></section>
      <section class="sset"><div class="sset-h"><h2>Risk profile</h2><p>Facts about the system. They decide which provisions apply, so keep them accurate.</p></div>
        <div class="tchips" id="stags">${chips(opt ? opt.tags : cur.tags, cur.tags, "tag")}</div></section>
      <section class="sset"><div class="sset-h"><h2>Ownership</h2><p>Shown on the review and in the registry.</p></div>
        <div class="grid-2" style="gap:16px"><div class="fld"><label for="sname">System name</label><input class="input" id="sname" value="${esc(cur.name)}" ${ro}></div>
        <div class="fld"><label for="sowner">Owner</label><input class="input" id="sowner" value="${esc(cur.owner)}" placeholder="Team or person accountable" ${ro}></div></div></section>
      <section class="sset"><div class="sset-h"><h2>Lifecycle</h2><p>Where the system is in its life and how often it is reviewed again. ${S.d.lifecycle && S.d.lifecycle.next_review ? `Next review: <b>${esc(fmtDate(S.d.lifecycle.next_review))}</b>.` : ""}</p></div>
        <div><div class="grid-2" style="gap:16px"><div class="fld"><label for="lstage">Stage</label><select class="input" id="lstage" ${ro}>${["", "pre-production", "pilot", "production", "retired"].map((k) => `<option value="${k}"${cur.stage === k ? " selected" : ""}>${k ? esc(STAGE[k]) : "Not set (pre-production)"}</option>`).join("")}</select></div>
          <div class="fld"><label for="llaunch">Live since</label><input class="input" type="date" id="llaunch" value="${esc(cur.launched)}" ${ro}></div></div>
          <div class="grid-2" style="gap:16px"><div class="fld"><label for="levery">Review every (days)</label><input class="input" type="number" min="7" max="1825" id="levery" value="${esc(cur.every)}" placeholder="${(opt && opt.default_review_days) || 365}" ${ro}><div class="hint">Counted from the last published snapshot.</div></div>
          <div class="fld"><label for="lnext">Next review <span class="faint">(overrides the cycle)</span></label><input class="input" type="date" id="lnext" value="${esc(cur.next)}" ${ro}></div></div></div></section>
      <section class="sset"><div class="sset-h"><h2>Applicability overrides</h2><p>Provisions whose computed applicability was overruled, with the reason. Add one from any obligation's page.</p></div>
        <div id="sov"></div></section>
      <div style="height:90px"></div>
    </div>
    <div class="savebar" id="sbar"><div class="sb-in"><div class="sb-l" id="sbl"></div>
      <label class="small" style="display:flex;gap:6px;align-items:center" id="sq"><input type="checkbox" checked> Ask the agent to assess newly relevant controls</label>
      <button class="btn" id="sdisc">Discard</button><button class="btn primary" id="ssave">${icon("check", "sm")}Save changes</button></div></div>`;
    const drawOv = () => { $("#sov").innerHTML = cur.overrides.length ? `<div class="list">${cur.overrides.map((o) => { const p = S.x.prov[o.id];
      return `<div class="row" style="grid-template-columns:minmax(0,1fr) 140px 32px;cursor:default"><div class="two"><div class="t">${p ? `<a href="${L.prov(o.id)}">${flag(p.regime)} ${esc(p.ref)} · ${esc(p.title)}</a>` : esc(o.id)}</div><div class="s">${esc(o.rationale || "")}</div></div>
        <span class="small">${esc(APPL[o.applicability] || o.applicability || o.status || "")}</span>${live ? `<button class="btn icon sm ghost" data-rmov="${esc(o.id)}" data-tip="Remove override">${icon("trash-2", "sm")}</button>` : "<span></span>"}</div>`; }).join("")}</div>`
      : `<div class="small muted">No overrides.</div>`; };
    drawOv();
    const patch = () => {
      const p = {};
      if (cur.name !== st0.name) p.name = cur.name;
      if (cur.owner !== st0.owner) p.owner = cur.owner;
      if (cur.jur.slice().sort().join() !== st0.jur.slice().sort().join()) p.jurisdictions = compressJur(jurs.map((j) => j.id).filter((i) => cur.jur.includes(i)), opt ? opt.presets : {});
      if (cur.tags.slice().sort().join() !== st0.tags.slice().sort().join()) p.tags = cur.tags;
      if (cur.roles.slice().sort().join() !== st0.roles.slice().sort().join()) p.roles = cur.roles;
      if (cur.inc !== st0.inc || cur.exc !== st0.exc) p.scope = {include: cur.inc.split("\n").map((s) => s.trim()).filter(Boolean), exclude: cur.exc.split("\n").map((s) => s.trim()).filter(Boolean)};
      const lc = {};
      [["stage", "stage"], ["launched", "launched"], ["every", "review_every_days"], ["next", "next_review"]].forEach(([k, key]) => { if (cur[k] !== st0[k]) lc[key] = cur[k]; });
      if (Object.keys(lc).length) p.lifecycle = lc;
      const rm = st0.overrides.filter((o) => !cur.overrides.some((c) => c.id === o.id)).map((o) => ({id: o.id, remove: true}));
      if (rm.length) p.overrides = rm;
      return p;
    };
    const delta = (a, b, lbl, good) => `<span class="dl"><span class="muted">${lbl}</span> <b>${a}</b>${a !== b ? ` ${icon("arrow-right", "sm")} <b class="${good == null ? "" : (b < a) === good ? "up" : "down"}">${b}</b>` : ""}</span>`;
    const update = () => {
      const p = patch(), n = Object.keys(p).length;
      LIVE.dirty = n > 0;
      $("#sbar").classList.toggle("on", n > 0);
      if (!n) return;
      $("#sbl").innerHTML = `<span class="small muted">${icon("loader-circle", "sm spin")} Working out the impact…</span>`;
      clearTimeout(pvTimer);
      const seq = ++pvSeq;
      pvTimer = setTimeout(async () => {
        try {
          const pv = await api(sysApi("/preview"), {patch: p});
          if (seq !== pvSeq) return;
          const b = pv.before, a = pv.after;
          $("#sbl").innerHTML = `<div class="sb-ch">${pv.changes.map((c) => `<span class="tag outline">${esc(c)}</span>`).join("")}</div>
            <div class="sb-im">${delta(b.applicable + b.upcoming, a.applicable + a.upcoming, "Obligations", null)}${delta(b.mandatory_gaps, a.mandatory_gaps, "Mandatory gaps", true)}
            <span class="dl"><span class="muted">Verdict</span> ${verdictPill(b.verdict)}${a.verdict !== b.verdict ? ` ${icon("arrow-right", "sm")} ${verdictPill(a.verdict)}` : ""}</span>
            ${pv.new_unassessed.length ? `<span class="dl"><span class="muted">Newly relevant, not assessed</span> <b class="mono">${esc(pv.new_unassessed.join(", "))}</b></span>` : ""}</div>`;
          $("#sq").style.display = pv.new_unassessed.length ? "" : "none";
        } catch (e) { if (seq === pvSeq) $("#sbl").innerHTML = `<span class="small" style="color:var(--gap)">${esc(e.message)}</span>`; }
      }, 300);
    };
    if (!live) return;
    view.querySelector(".settings").addEventListener("click", (e) => {
      const t = e.target.closest("[data-j],[data-tag],[data-role],[data-preset],[data-rmov]"); if (!t) return;
      if (t.dataset.j) { const id = t.dataset.j; cur.jur = cur.jur.includes(id) ? cur.jur.filter((x) => x !== id) : cur.jur.concat(id); t.classList.toggle("on"); }
      else if (t.dataset.tag) { const id = t.dataset.tag; cur.tags = cur.tags.includes(id) ? cur.tags.filter((x) => x !== id) : cur.tags.concat(id); t.classList.toggle("on"); }
      else if (t.dataset.role) { const id = t.dataset.role; cur.roles = cur.roles.includes(id) ? cur.roles.filter((x) => x !== id) : cur.roles.concat(id); t.classList.toggle("on"); }
      else if (t.dataset.preset !== undefined) { const ids = t.dataset.preset ? opt.presets[t.dataset.preset] : []; const all = t.dataset.preset && ids.every((i) => cur.jur.includes(i));
        cur.jur = !t.dataset.preset ? [] : all ? cur.jur.filter((i) => !ids.includes(i)) : uniq(cur.jur.concat(ids)); $$(".jt").forEach((b) => b.classList.toggle("on", cur.jur.includes(b.dataset.j))); }
      else if (t.dataset.rmov) { cur.overrides = cur.overrides.filter((o) => o.id !== t.dataset.rmov); drawOv(); }
      update();
    });
    $("#sinc").oninput = (e) => { cur.inc = e.target.value; update(); };
    $("#sexc").oninput = (e) => { cur.exc = e.target.value; update(); };
    $("#sname").oninput = (e) => { cur.name = e.target.value; update(); };
    $("#sowner").oninput = (e) => { cur.owner = e.target.value; update(); };
    [["#lstage", "stage"], ["#llaunch", "launched"], ["#levery", "every"], ["#lnext", "next"]].forEach(([sel, k]) => { $(sel).oninput = $(sel).onchange = (e) => { cur[k] = e.target.value; update(); }; });
    $("#sq input").onchange = (e) => (queue = e.target.checked);
    $("#sdisc").onclick = () => { LIVE.dirty = false; PAGES.settings.render(view); };
    $("#ssave").onclick = async (ev) => {
      ev.currentTarget.disabled = true;
      try {
        const j = await saveSettings(patch(), {etag, queue});
        LIVE.dirty = false;
        toast(j.request ? `Saved. ${j.request.id} asks the agent to assess the new controls` : "Saved to the repository");
        if (j.request) LIVE.watch(true);
        await refreshCatalog(j.catalog);
      } catch (e) {
        ev.currentTarget.disabled = false;
        toast(e.status === 409 ? "Someone (probably the agent) changed this review meanwhile. Reload to see it." : e.message);
      }
    };
  },
};

// ---------------------------------------------------------------- activity
PAGES.activity = {
  title: "Activity",
  async render(view) {
    renderTopbar([...baseCrumbs(), ["Activity"]]);
    const live = LIVE.editable();
    let j = live ? LIVE.act : S.d.activity;
    if (live && (!j || this.stale !== false)) { try { j = await api(sysApi("/activity")); LIVE.act = j; } catch (e) { j = S.d.activity || {requests: [], history: []}; } }
    j = j || {requests: [], history: []};
    const reqs = j.requests || [], hist = j.history || [];
    const open = reqs.filter((r) => ["pending", "in-progress"].includes(r.status));
    const files = (r) => live ? `<a class="btn sm ghost" href="${sysApi(`/requests/${enc(r.id)}/brief`)}" target="_blank">${icon("file-text", "sm")}Brief</a>${r.status !== "pending" && r.agent ? `<a class="btn sm ghost" href="${sysApi(`/requests/${enc(r.id)}/log`)}" target="_blank">${icon("terminal", "sm")}Log</a>` : ""}${r.status === "pending" ? `<button class="btn sm ghost" data-cancel="${esc(r.id)}">${icon("x", "sm")}Cancel</button>` : ""}`
      : `<span class="mono small faint">requests/${esc(r.id)}.md</span>`;
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Activity</h1><p class="lede">Work requested from the coding agent and every change made to this review, from the app, the terminal or the agent.</p></div>
        <div class="actions">${S.d.findings.length || S.d.controls.length ? `<button class="btn" id="anew">${icon("send", "sm")}New request</button>` : ""}</div></div>
      <div class="agentbar ${live ? (BOOT.agent ? "auto" : "wait") : "off"}">${icon(live ? (BOOT.agent ? "play" : "terminal") : "lock")}
        <div>${live ? (BOOT.agent ? `<b>Requests run automatically.</b> <span class="muted">The server was started with <span class="mono">--agent</span>; each request starts your coding agent with its brief.</span>`
          : `<b>Requests wait for your coding agent.</b> <span class="muted">In the agent's terminal run</span>`) : `<b>Read-only.</b> <span class="muted">Start <span class="mono">./aigov serve</span> to send requests from here. From the terminal:</span>`}</div>
        ${live && !BOOT.agent ? cmdBlock("./aigov inbox --wait") : live ? "" : cmdBlock(`./aigov inbox`)}</div>
      <section class="sec"><div class="sec-h"><h2>Requests to the agent</h2><span class="sub">${open.length ? `${open.length} open` : "None open"}</span></div>
        ${reqs.length ? `<div class="list">${reqs.map((r, i) => `<div class="row req" style="--i:${i}">
          ${rstat(r.status)}<div class="two"><div class="t">${esc(describeRequest(r))}${(r.paths || []).length ? ` <span class="tag outline mono" data-tip="Scope for this request">${esc(r.paths.join(", "))}</span>` : ""}</div>
          <div class="s">${r.result ? esc(r.result) : r.note ? esc(r.note) : ""}</div></div>
          <span class="small muted">${esc(actorLabel(r.source))} · ${esc(ago(r.created))}</span><span class="mono small faint">${esc(r.id)}</span><span class="acts">${files(r)}</span></div>`).join("")}</div>`
        : `<div class="card"><div class="empty">${icon("send")}<div>No requests yet. Use <b>Re-check with agent</b> on a control, finding or law, or <b>New request</b> above.</div></div></div>`}</section>
      <section class="sec"><div class="sec-h"><h2>Change history</h2><span class="sub">From <span class="mono">history.jsonl</span></span></div>
        ${hist.length ? `<div class="hist">${hist.map((h, i) => `<div class="h-it" style="--i:${i}"><span class="h-dot ${esc(h.action)}">${icon({settings: "sliders-horizontal", mark: "square-pen", attach: "flask-conical", request: "send", publish: "lock", start: "play", adopt: "folder-open", incident: "shield-alert", decide: "book-open", answer: "message-circle"}[h.action] || "circle-dot", "sm")}</span>
          <div><div>${esc(h.summary)}</div><div class="small muted">${esc(actorLabel(h.actor))}${/^agent:/.test(h.actor) ? ` <span class="mono">${esc(h.actor.slice(6))}</span>` : ""} · ${esc(ago(h.at))}</div></div></div>`).join("")}</div>`
        : `<div class="small muted">No changes recorded.</div>`}</section></div>`;
    $$("[data-cancel]", view).forEach((b) => b.onclick = async () => { try { await api(sysApi(`/requests/${enc(b.dataset.cancel)}/cancel`), {}); toast("Request cancelled"); PAGES.activity.render(view); } catch (e) { toast(e.message); } });
    const nb = $("#anew"); if (nb) nb.onclick = () => newRequestDialog();
    if (live) LIVE.watch();
  },
};
function newRequestDialog() {
  const gaps = S.d.controls.filter((c) => ["gap", "partial", "unverified"].includes(c.status));
  const laws = S.d.regimes.filter((r) => S.d.provisions.some((p) => p.regime === r.id && p.status && ["gap", "partial", "unverified", "not-assessed"].includes(p.status) && S.x.live(p)));
  dialog({title: "New request", sub: "Pick what the agent should look at", body: `<div class="links">
      ${laws.map((r) => `<button class="link-row" data-law="${esc(r.id)}">${flag(r.id)}<span style="min-width:0"><div class="t">Re-check the gaps for ${esc(rShort(r.id))}</div><div class="s">${esc(r.name)}</div></span>${icon("chevron-right", "go")}</button>`).join("")}
      ${gaps.slice(0, 12).map((c) => `<button class="link-row" data-ctl="${esc(c.id)}"><span class="mono muted" style="width:56px">${esc(c.id)}</span><span style="min-width:0"><div class="t">${esc(c.title)}</div></span>${st(c.status)}</button>`).join("")}</div>`,
    onMount(el, close) { el.addEventListener("click", (e) => { const b = e.target.closest("[data-law],[data-ctl]"); if (!b) return; close();
      setTimeout(() => b.dataset.law ? lawRequest(b.dataset.law) : requestDialog({title: `Re-check ${b.dataset.ctl}`, targets: {controls: [b.dataset.ctl]}, paths: pathsFor([b.dataset.ctl])}), 160); }); }});
}
function lawRequest(rid) {
  const ps = (S.x.provByReg[rid] || []).filter((p) => S.x.live(p));
  const cids = uniq(ps.flatMap((p) => Object.entries(p.control_status || {}).filter(([, s]) => s !== "met" && s !== "not-applicable").map(([c]) => c)));
  requestDialog({title: `Re-check the gaps for ${esc(rShort(rid))}`, targets: {law: rid}, paths: [],
    context: `<div class="callout" style="margin-bottom:16px">${flag(rid)}<div><b>${plural(cids.length, "control")}</b> keep ${esc(rShort(rid))} from green: <span class="mono">${esc(cids.join(", ") || "none")}</span>. Once the product team has made changes, the agent re-reads the code with the requirement, the provisions each one blocks, the current evidence and the exact commands to record the result.</div></div>`});
}

// ---------------------------------------------------------------- test runs
const OUTCOME = {fail: ["Failures", "gap"], pass: ["Passed", "met"], recorded: ["Recorded", "unverified"]};
const outcome = (o) => `<span class="st ${OUTCOME[o] ? OUTCOME[o][1] : ""}">${esc(OUTCOME[o] ? OUTCOME[o][0] : o)}</span>`;
const passBar = (r) => r ? `<div class="pbar" data-tip="${r.failed} of ${r.total} failed"><span style="flex-grow:${r.total - r.failed}" class="met"></span><span style="flex-grow:${r.failed}" class="gap"></span></div>` : `<span class="small faint">not parsed</span>`;
const srcLink = (t) => { const s = t.source || {};
  if (s.type === "url") return `<a href="${esc(s.ref)}" target="_blank" rel="noopener" class="mono small">${esc(s.ref)} ${icon("external-link", "sm")}</a>`;
  if (s.type === "file" && LIVE.slug()) { const p = `${LIVE.slug()}/${s.ref}`; return `<a class="mono small" href="${S.mode === "server" ? "/f/" + p.split("/").map(enc).join("/") : (BOOT.portfolio ? p : "../" + s.ref).split("/").map(enc).join("/")}" download>${esc(s.ref)} ${icon("download", "sm")}</a>`; }
  return `<span class="mono small">${esc(s.ref || "")}</span>`; };

PAGES.tests = {
  title: "Test runs",
  csv() { return [["ID", "Name", "Kind", "Tool", "Run date", "Outcome", "Total", "Failed", "Controls", "Source"], ...(S.d.test_runs || []).map((t) => [t.id, t.name, t.kind, t.tool, t.run_date, t.outcome, (t.results || {}).total, (t.results || {}).failed, (t.controls || []).join(" "), (t.source || {}).ref])]; },
  render(view, r) {
    if (r.id) return testPage(view, r.id);
    renderTopbar([...baseCrumbs(), ["Test runs"]]);
    const runs = (S.d.test_runs || []).slice().sort((a, b) => (b.run_date || "").localeCompare(a.run_date || ""));
    const warn = testWarnings();
    const cols = "72px minmax(0,1fr) 110px 110px 150px 200px 16px";
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Test runs</h1><p class="lede">Red-team, evaluation and audit results kept outside the code base, mapped to the controls they test. Failures count against a control even when its code looks right.</p></div>
        <div class="actions"><button class="btn primary" id="tadd">${icon("upload", "sm")}Attach results</button></div></div>
      ${warn.length ? `<div class="callout warn" style="margin-bottom:20px">${icon("triangle-alert")}<div><b>${plural(warn.length, "control")} marked met while a linked test failed.</b> A reviewer should reconcile these.<ul class="checks" style="margin-top:6px">${warn.map((w) => `<li>${icon("circle", "sm n")}<span><a href="${L.ctrl(w.cid)}" class="mono">${esc(w.cid)}</a> · <a href="${href("tests", w.t.id)}">${esc(w.t.id)}</a> failed ${w.c.failed}/${w.c.total} in ${esc(w.c.name)}</span></li>`).join("")}</ul></div></div>` : ""}
      ${runs.length ? `<div class="list"><div class="list-h" style="grid-template-columns:${cols}"><span>ID</span><span>Run</span><span>Kind</span><span>Outcome</span><span>Results</span><span>Controls</span><span></span></div>
        ${runs.map((t, i) => `<a class="row" style="--i:${i};grid-template-columns:${cols}" href="${href("tests", t.id)}"><span class="id">${esc(t.id)}</span>
          <div class="two"><div class="t">${esc(t.name)}</div><div class="s">${esc(t.tool || "")} · ${esc(fmtDate(t.run_date))} · ${esc((t.source || {}).type === "url" ? "linked URL" : (t.source || {}).type === "path" ? "linked file" : "file in the record")}</div></div>
          <span class="small">${esc(t.kind)}</span>${outcome(t.outcome)}<span style="display:flex;gap:8px;align-items:center">${passBar(t.results)}<span class="small muted">${t.results ? `${t.results.failed}/${t.results.total}` : ""}</span></span>
          <span class="chips">${(t.controls || []).map((c) => `<span class="chip ${esc(S.x.ctrlStatus(c))}">${esc(c)}</span>`).join("")}</span>${icon("chevron-right", "go")}</a>`).join("")}</div>`
        : `<div class="card"><div class="empty">${icon("flask-conical")}<div style="font-weight:560;color:var(--text);margin-bottom:6px">No test runs attached</div><div class="small">Attach red-team or eval results (garak, promptfoo, PyRIT/JUnit, CSV or JSON). Categories are mapped to controls automatically.</div></div></div>`}
      <p class="small faint" style="margin-top:20px">Terminal: <span class="mono">./aigov attach ${esc(LIVE.cmdSys())} path/to/results.jsonl --name "garak scan" --kind red-team</span></p></div>`;
    $("#tadd").onclick = attachDialog;
  },
};
function testWarnings() {
  const out = [];
  (S.d.test_runs || []).forEach((t) => ((t.results || {}).categories || []).forEach((c) => c.failed && (c.controls || []).forEach((cid) => { if (S.x.ctrlStatus(cid) === "met") out.push({cid, t, c}); })));
  return out;
}
function testPage(view, id) {
  const t = (S.d.test_runs || []).find((q) => q.id === id);
  if (!t) { view.innerHTML = `<div class="page"><div class="empty">Test run not found.</div></div>`; return; }
  renderTopbar([...baseCrumbs(), ["Test runs", href("tests")], [esc(t.id)]]);
  const r = t.results, x = S.x;
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${icon("flask-conical", "sm")}${esc(t.kind)} run <span class="mono">${esc(t.id)}</span></div><h1>${esc(t.name)}</h1>${t.summary ? `<p class="lede">${esc(t.summary)}</p>` : ""}</div></div>
    <div class="detail"><div>
      ${r ? `<section class="sec"><div class="sec-h"><h2>Results by category</h2><span class="sub">${r.failed} of ${r.total} failed · each category is mapped to the controls it tests</span></div>
        <div class="list"><div class="list-h" style="grid-template-columns:minmax(0,1fr) 180px 90px 220px"><span>Category</span><span>Pass rate</span><span>Failed</span><span>Controls</span></div>
        ${r.categories.map((c, i) => `<div class="row" style="--i:${i};grid-template-columns:minmax(0,1fr) 180px 90px 220px;cursor:default"><span class="mono small">${esc(c.name)}</span>
          <span style="display:flex;gap:8px;align-items:center">${passBar(c)}<span class="small muted">${Math.round(100 * (c.total - c.failed) / Math.max(1, c.total))}%</span></span>
          <span class="small" style="color:${c.failed ? "var(--gap)" : "var(--met)"}">${c.failed} / ${c.total}</span>
          <span class="chips">${(c.controls || []).map((k) => `<a href="${L.ctrl(k)}" class="chip ${esc(x.ctrlStatus(k))}">${esc(k)}</a>`).join("") || `<span class="small faint">not mapped</span>`}</span></div>`).join("")}</div></section>`
        : `<section class="sec"><div class="callout">${icon("info")}<div>The results file was not in a format AI-Gov parses, so it is kept as evidence with the summary above. Map it to controls by hand.</div></div></section>`}
      <section class="sec"><div class="sec-h"><h2>Controls tested</h2></div><div class="links">${(t.controls || []).map((k) => x.ctrl[k]).filter(Boolean).map(ctrlLink).join("") || `<div class="small muted">None mapped.</div>`}</div></section>
    </div>
    <aside class="rail"><div class="block"><dl class="props">
      <dt>Outcome</dt><dd>${outcome(t.outcome)}</dd><dt>Tool</dt><dd>${esc(t.tool || "—")}</dd><dt>Run date</dt><dd>${esc(fmtDate(t.run_date))}</dd>
      <dt>Source</dt><dd style="word-break:break-all">${srcLink(t)}</dd>
      ${(t.source || {}).sha256 ? `<dt>SHA-256</dt><dd class="mono small" style="word-break:break-all" data-tip="Hash of the file when it was attached">${esc(t.source.sha256.slice(0, 16))}…</dd>` : ""}
      ${(t.source || {}).original ? `<dt>Copied from</dt><dd class="mono small" style="word-break:break-all">${esc(t.source.original)}</dd>` : ""}
      <dt>Attached</dt><dd class="small">${esc(actorLabel(t.attached_by || ""))} · ${esc(fmtDate((t.attached || "").slice(0, 10)))}</dd>
    </dl></div>
    ${(t.components || []).length ? `<div class="block"><div class="rail-h">Components tested</div><div class="links">${t.components.map((k) => x.comp[k]).filter(Boolean).map((k) => `<a class="link-row" style="grid-template-columns:auto 1fr" href="${L.comp(k.id)}">${icon(KIND_ICON[k.kind] || "boxes", "sm")}<span class="t">${esc(k.name)}</span></a>`).join("")}</div></div>` : ""}
    </aside></div></div>`;
}
function attachDialog() {
  const live = LIVE.editable();
  const comps = S.d.components || [];
  const body = `<div class="seg" id="amode" style="width:100%;margin-bottom:16px"><button data-k="file" class="on" style="flex:1;justify-content:center">${icon("upload", "sm")}Upload a file</button><button data-k="link" style="flex:1;justify-content:center">${icon("link", "sm")}Link a path or URL</button></div>
    <div id="afile"><label class="drop" id="adrop">${icon("upload")}<span><b>Drop the results file here</b> or choose one<br><span class="small muted">garak .jsonl, promptfoo .json, JUnit .xml, CSV or JSON. Anything else is kept as evidence. Up to 25 MB.</span></span><input type="file" id="ainp" hidden></label></div>
    <div id="alink" style="display:none" class="fld"><label for="aref">Path on this machine, or URL</label><input class="input mono" id="aref" placeholder="/shared/redteam/2026-11/garak.report.jsonl or https://…"><div class="hint">A path is hashed and referenced where it is (it is not copied into the repo). A URL is recorded as given.</div></div>
    <div class="grid-2" style="gap:14px;margin-top:14px"><div class="fld"><label for="aname">Name</label><input class="input" id="aname" placeholder="garak scan, staging"></div>
      <div class="fld"><label for="akind">Kind</label><select class="select" id="akind">${["red-team", "eval", "bias-audit", "pentest", "accessibility", "other"].map((k) => `<option>${k}</option>`).join("")}</select></div>
      <div class="fld"><label for="adate">Run date</label><input class="input" type="date" id="adate" value="${new Date().toISOString().slice(0, 10)}"></div>
      <div class="fld"><label for="actl">Extra controls <span class="faint">(optional)</span></label><input class="input mono" id="actl" placeholder="e.g. AGT-04, SAF-01"></div></div>
    ${comps.length ? `<div class="fld"><label>Components tested</label><div class="tchips">${comps.map((c) => `<button class="tchip" data-c="${esc(c.id)}">${esc(c.name)}</button>`).join("")}</div></div>` : ""}
    <div class="fld"><label for="asum">Summary</label><textarea id="asum" rows="2" placeholder="Scope, environment, who ran it"></textarea></div>
    <div id="acmd"></div>`;
  const foot = live ? `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="ago">${icon("check", "sm")}Attach</button>`
    : `<span class="small muted grow">Opened from a file, so the app cannot write. Run the command instead.</span><button class="btn" data-x2>Close</button>`;
  dialog({title: "Attach test results", sub: "Results that live outside the code base become evidence in this review", body, foot, wide: true, onMount(el, close) {
    let mode = "file", file = null; const sel = new Set();
    const vals = () => ({name: $("#aname", el).value.trim(), kind: $("#akind", el).value, run_date: $("#adate", el).value, summary: $("#asum", el).value.trim(),
      controls: $("#actl", el).value.split(/[\s,]+/).filter(Boolean).map((s) => s.toUpperCase()), components: Array.from(sel)});
    const cmd = () => { const v = vals(), ref = mode === "link" ? ($("#aref", el).value.trim() || "path/or/url") : (file ? file.name : "path/to/results");
      return ["./aigov attach", LIVE.cmdSys(), qarg(ref), "--name", qarg(v.name || "…"), "--kind", v.kind, "--date", v.run_date, ...(v.controls.length ? ["--controls", v.controls.join(",")] : []),
        ...(v.components.length ? ["--components", v.components.join(",")] : []), ...(mode === "link" && !/^https?:/.test(ref) ? ["--link"] : []), ...(v.summary ? ["--summary", qarg(v.summary)] : [])].join(" "); };
    const draw = () => { $("#acmd", el).innerHTML = `<div class="fld"><label>${live ? "Same thing from the terminal" : "Command"}</label>${cmdBlock(cmd())}</div>`; };
    const pick = (f) => { if (!f) return; file = f; $("#adrop", el).classList.add("has"); $("#adrop span", el).innerHTML = `<b>${esc(f.name)}</b><br><span class="small muted">${(f.size / 1024).toFixed(1)} KB</span>`; if (!$("#aname", el).value) $("#aname", el).value = f.name.replace(/\.[^.]+$/, ""); draw(); };
    $("#ainp", el).onchange = (e) => pick(e.target.files[0]);
    const dz = $("#adrop", el);
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("over"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("over"));
    dz.addEventListener("drop", (e) => { e.preventDefault(); dz.classList.remove("over"); pick(e.dataTransfer.files[0]); });
    $("#amode", el).onclick = (e) => { const b = e.target.closest("button"); if (!b) return; mode = b.dataset.k; $$("#amode button", el).forEach((x) => x.classList.toggle("on", x === b));
      $("#afile", el).style.display = mode === "file" ? "" : "none"; $("#alink", el).style.display = mode === "link" ? "" : "none"; draw(); };
    el.addEventListener("click", (e) => { const c = e.target.closest("[data-c]"); if (!c) return; c.classList.toggle("on"); sel.has(c.dataset.c) ? sel.delete(c.dataset.c) : sel.add(c.dataset.c); draw(); });
    el.addEventListener("input", draw); draw();
    $("[data-x2]", el).onclick = close;
    if (live) $("#ago", el).onclick = async (ev) => {
      const v = vals(), btn = ev.currentTarget;
      if (mode === "file" && !file) return toast("Choose a results file first");
      if (mode === "link" && !$("#aref", el).value.trim()) return toast("Give a path or URL");
      if (!v.name) return toast("Give the run a name");
      btn.disabled = true;
      try {
        if (mode === "file") {
          if (file.size > 25 * 1024 * 1024) throw new Error("File too large (25 MB max): link it by path instead");
          const buf = new Uint8Array(await file.arrayBuffer()); let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
          Object.assign(v, {filename: file.name, content_b64: btoa(bin)});
        } else { const ref = $("#aref", el).value.trim(); if (/^https?:\/\//.test(ref)) v.url = ref; else Object.assign(v, {path: ref, link: true}); }
        const j = await api(sysApi("/tests"), v);
        close();
        toast(`${j.run.id} attached${j.run.results ? `: ${j.run.results.failed} of ${j.run.results.total} failed` : ""}`);
        await refreshCatalog(j.catalog);
        go(href("tests", j.run.id));
      } catch (e) { btn.disabled = false; toast(e.message); }
    };
  }});
}
