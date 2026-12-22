/* System map: architecture diagram of components and their connections; profile; component record page. */
const LANES = [
  {key: "ui", label: "Interfaces", icon: "message-circle", kinds: ["ui", "api"]},
  {key: "orch", label: "Orchestration", icon: "workflow", kinds: ["pipeline", "prompt", "config", "process"]},
  {key: "model", label: "Models", icon: "brain", kinds: ["model", "vendor"]},
  {key: "tool", label: "Tools and actions", icon: "wrench", kinds: ["tool"]},
  {key: "data", label: "Data and memory", icon: "database", kinds: ["datastore", "memory", "document"]},
  {key: "obs", label: "Oversight", icon: "scroll-text", kinds: ["logging"]},
];
const laneOf = (k) => (LANES.find((l) => l.kinds.includes(k)) || LANES[1]).key;

function archGraph() {
  const d = S.d, x = S.x;
  const nodes = d.components.map((c) => ({id: c.id, col: laneOf(c.kind), ref: c, st: x.compStatus(c), href: L.comp(c.id), h: (w) => 66 + Math.ceil(((c.controls || []).length || 1) / Math.max(1, Math.floor((w - 76) / 54))) * 21}));
  let edges = [];
  const explicit = d.components.some((c) => (c.connects_to || []).length);
  if (explicit) d.components.forEach((c) => (c.connects_to || []).forEach((t) => x.comp[t] && edges.push([c.id, t, ""])));
  else {
    const hub = d.components.find((c) => c.kind === "pipeline") || d.components.find((c) => laneOf(c.kind) === "orch");
    d.components.forEach((c) => {
      if (!hub || c.id === hub.id) return;
      const ln = laneOf(c.kind);
      if (ln === "ui") edges.push([c.id, hub.id, ""]);
      else if (ln === "orch") edges.push([c.id, hub.id, ""]);
      else edges.push([hub.id, c.id, ""]);
    });
  }
  return {nodes, edges, inferred: !explicit};
}
const archNode = (n) => {
  const c = n.ref, x = S.x;
  const chips = (c.controls || []).map((cid) => `<span class="chip ${esc(x.ctrlStatus(cid))}">${esc(cid)}</span>`).join("");
  return `<span class="gi">${icon(KIND_ICON[c.kind] || "boxes")}</span><span class="gt"><b>${esc(c.name)}</b><small class="mono">${esc(c.location || c.kind)}</small>
    <div class="chips">${chips}</div></span>${(c.findings || []).length ? `<span class="badge" style="color:var(--gap);background:var(--gap-soft)" data-tip="${plural(c.findings.length, "finding")}">${c.findings.length}</span>` : ""}`;
};

PAGES.system = {
  title: "System map",
  render(view, r) {
    if (r.id) return componentPage(view, r.id);
    const d = S.d, p = d.profile || {};
    renderTopbar([...baseCrumbs(), ["System map"]]);
    const g = archGraph();
    const fact = (label, v) => v && (Array.isArray(v) ? v.length : true) ? `<dt>${label}</dt><dd>${Array.isArray(v) ? v.map((s) => `<span class="tag outline" style="margin:0 4px 4px 0">${esc(typeof s === "string" ? s : s.name || JSON.stringify(s))}</span>`).join("") : esc(v)}</dd>` : "";
    view.innerHTML = `<div class="page wide" style="max-width:1400px">
      <div class="ph"><div><h1>System map</h1><p class="lede">${esc(p.intended_purpose || "Components of the system and how they connect.")}</p></div>
        <div class="actions"><span class="small muted" style="display:flex;gap:14px">${["gap", "partial", "unverified", "met"].map(st).join("")}</span></div></div>
      ${g.nodes.length ? `<div class="gwrap static arch-wrap" id="arch"></div>
      ${g.inferred ? `<div class="small faint" style="margin-top:8px">${icon("info", "sm")} Connections are inferred from component kinds. Add <code>connects_to</code> to components in the assessment to draw them exactly.</div>` : ""}`
      : `<div class="card"><div class="empty">${icon("boxes")}<div>No components recorded in this assessment.</div></div></div>`}
      <div class="grid-2 sec">
        <section><div class="sec-h"><h2>Profile</h2></div><dl class="props" style="grid-template-columns:150px 1fr;row-gap:14px">
          ${fact("Autonomy", (p.autonomy_level || "").replace(/-/g, " "))}${fact("Roles", p.roles)}${fact("Users", p.users)}${fact("Affected people", p.affected_persons)}
          ${fact("Deployed in", p.deployment_locations)}${fact("Personal data", p.data_categories)}${fact("Models", (p.models || []).map((m) => `${m.name} (${m.vendor || "?"})`))}${fact("Risk tags", p.tags)}
        </dl></section>
        <section><div class="sec-h"><h2>Known unknowns</h2></div>${(p.unknowns || []).length ? `<ul class="checks">${p.unknowns.map((u) => `<li>${icon("circle-alert", "sm n")}${esc(u)}</li>`).join("")}</ul>` : `<div class="muted small">None recorded.</div>`}
          ${(p.foreseeable_misuse || []).length ? `<div class="sec-h" style="margin-top:24px"><h2>Foreseeable misuse</h2></div><ul class="checks">${p.foreseeable_misuse.map((u) => `<li>${icon("triangle-alert", "sm n")}${esc(u)}</li>`).join("")}</ul>` : ""}</section>
      </div>
      ${(p.tools || []).length ? `<section class="sec"><div class="sec-h"><h2>Tools and permissions</h2><span class="sub">What the system can do in the world, and who approves it</span></div>
        <div class="list"><div class="list-h" style="grid-template-columns:180px minmax(0,1fr) 140px 150px 150px"><span>Tool</span><span>Capability</span><span>Side effects</span><span>Human approval</span><span>Evidence</span></div>
        ${p.tools.map((t, i) => { const comp = d.components.find((c) => c.kind === "tool" && c.name === t.name);
          return `<a class="row" style="--i:${i};grid-template-columns:180px minmax(0,1fr) 140px 150px 150px" ${comp ? `href="${L.comp(comp.id)}"` : ""}><span class="mono" style="font-weight:560">${esc(t.name)}</span><span class="s" style="color:var(--text-2)">${esc(t.capability || "")}</span>
          <span class="small">${esc(t.side_effects || "—")}</span><span class="small">${t.approval_required ? `<span class="st met">Required</span>` : `<span class="st gap">None</span>`}</span><span class="mono small muted">${esc(t.evidence || "")}</span></a>`; }).join("")}</div></section>` : ""}
    </div>`;
    if (g.nodes.length) renderGraph($("#arch"), g, {cols: LANES, fitWidth: true, minColW: 176, maxColW: 260, gapX: 36, gapY: 14, lanes: true, className: "arch", nodeHtml: archNode});
  },
};

