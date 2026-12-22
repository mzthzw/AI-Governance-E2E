/* Findings: work queue + record page with local reviewer decisions. */
function evBlock(e) {
  const kindIcon = {code: "file-code", config: "settings", doc: "file-text", absence: "search", interview: "users", test: "list-checks", url: "link"}[e.kind] || "file-text";
  const kindLabel = e.kind === "absence" ? "Searched, not found" : e.kind;
  return `<div class="ev ${esc(e.kind)}"><div class="ev-h">${icon(kindIcon, "sm")}<span class="kind">${esc(kindLabel)}</span><span class="ref">${esc(e.ref)}</span></div>
    ${e.quote || e.note ? `<div class="ev-b">${e.quote ? `<pre>${esc(e.quote)}</pre>` : ""}${e.note ? `<div style="${e.quote ? "margin-top:6px" : ""}">${esc(e.note)}</div>` : ""}</div>` : ""}</div>`;
}
const provLink = (p) => `<a class="link-row" href="${L.prov(p.id)}">${flag(p.regime)}<span style="min-width:0"><div class="t">${esc(p.ref)} · ${esc(p.title)}</div>
  <div class="s">${esc(rShort(p.regime))}${p.mandatory ? "" : " · good practice"}${p.applicability === "upcoming" ? ` · from ${fmtDate(p.applies_from)}` : ""}</div></span>${st(p.status)}</a>`;
const ctrlLink = (c) => `<a class="link-row" href="${L.ctrl(c.id)}"><span class="mono muted" style="width:56px">${esc(c.id)}</span><span style="min-width:0"><div class="t">${esc(c.title)}</div>${c.summary ? `<div class="s">${esc(c.summary)}</div>` : ""}</span>${st(c.status)}</a>`;
const compLink = (c) => `<a class="link-row" href="${L.comp(c.id)}">${icon(KIND_ICON[c.kind] || "boxes")}<span style="min-width:0"><div class="t">${esc(c.name)}</div><div class="s">${esc(c.kind)}${c.location ? " · " + esc(c.location) : ""}</div></span>${st(S.x.compStatus(c))}</a>`;
const findLink = (f) => `<a class="link-row" href="${L.find(f.id)}">${sev(f.severity)}<span style="min-width:0"><div class="t">${esc(f.title)}</div><div class="s mono">${esc(f.id)}</div></span><span class="small muted">${FSTATUS[fStatus(f)]}</span></a>`;
function groupByRegime(provs) {
  const g = {}; provs.forEach((p) => (g[p.regime] = g[p.regime] || []).push(p));
  return Object.entries(g).map(([rid, ps]) => `<div style="margin-bottom:10px"><div class="small muted" style="display:flex;gap:8px;align-items:center;padding:4px 12px">${flag(rid)}<b style="color:var(--text-2)">${esc(rShort(rid))}</b>${plural(ps.length, "provision")}</div>${ps.map(provLink).join("")}</div>`).join("");
}

