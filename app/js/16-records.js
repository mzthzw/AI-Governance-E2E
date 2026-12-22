/* Coverage matrix, evidence register, sources & currency, and the systems registry (portfolio). */
PAGES.coverage = {
  title: "Coverage matrix",
  csv() { const d = S.d; return [["Control", "Title", "Status", ...d.regimes.map((r) => rShort(r.id))], ...d.controls.map((c) => [c.id, c.title, c.status, ...d.regimes.map((r) => this.cell(c, r.id).length || "")])]; },
  cell(c, rid) { return (c.provisions || []).map((p) => S.x.prov[p]).filter((p) => p && p.regime === rid && (S.x.explorer || S.x.live(p))); },
  render(view) {
    const d = S.d, x = S.x;
    renderTopbar([...baseCrumbs(), ["Coverage matrix"]]);
    const regs = d.regimes.filter((r) => d.controls.some((c) => this.cell(c, r.id).length));
    const cats = uniq(d.controls.map((c) => c.category));
    view.innerHTML = `<div class="page wide">
      <div class="ph"><div><h1>Coverage matrix</h1><p class="lede">Which controls carry obligations in which laws. The number is how many in-scope provisions of that law depend on the control; the colour is the control's status.</p></div>
        <div class="actions"><span class="small muted" style="display:flex;gap:14px">${["gap", "partial", "unverified", "met"].map(st).join("")}</span></div></div>
      <div class="card" style="overflow:auto;max-height:calc(100vh - 210px)"><table class="matrix"><thead><tr><th class="rh" style="z-index:3;vertical-align:bottom;padding:12px 16px;text-align:left"><span class="small muted">${plural(d.controls.length, "control")} × ${plural(regs.length, "law")}</span></th>
        ${regs.map((r) => `<th><a class="vh" href="${L.reg(r.id)}">${flag(r.id)}${esc(rShort(r.id))}</a></th>`).join("")}</tr></thead><tbody>
        ${cats.map((cat) => `<tr class="cat"><td class="rh" style="padding-left:16px">${esc(catLabel(cat))}</td>${regs.map(() => "<td></td>").join("")}</tr>` + d.controls.filter((c) => c.category === cat).map((c) => `<tr>
          <td class="rh"><a href="${L.ctrl(c.id)}" style="padding-left:16px"><span class="mono small muted" style="width:56px">${esc(c.id)}</span><span style="min-width:0;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.title)}</span>${x.explorer ? "" : st(c.status)}</a></td>
          ${regs.map((r) => { const ps = this.cell(c, r.id); return `<td class="cell">${ps.length ? `<a href="${L.ctrl(c.id)}" data-tip="${esc(rShort(r.id))}: ${esc(ps.map((p) => p.ref).join(", "))}"><span class="pip ${esc(x.explorer ? "not-assessed" : c.status)}">${ps.length}</span></a>` : ""}</td>`; }).join("")}</tr>`).join("")).join("")}
      </tbody></table></div></div>`;
  },
};

