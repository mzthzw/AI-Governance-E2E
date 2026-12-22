/* Traceability map: Laws -> Obligations -> Controls -> Components -> Findings, pannable, with focus mode and inspector. */
PAGES.map = {
  title: "Traceability map",
  render(view, r) {
    const d = S.d, x = S.x, q = r.q;
    const focus = q.focus || "";
    const group = q.group != null ? q.group !== "0" : !focus.startsWith("P:");
    const gapsOnly = x.explorer ? false : q.gaps === "1";
    renderTopbar([...baseCrumbs(), ["Traceability map"]]);
    let g = traceModel({group, gapsOnly, law: q.law || ""});
    let focusNode = null;
    if (focus) {
      focusNode = g.nodes.find((n) => n.id === focus);
      if (focusNode) { const keep = lineage(g.edges, focus); g = {nodes: g.nodes.filter((n) => keep.has(n.id)), edges: g.edges.filter((e) => keep.has(e[0]) && keep.has(e[1])), focus}; }
    }
    view.innerHTML = `<div class="page full">
      <div class="maptools">
        <select class="select" id="mlaw"><option value="">All laws and frameworks</option>${d.regimes.map((g2) => `<option value="${g2.id}" ${q.law === g2.id ? "selected" : ""}>${esc(rShort(g2.id))}</option>`).join("")}</select>
        <label class="toggle"><input type="checkbox" id="mgrp" ${group ? "checked" : ""}>Group obligations</label>
        ${x.explorer ? "" : `<label class="toggle"><input type="checkbox" id="mgap" ${gapsOnly ? "checked" : ""}>Gaps only</label>`}
        ${focusNode ? `<span class="focus-chip">${icon("locate-fixed", "sm")}Lineage of ${esc(focusNode.title.length > 40 ? focusNode.title.slice(0, 40) + "…" : focusNode.title)}<button id="mclear" data-tip="Show everything">${icon("x", "sm")}</button></span>` : ""}
        <span style="flex:1"></span>
        <span class="small muted">${COLS.map((c) => { const n = g.nodes.filter((z) => z.col === c.key).length; return n ? `${n} ${c.label.toLowerCase()}` : ""; }).filter(Boolean).join(" · ")}</span>
      </div>
      <div class="mapshell">
        <div class="gwrap" id="mcanvas">
          <div class="gctl"><button id="zin" data-tip="Zoom in">${icon("zoom-in")}</button><button id="zout" data-tip="Zoom out">${icon("zoom-out")}</button><button id="zfit" data-tip="Fit to screen">${icon("locate-fixed")}</button></div>
          ${LEGEND}</div>
        <aside class="inspector" id="insp"></aside>
      </div></div>`;
    const host = $("#mcanvas");
    const canvas = document.createElement("div"); host.prepend(canvas); canvas.style.cssText = "position:absolute;inset:0";
    const showInspector = (n) => $("#insp").innerHTML = n ? inspectorFor(n, g) : inspectorIntro(g);
    const api = renderGraph(canvas, g, {pan: true, onSelect: showInspector, selected: focus || null});
    showInspector(focusNode);
    $("#zin").onclick = () => api.zoom(1.25); $("#zout").onclick = () => api.zoom(0.8); $("#zfit").onclick = () => api.fit();
    $("#mlaw").onchange = (e) => go(href("map", "", Object.assign({}, q, {law: e.target.value, focus: ""})));
    $("#mgrp").onchange = (e) => go(href("map", "", Object.assign({}, q, {group: e.target.checked ? "1" : "0", focus: ""})));
    const mg = $("#mgap"); if (mg) mg.onchange = (e) => go(href("map", "", Object.assign({}, q, {gaps: e.target.checked ? "1" : ""})));
    const mc = $("#mclear"); if (mc) mc.onclick = () => go(href("map", "", Object.assign({}, q, {focus: ""})));
    $("#insp").addEventListener("click", (e) => {
      const b = e.target.closest("[data-focus]"); if (b) go(href("map", "", Object.assign({}, q, {focus: b.dataset.focus, group: b.dataset.focus.startsWith("P:") ? "0" : q.group})));
    });
  },
};