PAGES.findings = {
  title: "Findings",
  csv() { return [["ID", "Severity", "Status", "Title", "Owner", "Effort", "Due", "Controls", "Laws"], ...this.rows.map((f) => [f.id, f.severity, fStatus(f), f.title, f.owner, f.effort, f.due, (f.controls || []).join(" "), (f.regimes || []).map(rShort).join("; ")])]; },
  render(view, r) {
    if (r.id) return findingPage(view, r.id);
    const d = S.d, q = r.q, tab = q.tab || "open";
    renderTopbar([...baseCrumbs(), ["Findings"]]);
    const all = d.findings.slice().sort((a, b) => SEVS.indexOf(a.severity) - SEVS.indexOf(b.severity) || a.id.localeCompare(b.id));
    const n = (t) => all.filter((f) => t === "all" || fStatus(f) === t).length;
    const laws = uniq(all.flatMap((f) => f.regimes || []));
    const draw = () => {
      const qq = (q.q || "").toLowerCase();
      const rows = all.filter((f) => (tab === "all" || fStatus(f) === tab) && (!q.law || (f.regimes || []).includes(q.law)) &&
        (!qq || `${f.id} ${f.title} ${f.owner} ${(f.controls || []).join(" ")}`.toLowerCase().includes(qq)));
      this.rows = rows;
      const cols = "112px minmax(0,1fr) 120px 140px 120px 110px 16px";
      let i = 0;
      $("#flist").innerHTML = rows.length ? `<div class="list"><div class="list-h" style="grid-template-columns:${cols}"><span>Severity</span><span>Finding</span><span>Laws</span><span>Owner</span><span>Due</span><span>Status</span><span></span></div>
        ${SEVS.map((s) => { const g = rows.filter((f) => f.severity === s); if (!g.length) return "";
          return `<div class="group-h">${sev(s)}<span class="n">${g.length}</span></div>` + g.map((f) => { const loc = LS.finding(f.id);
            return `<a class="row" style="--i:${i++};grid-template-columns:${cols}" href="${L.find(f.id)}">${sev(f.severity)}
            <div class="two"><div class="t">${esc(f.title)}</div><div class="s"><span class="mono">${f.id}</span> · ${(f.controls || []).join(", ")}</div></div>
            <span class="flags">${(f.regimes || []).slice(0, 5).map((x) => flag(x)).join("")}</span>
            <span style="display:flex;gap:8px;align-items:center" class="small">${avatar(f.owner)}${esc(f.owner || "—")}</span>
            <span class="small muted">${esc(f.due || "—")}</span>
            <span class="small">${FSTATUS[fStatus(f)]}${loc ? ` <span class="tag local" data-tip="Changed in this browser">edited</span>` : ""}</span>${icon("chevron-right", "go")}</a>`; }).join(""); }).join("")}</div>`
        : `<div class="list"><div class="empty">${icon("circle-check")}<div>No findings match.</div></div></div>`;
    };
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Findings</h1><p class="lede">Each finding is a gap in a control, with the evidence for it, the legal provisions it puts at risk and what to do about it.</p></div></div>
      <div class="toolbar"><div class="seg" id="ftabs">${[["open", "Open"], ["accepted-risk", "Accepted risk"], ["fixed", "Fixed"], ["all", "All"]].map(([k, l]) => `<button data-k="${k}" class="${tab === k ? "on" : ""}">${l}<span class="n">${n(k)}</span></button>`).join("")}</div>
        <select class="select" id="flaw"><option value="">All laws</option>${laws.map((l) => `<option value="${l}" ${q.law === l ? "selected" : ""}>${esc(rShort(l))}</option>`).join("")}</select>
        <span class="grow"></span><span class="input-wrap">${icon("search", "sm")}<input class="input" id="fq" placeholder="Filter findings" value="${esc(q.q || "")}"></span></div>
      <div id="flist"></div></div>`;
    draw();
    $("#ftabs").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; setQuery({tab: b.dataset.k}); PAGES.findings.render(view, S.route); };
    $("#flaw").onchange = (e) => { setQuery({law: e.target.value}); q.law = e.target.value; draw(); };
    $("#fq").oninput = (e) => { setQuery({q: e.target.value}); q.q = e.target.value; draw(); };
  },
};

function findingPage(view, id) {
  const d = S.d, x = S.x, f = x.find[id];
  if (!f) { view.innerHTML = `<div class="page"><div class="empty">Finding ${esc(id)} not found.</div></div>`; return; }
  const order = d.findings.slice().sort((a, b) => SEVS.indexOf(a.severity) - SEVS.indexOf(b.severity) || a.id.localeCompare(b.id)).map((q) => q.id);
  const i = order.indexOf(id), prev = order[i - 1], next = order[i + 1];
  renderTopbar([...baseCrumbs(), ["Findings", href("findings")], [esc(f.id)]],
    `<div class="pn"><a class="btn icon sm" ${prev ? `href="${L.find(prev)}"` : "disabled"} data-tip="Previous finding">${icon("chevron-left", "sm")}</a><a class="btn icon sm" ${next ? `href="${L.find(next)}"` : "disabled"} data-tip="Next finding">${icon("chevron-right", "sm")}</a></div>`);
  const loc = LS.finding(id) || {};
  const status = fStatus(f);
  const provs = (f.provisions || []).map((p) => x.prov[p]).filter(Boolean);
  const nb = neighbourhood("fnd", id);
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${icon("flag", "sm")}Finding <span class="mono">${esc(f.id)}</span></div><h1>${esc(f.title)}</h1></div>
      ${status === "open" ? `<div class="actions"><button class="btn primary" id="fask">${icon("refresh-cw", "sm")}Re-check with agent</button></div>` : ""}</div>
    <div class="detail">
      <div>
        ${f.impact ? `<section class="sec"><div class="sec-h"><h2>Impact</h2></div><div class="prose"><p>${esc(f.impact)}</p></div></section>` : ""}
        ${f.recommendation ? `<section class="sec"><div class="sec-h"><h2>Recommendation</h2></div><div class="callout">${icon("wrench")}<div>${esc(f.recommendation)}</div></div></section>` : ""}
        <section class="sec"><div class="sec-h"><h2>Evidence</h2><span class="sub">${plural((f.evidence || []).length, "item")}</span></div>${(f.evidence || []).map(evBlock).join("") || `<div class="muted">No evidence recorded.</div>`}</section>
        <section class="sec"><div class="sec-h"><h2>Relationship map</h2><span class="sub">Laws and controls behind this finding, and the components it touches</span><a class="more" href="${href("map", "", {focus: "F:" + f.id})}">Open in traceability map ${icon("arrow-up-right", "sm")}</a></div>${miniMap(nb)}</section>
        <section class="sec"><div class="sec-h"><h2>Legal basis</h2><span class="sub">${plural(provs.length, "provision")} in ${plural(uniq(provs.map((p) => p.regime)).length, "law")}</span></div><div class="links">${groupByRegime(provs)}</div></section>
        <section class="sec"><div class="sec-h"><h2>Controls</h2></div><div class="links">${(f.controls || []).map((c) => x.ctrl[c]).filter(Boolean).map(ctrlLink).join("")}</div></section>
      </div>
      <aside class="rail">
        <div class="block"><div class="rail-h">Decision</div>
          <div class="seg" id="fst" style="width:100%">${Object.entries({open: "Open", "accepted-risk": "Accepted", fixed: "Fixed"}).map(([k, l]) => `<button style="flex:1;justify-content:center" data-k="${k}" class="${status === k ? "on" : ""}">${l}</button>`).join("")}</div>
          ${LIVE.editable() ? `<div class="small muted" style="margin-top:8px">Saved to the review in the repository.</div>` : loc.status && loc.status !== (f.status || "open") ? `<div class="small muted" style="margin-top:8px">${icon("info", "sm")} Changed in this browser ${fmtDate(loc.at.slice(0, 10))}. Export decisions from the Export menu.</div>` : ""}
          ${(f.resolution || []).length ? `<div class="hist" style="margin-top:14px">${f.resolution.slice().reverse().map((r) => `<div class="h-it"><span class="h-dot">${icon(r.status === "fixed" ? "circle-check" : r.status === "accepted-risk" ? "shield-alert" : "circle-dot", "sm")}</span><div><div class="small"><b>${esc(FSTATUS[r.status] || r.status)}</b> · ${esc(r.note || "")}</div><div class="small muted">${esc(actorLabel(r.by || ""))} · ${esc(fmtDate((r.at || "").slice(0, 10)))}</div></div></div>`).join("")}</div>` : ""}
        </div>
        <div class="block"><dl class="props">
          <dt>Severity</dt><dd>${sev(f.severity)}</dd>
          <dt>Owner</dt><dd style="display:flex;gap:8px;align-items:center">${avatar(f.owner)}${esc(f.owner || "—")}</dd>
          <dt>Effort</dt><dd>${esc({S: "Small", M: "Medium", L: "Large"}[f.effort] || f.effort || "—")}</dd>
          <dt>Due</dt><dd>${esc(f.due || "—")}</dd>
          <dt>Laws</dt><dd class="flags" style="flex-wrap:wrap">${(f.regimes || []).map((r) => `<a href="${L.reg(r)}" data-tip="${esc(rShort(r))}">${flag(r)}</a>`).join("")}</dd>
        </dl></div>
        ${(f.components || []).length ? `<div class="block"><div class="rail-h">Components</div><div class="links">${f.components.map((c) => x.comp[c]).filter(Boolean).map((c) => `<a class="link-row" style="grid-template-columns:auto 1fr" href="${L.comp(c.id)}">${icon(KIND_ICON[c.kind] || "boxes", "sm")}<span class="t">${esc(c.name)}</span></a>`).join("")}</div></div>` : ""}
        ${LIVE.editable() ? "" : `<div class="block"><div class="rail-h">Reviewer note</div><textarea id="fnote" placeholder="Rationale, ticket link, accepted-risk sign-off…">${esc(loc.note || "")}</textarea>
          <div style="display:flex;justify-content:flex-end;margin-top:8px"><button class="btn sm" id="fsave">Save note</button></div></div>`}
      </aside>
    </div></div>`;
  $("#fst").onclick = (e) => { const b = e.target.closest("button"); if (!b || b.dataset.k === status) return;
    if (LIVE.editable()) return decisionDialog(f, b.dataset.k);
    LS.setFinding(id, {status: b.dataset.k}); toast(`Marked ${FSTATUS[b.dataset.k].toLowerCase()}`); render(); };
  const fs = $("#fsave"); if (fs) fs.onclick = () => { LS.setFinding(id, {note: $("#fnote").value}); toast("Note saved in this browser"); };
  const fa = $("#fask"); if (fa) fa.onclick = () => requestDialog({title: `Re-check ${esc(f.id)}: ${esc(f.title)}`, targets: {findings: [f.id]}, paths: pathsFor(f.controls || []),
    context: f.recommendation ? `<div class="callout" style="margin-bottom:16px">${icon("wrench")}<div>${esc(f.recommendation)}</div></div>` : ""});
}

function decisionDialog(f, status) {
  const verify = status === "fixed";
  dialog({title: `Mark ${esc(f.id)} ${esc(FSTATUS[status].toLowerCase())}`, sub: esc(f.title),
    body: `<div class="fld"><label for="dn">${status === "accepted-risk" ? "Who accepted the risk, and why" : "Note"}</label><textarea id="dn" rows="3" placeholder="${status === "accepted-risk" ? "e.g. Accepted by the CRO until 2027-03-31, compensating control: manual review of all declines" : "e.g. Fixed in PR #412"}"></textarea></div>
      ${verify ? `<label class="small" style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="dv" checked> Ask the coding agent to verify it in the code and update the controls (${esc((f.controls || []).join(", "))})</label>` : ""}`,
    foot: `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="dgo">${icon("check", "sm")}Save decision</button>`,
    onMount(el, close) {
      $("[data-x2]", el).onclick = close;
      $("#dgo", el).onclick = async (ev) => {
        const note = $("#dn", el).value.trim();
        if (status === "accepted-risk" && !note) return toast("Say who accepted the risk and why");
        ev.currentTarget.disabled = true;
        try {
          const cur = await api(sysApi());
          const j = await api(sysApi(`/findings/${enc(f.id)}`), {status, note, etag: cur.etag, verify: verify && $("#dv", el).checked, paths: pathsFor(f.controls || [])});
          close(); toast(j.request ? `Saved. ${j.request.id} asks the agent to verify` : "Decision saved to the repository");
          if (j.request) LIVE.watch(true);
          await refreshCatalog(j.catalog);
        } catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
      };
    }});
}