PAGES.evidence = {
  title: "Evidence",
  csv() { return [["Kind", "Reference", "Quote", "Note", "Used by"], ...this.rows.map((e) => [e.kind, e.ref, e.quote, e.note, e.by.join(" ")])]; },
  render(view, r) {
    const d = S.d, q = r.q;
    renderTopbar([...baseCrumbs(), ["Evidence"]]);
    const items = [];
    const add = (e, by) => { const k = e.kind + "|" + e.ref + "|" + (e.quote || ""); const ex = items.find((i) => i.k === k); if (ex) ex.by.push(by); else items.push(Object.assign({k, by: [by]}, e)); };
    d.controls.forEach((c) => (c.evidence || []).forEach((e) => add(e, c.id)));
    d.findings.forEach((f) => (f.evidence || []).forEach((e) => add(e, f.id)));
    this.rows = items;
    const file = (e) => e.kind === "absence" ? "Searched and not found" : ["code", "config"].includes(e.kind) ? e.ref.split(/[:#]/)[0] : {doc: "Documents", url: "Web sources", interview: "Interviews", test: "Tests"}[e.kind] || e.kind;
    const groups = {}; items.forEach((e) => (groups[file(e)] = groups[file(e)] || []).push(e));
    const order = Object.keys(groups).sort((a, b) => (a === "Searched and not found") - (b === "Searched and not found") || a.localeCompare(b));
    const tab = q.g || order[0];
    const link = (id) => `<a class="tag outline mono" href="${id.startsWith("F-") ? L.find(id) : L.ctrl(id)}">${esc(id)}</a>`;
    view.innerHTML = `<div class="page full"><div class="split">
      <div class="pane-l tree"><div class="tree-h" style="padding-top:4px">Sources</div>${order.map((g) => `<a href="${href("evidence", "", {g})}" class="${tab === g ? "on" : ""}">${icon(g === "Searched and not found" ? "search" : g.includes(".") ? "file-code" : "file-text", "sm")}<span class="lbl ${g.includes(".") ? "mono small" : ""}">${esc(g)}</span><span class="n">${groups[g].length}</span></a>`).join("")}</div>
      <div class="pane-r"><div class="page" style="padding-top:24px">
        <div class="ph"><div><h1 class="${tab.includes(".") ? "mono" : ""}" style="${tab.includes(".") ? "font-size:19px" : ""}">${esc(tab)}</h1><p class="lede">${tab === "Searched and not found"
          ? "Absence is evidence too. Each entry records what was searched for and where, so a reviewer can repeat the search."
          : `${plural((groups[tab] || []).length, "evidence item")} supporting ${plural(uniq((groups[tab] || []).flatMap((e) => e.by)).length, "control or finding", "controls and findings")}.`}</p></div></div>
        ${(groups[tab] || []).map((e) => `<div style="margin-bottom:16px">${evBlock(e)}<div class="small muted" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:-2px">Supports ${e.by.map(link).join("")}</div></div>`).join("")}
      </div></div></div></div>`;
  },
};

PAGES.sources = {
  title: "Sources and currency",
  render(view) {
    const d = S.d, m = d.meta;
    renderTopbar([...baseCrumbs(), ["Sources and currency"]]);
    const cur = d.currency || [];
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Sources and currency</h1><p class="lede">How current the legal knowledge behind this review is, and what a human reviewer still needs to confirm before sign-off.</p></div></div>
      <div class="callout warn" style="margin-bottom:28px">${icon("gavel")}<div><b>Not legal advice.</b> ${esc(m.disclaimer || "")}</div></div>
      <section class="sec"><div class="sec-h"><h2>Knowledge currency</h2><span class="sub">AI law changes monthly; low-confidence entries need checking against primary sources</span></div>
        <div class="list"><div class="list-h" style="grid-template-columns:minmax(0,1fr) 130px 110px 120px minmax(0,1.2fr)"><span>Law</span><span>Last verified</span><span>Confidence</span><span>Live check</span><span>Notes</span></div>
        ${cur.map((c, i) => `<a class="row" style="--i:${i};grid-template-columns:minmax(0,1fr) 130px 110px 120px minmax(0,1.2fr)" href="${L.reg(c.id)}">
          <span style="display:flex;gap:10px;align-items:center;min-width:0">${flag(c.id)}<span class="t">${esc(rShort(c.id))}</span></span>
          <span class="small">${fmtDate(c.last_verified)}${c.age_days != null ? `<span class="muted"> · ${c.age_days}d</span>` : ""}</span>
          <span><span class="tag ${c.confidence === "low" ? "local" : c.confidence === "high" ? "applicable" : "outline"}">${esc(c.confidence || "—")}</span></span>
          <span class="small">${c.live_check_performed ? `<span class="st met">Done</span>` : `<span class="st unverified">Not done</span>`}</span>
          <span class="s" style="white-space:normal;padding:8px 0">${esc(c.notes || "")}</span></a>`).join("")}</div></section>
      <section class="sec"><div class="sec-h"><h2>About this review</h2></div><dl class="props" style="grid-template-columns:160px 1fr;row-gap:12px">
        <dt>System</dt><dd>${esc(m.system)}</dd><dt>Review date</dt><dd>${fmtDate(m.review_date)}</dd><dt>Type</dt><dd>${esc(m.review_type || "—")}</dd>
        <dt>Target</dt><dd class="mono small">${esc(m.target || "—")}</dd><dt>Commit</dt><dd class="mono small">${esc(m.commit || "—")}</dd><dt>Reviewer</dt><dd>${esc(m.reviewer || "—")}</dd>
        <dt>Jurisdictions requested</dt><dd>${(m.jurisdictions || []).map((j) => `<span class="tag outline">${esc(j)}</span>`).join(" ")}</dd>
        <dt>Resolved scope</dt><dd class="flags" style="flex-wrap:wrap;gap:6px">${(m.jurisdictions_resolved || []).map((j) => `<span class="tag outline">${flag(j)}${esc(rShort(j))}</span>`).join("")}</dd>
        <dt>Generated</dt><dd>${esc((m.generated_at || "").replace("T", " "))}</dd>
      </dl></section>
    </div>`;
  },
};

// ---------- systems registry
function attnTags(r) {
  const a = (r.counts || {}).attention;
  if (!a || r.kind !== "working") return "";
  const t = [];
  if (a.overdue) t.push(`<a class="tag bad" href="#/${enc(r.rid)}/changes">${icon("clock", "sm")}${a.overdue} overdue</a>`);
  if (a.soon) t.push(`<a class="tag local" href="#/${enc(r.rid)}/changes">${a.soon} due</a>`);
  (a.kinds || []).filter((k) => LIFE_KINDS[k]).forEach((k) => t.push(`<a class="tag outline" href="#/${enc(r.rid)}/changes?s=${k}" data-tip="Changed since the last review: aigov update ${esc(r.system || "")}">${icon(LIFE_KINDS[k], "sm")}${k === "code" ? "Code" : "Law"} changed</a>`));
  if ((a.kinds || []).includes("incident")) t.push(`<a class="tag bad" href="#/${enc(r.rid)}/incidents">${icon("shield-alert", "sm")}Incident report</a>`);
  return t.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">${t.join("")}</div>` : "";
}
function renderPortfolio() {
  const cat = S.catalog.filter((r) => r.rid !== "kb");
  const hasKb = S.mode === "server" || S.catalog.some((r) => r.rid === "kb");
  const q = parseHash().q;
  $("#side").innerHTML = `<div class="brand"><span class="brand-mark">${LOGO}</span><span class="brand-name">AI-Gov</span><span class="brand-sub">Governance</span></div>
    <div class="nav-h">Registry</div><nav class="nav"><a class="on" href="#/">${icon("layers")}<span>AI systems</span><span class="count">${uniq(cat.map(sysKey)).length}</span></a>
    ${hasKb ? `<a href="#/kb/obligations">${icon("library")}<span>Knowledge base</span></a>` : ""}</nav>
    <div class="side-foot"><nav class="nav"><a href="javascript:void 0" id="theme">${icon(document.documentElement.dataset.theme === "dark" ? "sun" : "moon")}<span>${document.documentElement.dataset.theme === "dark" ? "Light" : "Dark"} theme</span></a></nav></div>`;
  $("#theme").onclick = () => { toggleTheme(); renderPortfolio(); };
  renderTopbar([["AI systems"]]);
  $("#top-actions").innerHTML = "";
  document.title = "AI systems · AI-Gov";
  // group reviews by system; newest first
  const sys = {};
  cat.forEach((r) => (sys[sysKey(r)] = sys[sysKey(r)] || []).push(r));
  const byDate = (a, b) => (b.meta.review_date || "").localeCompare(a.meta.review_date || "") || (b.meta.generated_at || "").localeCompare(a.meta.generated_at || "");
  const systems = Object.values(sys).map((rs) => { const work = rs.find((r) => r.kind === "working"), snaps = rs.filter((r) => r.kind !== "working").sort(byDate);
    const head = work || snaps[0]; return {name: head.meta.system, work, snaps, reviews: [head], head}; })
    .sort((a, b) => (b.head.meta.generated_at || b.head.meta.review_date || "").localeCompare(a.head.meta.generated_at || a.head.meta.review_date || ""));
  const vf = q.v || "all";
  const count = (v) => systems.filter((s) => v === "all" || s.reviews[0].meta.verdict === v).length;
  const view = $("#view");
  view.innerHTML = `<div class="page">
    <div class="ph"><div><h1>AI systems</h1><p class="lede">Every application and agent reviewed with AI-Gov, its latest verdict and its review history.</p></div></div>
    ${systems.length ? `<div class="toolbar"><div class="seg" id="pv">${[["all", "All"], ["blocked", "Blocked"], ["not-ready", "Not ready"], ["ready-with-conditions", "With conditions"], ["ready", "Ready"]].map(([k, l]) => `<button data-k="${k}" class="${vf === k ? "on" : ""}">${l}<span class="n">${count(k)}</span></button>`).join("")}</div>
      <span class="grow"></span><span class="input-wrap">${icon("search", "sm")}<input class="input" id="pq" placeholder="Filter systems" value="${esc(q.q || "")}"></span></div><div class="list" id="plist"></div>`
    : `<div class="card"><div class="empty">${icon("layers")}<div style="font-weight:560;color:var(--text);margin-bottom:6px">No reviews yet</div>
      <div class="small">Run <code>./aigov start path/to/app -j eu,uk</code>, complete the assessment, then <code>./aigov build</code> and <code>./aigov publish</code>.</div></div></div>`}
    ${systems.length ? `<div class="card pad" style="margin-top:28px;display:grid;grid-template-columns:auto 1fr;gap:16px;align-items:start;background:var(--surface-2)">
      <span class="brand-mark" style="background:var(--accent)">${icon("folder-open")}</span>
      <div><div style="font-weight:600;margin-bottom:4px">Add a system to the registry</div>
      <div class="small muted" style="margin-bottom:10px">Point your coding agent at the app and ask for an AI governance review, or run the steps yourself. Each system has a living record in <code>reviews/&lt;system&gt;/</code> that the app, the terminal and the agent all update; <code>publish</code> freezes dated snapshots.</div>
      <div class="small" style="display:flex;gap:8px;flex-wrap:wrap">${["./aigov start path/to/app -j eu,uk", "./aigov status", "./aigov build", "./aigov publish --commit"].map((c, i) => `<code class="tag outline" style="font-family:var(--mono)">${i + 1}. ${esc(c)}</code>`).join("")}</div></div></div>` : ""}
    <p class="small faint" style="margin-top:32px">Reviews support, and do not replace, qualified legal and compliance review. Not legal advice.</p></div>`;
  const draw = () => {
    const qq = (q.q || "").toLowerCase();
    const rows = systems.filter((s) => (vf === "all" || s.reviews[0].meta.verdict === vf) && (!qq || `${s.name} ${s.reviews[0].meta.target || ""}`.toLowerCase().includes(qq)));
    $("#plist").innerHTML = rows.map((s, i) => { const r = s.reviews[0], m = r.meta, c = r.counts || {}, fs = c.findings_by_severity || {};
      return `<div class="sys-card" style="--i:${i}"><a href="#/${enc(r.rid)}/overview" style="min-width:0">
        <h3>${esc(s.name)}</h3><div class="s">${esc(m.summary ? m.summary.slice(0, 180) + (m.summary.length > 180 ? "…" : "") : m.target || "")}</div>
        <div class="sev-counts">${SEVS.slice(0, 4).map((k) => `<span class="sev ${k}"><i><b></b><b></b><b></b></i><b>${fs[k] || 0}</b>&nbsp;<span class="muted" style="font-weight:450">${SEV[k].toLowerCase()}</span></span>`).join("")}
          <span>${plural(c.mandatory_gaps || 0, "mandatory gap")}</span><span class="flags">${(m.jurisdictions_resolved || []).filter((j) => (REGIME[j] || [])[1]).map((j) => flag(j)).join("")}</span></div></a>
        <div style="text-align:right;display:flex;flex-direction:column;align-items:flex-end;gap:10px">${verdictPill(m.verdict)}
          ${attnTags(r)}
          <div class="small muted" style="display:flex;gap:6px;align-items:center">${r.unpublished ? `<span class="tag local" data-tip="The living record has changed since the last published snapshot">Unpublished changes</span>` : ""}
            ${r.pending ? `<a class="tag applicable" href="#/${enc(r.rid)}/activity">${icon("loader-circle", "sm")}${plural(r.pending, "request")}</a>` : ""}
            ${r.kind === "working" ? `Updated ${fmtDate((m.generated_at || m.review_date || "").slice(0, 10))}` : `Reviewed ${fmtDate(m.review_date)}`}</div>
          ${s.snaps.length ? `<div style="display:flex;gap:6px;align-items:center" class="small muted">Snapshots ${s.snaps.map((h) => `<a href="#/${enc(h.rid)}/overview" class="snapdot" data-tip="Published ${esc(fmtDate(h.meta.review_date))}: ${esc((VERDICT[h.meta.verdict] || {}).label || "")}"><span class="vdot ${(VERDICT[h.meta.verdict] || VERDICT.explorer).tone}"></span>${esc(fmtDate(h.meta.review_date))}</a>`).join("")}</div>` : `<div class="small faint">Not published yet</div>`}</div></div>`; }).join("")
      || `<div class="empty">No systems match.</div>`;
  };
  if (systems.length) {
    draw();
    $("#pv").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; history.replaceState(null, "", "#/?v=" + b.dataset.k); renderPortfolio(); };
    $("#pq").oninput = (e) => { q.q = e.target.value; draw(); };
  }
}