function componentPage(view, id) {
  const d = S.d, x = S.x, c = x.comp[id];
  if (!c) { view.innerHTML = `<div class="page"><div class="empty">Component not found.</div></div>`; return; }
  renderTopbar([...baseCrumbs(), ["System map", href("system")], [esc(c.name)]]);
  const ctrls = (c.controls || []).map((k) => x.ctrl[k]).filter(Boolean);
  const conns = d.components.filter((o) => (c.connects_to || []).includes(o.id) || (o.connects_to || []).includes(c.id));
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${icon(KIND_ICON[c.kind] || "boxes", "sm")}${esc(c.kind)} component</div><h1>${esc(c.name)}</h1>${c.description ? `<p class="lede">${esc(c.description)}</p>` : ""}</div></div>
    <div class="detail"><div>
      <section class="sec"><div class="sec-h"><h2>Relationship map</h2><span class="sub">Controls on this component, the obligations behind them and the findings raised</span></div>${miniMap(neighbourhood("cmp", c.id))}</section>
      <section class="sec"><div class="sec-h"><h2>Controls</h2><span class="sub">${plural(ctrls.length, "control")}</span></div><div class="links">${ctrls.map(ctrlLink).join("") || `<div class="muted small">No controls linked.</div>`}</div></section>
      ${(c.findings || []).length ? `<section class="sec"><div class="sec-h"><h2>Findings</h2></div><div class="links">${c.findings.map((f) => x.find[f]).filter(Boolean).map(findLink).join("")}</div></section>` : ""}
    </div>
    <aside class="rail"><div class="block"><dl class="props">
      <dt>Status</dt><dd>${st(x.compStatus(c))}</dd><dt>Kind</dt><dd>${esc(c.kind)}</dd>
      ${c.location ? `<dt>Location</dt><dd class="mono small" style="word-break:break-all">${esc(c.location)}</dd>` : ""}
      ${c.tier != null ? `<dt>Action tier</dt><dd><span class="tag ${c.tier >= 2 ? "local" : "outline"}" data-tip="0 read-only · 1 reversible · 2 external effect · 3 irreversible or consequential">Tier ${c.tier}</span></dd>` : ""}
      <dt>ID</dt><dd class="mono small">${esc(c.id)}</dd>
    </dl></div>
    ${conns.length ? `<div class="block"><div class="rail-h">Connected to</div><div class="links">${conns.map((k) => `<a class="link-row" style="grid-template-columns:auto 1fr" href="${L.comp(k.id)}">${icon(KIND_ICON[k.kind] || "boxes", "sm")}<span class="t">${esc(k.name)}</span></a>`).join("")}</div></div>` : ""}
    </aside></div></div>`;
}
