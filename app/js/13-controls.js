/* Controls: technical register grouped by category; control record page. */
PAGES.controls = {
  title: "Controls",
  csv() { return [["ID", "Category", "Title", "Status", "Severity", "Summary", "Obligations", "Laws"], ...this.rows.map((c) => [c.id, c.category, c.title, c.status, c.severity, c.summary, (c.provisions || []).length, (c.regimes || []).map(rShort).join("; ")])]; },
  render(view, r) {
    if (r.id) return controlPage(view, r.id);
    const d = S.d, x = S.x, q = r.q, tab = q.st || "all";
    renderTopbar([...baseCrumbs(), ["Controls"]]);
    const n = (k) => d.controls.filter((c) => k === "all" || c.status === k).length;
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Controls</h1><p class="lede">${x.explorer ? "The technical and organisational controls that implement the obligations. Each one is testable from code, configuration or documents."
        : "The technical and organisational measures assessed in this system. One control can satisfy obligations in many laws at once."}</p></div></div>
      <div class="toolbar">${x.explorer ? "" : `<div class="seg" id="ctabs">${[["all", "All"], ["gap", "Gap"], ["partial", "Partial"], ["unverified", "Unverified"], ["met", "Met"]].map(([k, l]) => `<button data-k="${k}" class="${tab === k ? "on" : ""}">${l}<span class="n">${n(k)}</span></button>`).join("")}</div>`}
        <span class="grow"></span><span class="input-wrap">${icon("search", "sm")}<input class="input" id="cq" placeholder="Filter controls" value="${esc(q.q || "")}"></span></div>
      <div id="clist"></div></div>`;
    const draw = () => {
      const qq = (q.q || "").toLowerCase();
      const rows = d.controls.filter((c) => (tab === "all" || c.status === tab) && (!qq || `${c.id} ${c.title} ${c.summary || ""}`.toLowerCase().includes(qq)));
      this.rows = rows;
      const cols = x.explorer ? "72px minmax(0,1fr) 150px 120px 16px" : "72px minmax(0,1fr) 150px 120px 104px 112px 16px";
      let i = 0;
      const cats = uniq(rows.map((c) => c.category));
      $("#clist").innerHTML = rows.length ? `<div class="list"><div class="list-h" style="grid-template-columns:${cols}"><span>ID</span><span>Control</span><span>Laws</span><span>Obligations</span>${x.explorer ? "" : "<span>Severity</span><span>Status</span>"}<span></span></div>
        ${cats.map((cat) => { const g = rows.filter((c) => c.category === cat);
          return `<div class="group-h">${esc(catLabel(cat))}<span class="n">${g.length}</span></div>` + g.map((c) => `<a class="row" style="--i:${i++};grid-template-columns:${cols}" href="${L.ctrl(c.id)}">
            <span class="id">${esc(c.id)}</span><div class="two"><div class="t">${esc(c.title)}</div><div class="s">${esc(c.summary || c.requirement || "")}</div></div>
            <span class="flags">${uniq((c.regimes || []).map((q) => (REGIME[q] || [])[1] || q)).length > 6 ? (c.regimes || []).slice(0, 6).map((q) => flag(q)).join("") + `<span class="small muted">+${c.regimes.length - 6}</span>` : (c.regimes || []).map((q) => flag(q)).join("")}</span>
            <span class="small muted">${(c.provisions_mandatory || []).length} mandatory · ${(c.provisions || []).length} total</span>
            ${x.explorer ? "" : `${sev(["gap", "partial"].includes(c.status) ? c.severity : null)}${st(c.status)}`}${icon("chevron-right", "go")}</a>`).join(""); }).join("")}</div>`
        : `<div class="list"><div class="empty">${icon("shield-check")}<div>No controls match.</div></div></div>`;
    };
    draw();
    const ct = $("#ctabs"); if (ct) ct.onclick = (e) => { const b = e.target.closest("button"); if (!b) return; setQuery({st: b.dataset.k}); PAGES.controls.render(view, S.route); };
    $("#cq").oninput = (e) => { setQuery({q: e.target.value}); q.q = e.target.value; draw(); };
  },
};

function controlPage(view, id) {
  const d = S.d, x = S.x, c = x.ctrl[id];
  if (!c) { view.innerHTML = `<div class="page"><div class="empty">Control not found.</div></div>`; return; }
  const ids = d.controls.map((q) => q.id), i = ids.indexOf(id), prev = ids[i - 1], next = ids[i + 1];
  renderTopbar([...baseCrumbs(), ["Controls", href("controls")], [esc(c.id)]],
    `<div class="pn"><a class="btn icon sm" ${prev ? `href="${L.ctrl(prev)}"` : "disabled"} data-tip="Previous control">${icon("chevron-left", "sm")}</a><a class="btn icon sm" ${next ? `href="${L.ctrl(next)}"` : "disabled"} data-tip="Next control">${icon("chevron-right", "sm")}</a></div>`);
  const provs = (c.provisions || []).map((p) => x.prov[p]).filter((p) => p && (x.explorer || x.live(p)));
  const na = (c.provisions || []).length - provs.length;
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${icon("shield-check", "sm")}${esc(catLabel(c.category))} control <span class="mono">${esc(c.id)}</span></div><h1>${esc(c.title)}</h1></div>
      ${x.explorer ? "" : `<div class="actions"><button class="btn primary" id="cask">${icon("refresh-cw", "sm")}Re-check with agent</button></div>`}</div>
    <div class="detail"><div>
      <section class="sec"><div class="sec-h"><h2>Requirement</h2></div><div class="quote">${esc(c.requirement || "")}</div></section>
      ${x.explorer ? "" : `<section class="sec"><div class="sec-h"><h2>Assessment</h2></div>
        <div class="callout ${c.status === "met" ? "ok" : c.status === "gap" ? "bad" : c.status === "partial" ? "warn" : ""}">${icon(c.status === "met" ? "circle-check" : c.status === "gap" ? "circle-alert" : "circle-dashed")}<div><b>${esc(STATUS[c.status] || c.status)}</b><div style="margin-top:4px">${esc(c.summary || "No summary recorded.")}</div></div></div>
        <div class="grid-2" style="margin-top:16px;gap:20px"><div><div class="rail-h">In place</div>${(c.measures || []).length ? `<ul class="checks">${c.measures.map((m) => `<li>${icon("check", "sm y")}${esc(m)}</li>`).join("")}</ul>` : `<div class="small muted">Nothing recorded as implemented.</div>`}</div>
        <div><div class="rail-h">What proves it</div><ul class="checks">${(c.expected_evidence || []).map((m) => `<li>${icon("circle", "sm n")}${esc(m)}</li>`).join("")}</ul></div></div></section>
      <section class="sec"><div class="sec-h"><h2>Evidence</h2><span class="sub">${plural((c.evidence || []).length, "item")}</span></div>${(c.evidence || []).map(evBlock).join("") || `<div class="muted small">No evidence recorded.</div>`}</section>
      ${(c.tests || []).length ? `<section class="sec"><div class="sec-h"><h2>Test runs</h2><span class="sub">External results mapped to this control</span><a class="more" href="${href("tests")}">All test runs ${icon("arrow-up-right", "sm")}</a></div>
        <div class="links">${c.tests.map((tid) => (d.test_runs || []).find((t) => t.id === tid)).filter(Boolean).map((t) => { const cats = ((t.results || {}).categories || []).filter((k) => (k.controls || []).includes(c.id));
          const f = cats.reduce((a, k) => a + k.failed, 0), n = cats.reduce((a, k) => a + k.total, 0);
          return `<a class="link-row" href="${href("tests", t.id)}">${icon("flask-conical")}<span style="min-width:0"><div class="t">${esc(t.name)}</div><div class="s">${esc(t.id)} · ${esc(fmtDate(t.run_date))}${cats.length ? " · " + cats.map((k) => `${esc(k.name)} ${k.failed}/${k.total}`).join(", ") : ""}</div></span>
            ${n ? `<span class="st ${f ? "gap" : "met"}">${f ? `${f} of ${n} failed` : "All passed"}</span>` : outcome(t.outcome)}</a>`; }).join("")}</div>
        ${c.status === "met" && testWarnings().some((w) => w.cid === c.id) ? `<div class="callout warn" style="margin-top:10px">${icon("triangle-alert")}<div>Marked met, but a linked test run has failures in a category mapped to this control. Reconcile before sign-off.</div></div>` : ""}</section>` : ""}
      <section class="sec"><div class="sec-h"><h2>Relationship map</h2><span class="sub">The obligations this control satisfies and where it lives in the system</span><a class="more" href="${href("map", "", {focus: "C:" + c.id, group: "0"})}">Open in traceability map ${icon("arrow-up-right", "sm")}</a></div>${miniMap(neighbourhood("ctl", c.id))}</section>`}
      <section class="sec"><div class="sec-h"><h2>Obligations satisfied</h2><span class="sub">${plural(provs.length, "provision")} across ${plural(uniq(provs.map((p) => p.regime)).length, "law")}${na > 0 ? ` · ${na} not applicable to this system` : ""}</span></div><div class="links">${groupByRegime(provs)}</div></section>
      ${(c.findings || []).length ? `<section class="sec"><div class="sec-h"><h2>Findings</h2></div><div class="links">${c.findings.map((f) => x.find[f]).filter(Boolean).map(findLink).join("")}</div></section>` : ""}
    </div>
    <aside class="rail">
      <div class="block"><dl class="props">
        ${x.explorer ? "" : `<dt>Status</dt><dd>${st(c.status)}</dd><dt>Severity</dt><dd>${sev(c.severity || c.default_severity)}</dd>`}
        <dt>Category</dt><dd>${esc(catLabel(c.category))}</dd>
        <dt>Obligations</dt><dd>${(c.provisions_mandatory || []).length} mandatory · ${(c.provisions || []).length} total</dd>
        <dt>Laws</dt><dd class="flags" style="flex-wrap:wrap">${(c.regimes || []).map((r) => `<a href="${L.reg(r)}" data-tip="${esc(rShort(r))}">${flag(r)}</a>`).join("")}</dd>
      </dl></div>
      ${(c.components || []).length ? `<div class="block"><div class="rail-h">Components</div><div class="links">${c.components.map((k) => x.comp[k]).filter(Boolean).map((k) => `<a class="link-row" style="grid-template-columns:auto 1fr" href="${L.comp(k.id)}">${icon(KIND_ICON[k.kind] || "boxes", "sm")}<span class="t">${esc(k.name)}</span></a>`).join("")}</div></div>` : ""}
    </aside></div></div>`;
  const ask = $("#cask"); if (ask) ask.onclick = () => requestDialog({title: `Re-check ${esc(c.id)}: ${esc(c.title)}`, targets: {controls: [c.id]}, paths: pathsFor([c.id]),
    context: `<div class="callout" style="margin-bottom:16px">${st(c.status)}<div>${esc(c.summary || c.requirement || "")}${(c.provisions_mandatory || []).length ? `<div class="small muted" style="margin-top:4px">Blocks ${plural(c.provisions_mandatory.length, "mandatory provision")}.</div>` : ""}</div></div>`});
}