function inspectorIntro(g) {
  return `<div class="rail-h">Traceability map</div>
    <p class="small" style="color:var(--text-2);margin-top:0">Every line is a dependency. Laws impose obligations, controls implement them, controls live in components, and gaps in controls become findings.</p>
    <ul class="checks small" style="margin:14px 0 20px"><li>${icon("arrow-right", "sm n")}Hover a node to trace its lineage</li><li>${icon("arrow-right", "sm n")}Click to inspect, double-click to open its record</li>
    <li>${icon("arrow-right", "sm n")}Scroll to zoom, drag to pan</li></ul>
    <div class="rail-h">In view</div><dl class="props">${COLS.map((c) => { const ns = g.nodes.filter((n) => n.col === c.key); if (!ns.length) return "";
      const gaps = ns.filter((n) => ["gap", "blocker", "high"].includes(n.st)).length;
      return `<dt>${c.label}</dt><dd>${ns.length}${gaps ? ` <span class="small" style="color:var(--gap)">· ${gaps} ${c.key === "fnd" ? "high or blocker" : "with gaps"}</span>` : ""}</dd>`; }).join("")}</dl>`;
}

function inspectorFor(n, g) {
  const x = S.x, inn = g.edges.filter((e) => e[1] === n.id).length, out = g.edges.filter((e) => e[0] === n.id).length;
  const kindLabel = {law: "Law", obl: "Obligation", group: "Obligation group", ctl: "Control", cmp: "Component", fnd: "Finding"}[n.kind];
  let body = "";
  if (n.kind === "obl") { const p = n.ref; body = `<div class="quote small" style="margin:12px 0">${esc(p.obligation)}</div><dl class="props"><dt>Status</dt><dd>${st(p.status)}</dd><dt>Applies</dt><dd>${esc(APPL[p.applicability])}${p.applies_from ? ` · ${fmtDate(p.applies_from)}` : ""}</dd><dt>Type</dt><dd>${p.mandatory ? "Mandatory" : "Good practice"}</dd></dl>`; }
  if (n.kind === "group") { body = `<div class="links" style="margin:12px -12px">${n.ref.items.slice(0, 12).map((p) => `<a class="link-row" href="${L.prov(p.id)}"><span class="mono small muted">${esc(p.ref)}</span><span class="t small">${esc(p.title)}</span>${st(p.status)}</a>`).join("")}</div>`; }
  if (n.kind === "ctl") { const c = n.ref; body = `<p class="small" style="color:var(--text-2)">${esc(c.title)}</p>${c.summary ? `<div class="callout small" style="margin:10px 0">${esc(c.summary)}</div>` : ""}<dl class="props"><dt>Status</dt><dd>${st(c.status)}</dd><dt>Severity</dt><dd>${sev(c.severity)}</dd><dt>Obligations</dt><dd>${(c.provisions || []).length}</dd></dl>`; }
  if (n.kind === "cmp") { const c = n.ref; body = `<p class="small mono muted">${esc(c.location || "")}</p>${c.description ? `<p class="small" style="color:var(--text-2)">${esc(c.description)}</p>` : ""}<dl class="props"><dt>Status</dt><dd>${st(x.compStatus(c))}</dd><dt>Controls</dt><dd>${(c.controls || []).length}</dd><dt>Findings</dt><dd>${(c.findings || []).length}</dd></dl>`; }
  if (n.kind === "fnd") { const f = n.ref; body = `<p class="small" style="color:var(--text-2);font-weight:520">${esc(f.title)}</p><dl class="props"><dt>Severity</dt><dd>${sev(f.severity)}</dd><dt>Status</dt><dd>${FSTATUS[fStatus(f)]}</dd><dt>Owner</dt><dd>${esc(f.owner || "—")}</dd></dl>${f.recommendation ? `<div class="callout small" style="margin-top:12px">${icon("wrench", "sm")}<div>${esc(f.recommendation)}</div></div>` : ""}`; }
  if (n.kind === "law") { const r = n.ref; body = `<p class="small muted">${esc(r.name || "")}</p><dl class="props"><dt>Applies now</dt><dd>${r.applicable ?? "—"}</dd><dt>Upcoming</dt><dd>${r.upcoming ?? "—"}</dd><dt>Status mix</dt><dd>${statusBar(r.status_counts || {})}</dd></dl>`; }
  return `<div class="kicker small muted" style="display:flex;gap:8px;align-items:center">${n.lead || ""}${kindLabel}</div>
    <h3 class="${n.mono ? "mono" : ""}">${esc(n.title)}</h3>${n.sub && n.kind !== "ctl" && n.kind !== "fnd" ? `<div class="small muted">${esc(n.sub)}</div>` : ""}
    ${body}
    <div class="small muted" style="margin:16px 0 12px">${inn} incoming · ${out} outgoing connections in view</div>
    <div style="display:flex;gap:8px">${n.href ? `<a class="btn sm primary" href="${n.href}">Open record ${icon("arrow-right", "sm")}</a>` : ""}<button class="btn sm" data-focus="${esc(n.id)}">${icon("locate-fixed", "sm")}Show lineage only</button></div>`;
}
