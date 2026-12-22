/* Law text: every article of the full legal texts in scope, its state for this system, and the text itself. */
const ASTATE = {applies: ["Applies now", "applicable"], upcoming: ["Applies later", "upcoming"], "needs-decision": ["Needs decision", "uncertain"],
  "not-applicable": ["Not applicable", "outline"], reference: ["Reference", "outline"]};
const astate = (s) => `<span class="tag ${(ASTATE[s] || [s, "outline"])[1]}">${esc((ASTATE[s] || [s])[0])}</span>`;
const KIND_LABEL = {obligation: "Obligation", prohibition: "Prohibition", classification: "Classification", right: "Individual right", definitions: "Definitions",
  scope: "Scope", authorities: "Duties of authorities", enforcement: "Enforcement", amending: "Amending provision", final: "Final provision", reference: "Reference", untriaged: "Not triaged"};
L.art = (id) => href("laws", id);
L.inst = (id) => href("laws", "", {law: id});

function loadLawText(inst) {
  window.AIGOV_LAW = window.AIGOV_LAW || {};
  if (window.AIGOV_LAW[inst]) return Promise.resolve(window.AIGOV_LAW[inst]);
  if (!BOOT.lawbase) return Promise.reject(new Error("no law text location"));
  return new Promise((ok, fail) => {
    const sc = document.createElement("script");
    sc.src = BOOT.lawbase.replace("{id}", inst);
    sc.onload = () => (window.AIGOV_LAW[inst] ? ok(window.AIGOV_LAW[inst]) : fail(new Error("empty")));
    sc.onerror = () => fail(new Error("Could not load " + sc.src));
    document.head.appendChild(sc);
  });
}

function lawTextHtml(rows) {
  return rows.map(([num, text]) => `<p class="lawp">${num ? `<b class="mono">${esc(num)}</b> ` : ""}${esc(text).replace(/\n/g, "<br>")}</p>`).join("");
}

PAGES.laws = {
  title: "Law text",
  csv() { return [["Instrument", "Reference", "Title", "Kind", "State", "Status", "Applies from", "Reason", "Controls", "ID"],
    ...this.rows.map((i) => [i.inst, i.ref, i.title, i.kind, i.state, i.status, i.applies_from || "", i.reason, (i.controls || []).join(" "), i.id])]; },
  render(view, r) {
    if (r.id) return articlePage(view, r.id);
    const d = S.d, q = r.q, arts = d.articles || [];
    const law = q.law || "", sf = q.state || "live";
    renderTopbar([...baseCrumbs(), ["Law text", href("laws")], ...(law ? [[esc(law)]] : [])].map((c, i, a) => i === a.length - 1 ? [c[0]] : c));
    const insts = d.instruments || [];
    const nd = (iid) => arts.filter((i) => i.inst === iid && i.state === "needs-decision").length;
    const gp = (iid) => arts.filter((i) => i.inst === iid && i.state === "applies" && ["gap", "partial"].includes(i.status)).length;
    const byReg = {}; insts.forEach((ins) => (byReg[ins.regime] = byReg[ins.regime] || []).push(ins));
    const live = (i) => ["applies", "upcoming", "needs-decision"].includes(i.state);
    view.innerHTML = `<div class="page full"><div class="split">
      <div class="pane-l tree">
        <a href="${href("laws", "", {state: sf})}" class="${!law ? "on" : ""}">${icon("layers", "sm")}<span class="lbl">All instruments</span><span class="n">${arts.filter(live).length}</span></a>
        ${Object.entries(byReg).map(([rg, list]) => `<div class="tree-h">${flag(rg)} ${esc(rShort(rg))}</div>${list.map((ins) => `<a href="${href("laws", "", {law: ins.id, state: sf})}" class="${law === ins.id ? "on" : ""}" data-tip="${esc(ins.title)}">
          <span class="lbl">${esc(((ins.title.match(/\(([^()]+)\)$/) || [])[1] || ins.title).replace(/^retained Regulation.*$/, "UK GDPR"))}</span>
          ${nd(ins.id) ? `<span class="n alert" data-tip="Articles needing a reviewer decision">${nd(ins.id)}</span>` : gp(ins.id) ? `<span class="n alert" data-tip="Articles with gaps">${gp(ins.id)}</span>` : `<span class="n">${arts.filter((i) => i.inst === ins.id && live(i)).length}</span>`}</a>`).join("")}`).join("")}
      </div>
      <div class="pane-r"><div class="page" style="padding-top:24px">${law ? instHeader(law) : `<div class="ph"><div><h1>Law text</h1><p class="lede">Every article, section and annex of the full legal texts in scope, whether it binds this system, and how well it is met. Analysis for legal sign-off, not legal advice.</p></div></div>`}
        <div class="toolbar">
          <div class="seg" id="lst">${[["live", "In scope"], ["applies", "Applies now"], ["upcoming", "Later"], ["needs-decision", "Needs decision"], ["not-applicable", "Not applicable"], ["reference", "Reference"], ["all", "All"]]
            .map(([k, l]) => `<button data-k="${k}" class="${sf === k ? "on" : ""}">${l}</button>`).join("")}</div>
          <label class="toggle"><input type="checkbox" id="lgap" ${q.status === "open" ? "checked" : ""}>Gaps only</label>
          <span class="grow"></span><span class="input-wrap">${icon("search", "sm")}<input class="input" id="lq" placeholder="Filter by article or keyword" value="${esc(q.q || "")}"></span>
        </div><div id="llist"></div></div></div>
    </div></div>`;
    const draw = () => {
      const qq = (q.q || "").toLowerCase();
      const rows = arts.filter((i) => (!law || i.inst === law) && (sf === "all" || (sf === "live" ? live(i) : i.state === sf))
        && (q.status !== "open" || ["gap", "partial"].includes(i.status)) && (!qq || `${i.ref} ${i.title} ${i.reason} ${i.note || ""} ${i.id}`.toLowerCase().includes(qq)));
      this.rows = rows;
      const shown = rows.slice(0, 1500);
      const cols = "130px minmax(0,1fr) 128px 112px 16px";
      const groups = {}; shown.forEach((i) => { const k = (law ? "" : i.inst + " — ") + (i.path[0] || "Provisions"); (groups[k] = groups[k] || []).push(i); });
      let n = 0;
      $("#llist").innerHTML = rows.length ? `<div class="list"><div class="list-h" style="grid-template-columns:${cols}"><span>Reference</span><span>Article</span><span>State</span><span>Status</span><span></span></div>
        ${Object.entries(groups).map(([g, is]) => `<div class="group-h">${flag(is[0].regime)}${esc(g)}<span class="n">${is.length}</span></div>` + is.map((i) => `<a class="row" style="--i:${Math.min(n++, 40)};grid-template-columns:${cols}" href="${L.art(i.id)}">
          <span class="mono small" style="color:var(--text-2)">${esc(i.ref)}</span>
          <div class="two"><div class="t">${esc(i.title || KIND_LABEL[i.kind] || "")}</div><div class="s">${esc(i.reason)}</div></div>
          <span>${i.state === "upcoming" && i.applies_from ? `<span class="tag upcoming">${fmtDate(i.applies_from)}</span>` : astate(i.state)}</span>
          ${["applies", "upcoming"].includes(i.state) ? st(i.status) : `<span class="small faint">${esc(KIND_LABEL[i.kind] || i.kind)}</span>`}${icon("chevron-right", "go")}</a>`).join("")).join("")}</div>
          ${rows.length > shown.length ? `<p class="small muted" style="margin-top:12px">Showing the first ${shown.length} of ${rows.length}. Pick an instrument or filter to see the rest, or export the CSV.</p>` : ""}`
        : `<div class="list"><div class="empty">${icon("book-open")}<div>No articles match these filters.</div></div></div>`;
    };
    draw();
    $("#lst").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; setQuery({state: b.dataset.k}); PAGES.laws.render(view, S.route); };
    $("#lgap").onchange = (e) => { setQuery({status: e.target.checked ? "open" : ""}); q.status = e.target.checked ? "open" : ""; draw(); };
    $("#lq").oninput = (e) => { setQuery({q: e.target.value}); q.q = e.target.value; draw(); };
  },
};

function instHeader(iid) {
  const ins = (S.d.instruments || []).find((i) => i.id === iid) || {id: iid, title: iid};
  const c = ins.counts || {};
  return `<div class="ph" style="margin-bottom:18px"><div style="display:flex;gap:16px;align-items:flex-start">${flag(ins.regime, true)}<div>
    <h1>${esc(ins.title)}</h1>
    <div class="small muted" style="display:flex;gap:16px;flex-wrap:wrap;margin-top:8px"><span>${esc(ins.version || "")}</span>${ins.form ? `<span>${esc(ins.form)}${ins.form === "directive" ? " (binds through national law)" : ""}</span>` : ""}
      ${ins.url ? `<a href="${esc(ins.url)}" target="_blank" rel="noopener">Official text ${icon("external-link", "sm")}</a>` : ""}${ins.unapplied_effects ? `<span data-tip="Amendments made by later legislation that the publisher has not yet written into this text">${ins.unapplied_effects} amendments not yet applied by publisher</span>` : ""}</div>
    <div class="small" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">${Object.entries(ASTATE).map(([k]) => c[k] ? `${astate(k)}<span class="muted" style="margin-right:6px">${c[k]}</span>` : "").join("")}</div>
  </div></div></div>`;
}

function articlePage(view, id) {
  const d = S.d, x = S.x, arts = d.articles || [];
  const it = arts.find((i) => i.id === id);
  if (!it) { view.innerHTML = `<div class="page"><div class="empty">Article not found.</div></div>`; return; }
  const ins = (d.instruments || []).find((i) => i.id === it.inst) || {title: it.inst};
  const sib = arts.filter((i) => i.inst === it.inst).map((i) => i.id), k = sib.indexOf(id), prev = sib[k - 1], next = sib[k + 1];
  renderTopbar([...baseCrumbs(), ["Law text", href("laws")], [esc(it.inst), L.inst(it.inst)], [esc(it.ref)]],
    `<div class="pn"><a class="btn icon sm" ${prev ? `href="${L.art(prev)}"` : "disabled"} data-tip="Previous">${icon("chevron-left", "sm")}</a><a class="btn icon sm" ${next ? `href="${L.art(next)}"` : "disabled"} data-tip="Next">${icon("chevron-right", "sm")}</a></div>`);
  const ctrls = (it.controls || []).map((c) => x.ctrl[c] || {id: c, title: c, status: "not-assessed"});
  const dec = it.decision;
  const cmd = `./aigov decide ${LIVE.cmdSys()} --article ${it.id} --applies yes|no --rationale ${qarg("why it does or does not bind this system")}`;
  const tone = it.state === "needs-decision" ? "warn" : it.state === "applies" ? (["gap", "partial"].includes(it.status) ? "bad" : "") : "";
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${flag(it.regime)}${esc(ins.title)}</div><h1>${esc(it.ref)}${it.title ? " · " + esc(it.title) : ""}</h1>
      ${it.path.length ? `<p class="lede small">${it.path.map(esc).join(" › ")}</p>` : ""}</div></div>
    <div class="detail"><div>
      <section class="sec"><div class="sec-h"><h2>How it applies to this system</h2></div>
        <div class="callout ${tone}">${icon(it.state === "not-applicable" ? "circle-slash" : it.state === "upcoming" ? "calendar" : it.state === "needs-decision" ? "circle-alert" : it.state === "reference" ? "book-open" : "scale")}
          <div><b>${esc((ASTATE[it.state] || [it.state])[0])}</b>${["applies", "upcoming"].includes(it.state) ? ` · ${st(it.status)}` : ""}<div class="muted" style="margin-top:4px">${esc(it.decision ? "Decided by a reviewer (below)." + (it.state === "upcoming" && it.applies_from ? " Applies from " + it.applies_from + "." : "") : it.reason)}</div>
          ${it.note ? `<div style="margin-top:6px">${icon("info", "sm")} ${esc(it.note)}</div>` : ""}</div></div>
        ${dec ? `<div class="callout" style="margin-top:10px">${icon("gavel")}<div><b>Reviewer decision: ${dec.applies ? "applies" : "does not apply"}${dec.status ? `, ${esc(dec.status)}` : ""}</b>
          <div class="muted" style="margin-top:4px">${esc(dec.rationale || "")}</div><div class="small faint" style="margin-top:4px">${esc(dec.decided_by || "")} ${esc(dec.date || "")}</div>
          ${(dec.evidence || []).map(evBlock).join("")}</div></div>` : ""}
        ${it.kind !== "reference" && !["reference"].includes(it.state) ? `<div class="fld" style="margin-top:12px"><label>${dec ? "Change the decision" : it.state === "needs-decision" ? "Decide it" : "Record a decision (overrides the triage)"}</label>${cmdBlock(cmd)}</div>` : ""}
      </section>
      <section class="sec"><div class="sec-h"><h2>Text</h2>${ins.url ? `<a class="more" href="${esc(ins.url)}" target="_blank" rel="noopener">Official source ${icon("external-link", "sm")}</a>` : ""}</div>
        <div class="card pad lawtext" id="atext"><span class="muted small">Loading the text…</span></div></section>
      ${ctrls.length ? `<section class="sec"><div class="sec-h"><h2>Shown met by</h2><span class="sub">${plural(ctrls.length, "control")}</span></div>
        ${ctrls.map((c) => `<a class="link-row card" style="margin-bottom:8px" href="${L.ctrl(c.id)}"><span class="mono muted" style="width:56px">${esc(c.id)}</span><span class="t">${esc(c.title)}</span>${st(c.status)}</a>`).join("")}</section>` : ""}
      ${(it.provisions || []).length ? `<section class="sec"><div class="sec-h"><h2>Summarised in</h2></div><div class="links">${it.provisions.map((p) => x.prov[p] ? `<a class="link-row card" href="${L.prov(p)}"><span class="mono muted">${esc(x.prov[p].ref)}</span><span class="t">${esc(x.prov[p].title)}</span>${st(x.prov[p].status)}</a>` : "").join("")}</div></section>` : ""}
    </div>
    <aside class="rail"><div class="block"><dl class="props">
      <dt>Instrument</dt><dd><a href="${L.inst(it.inst)}">${esc(it.inst)}</a></dd>
      <dt>Kind</dt><dd>${esc(KIND_LABEL[it.kind] || it.kind)}</dd>
      <dt>State</dt><dd>${astate(it.state)}</dd>
      ${["applies", "upcoming"].includes(it.state) ? `<dt>Status</dt><dd>${st(it.status)}</dd>` : ""}
      <dt>From</dt><dd>${it.applies_from ? fmtDate(it.applies_from) : "—"}</dd>
      <dt>Version</dt><dd class="small">${esc(ins.version || "—")}</dd>
      <dt>ID</dt><dd class="mono small" style="word-break:break-all">${esc(it.id)}</dd>
    </dl></div></aside></div></div>`;
  loadLawText(it.inst).then((t) => {
    let node = it.node, rows = t[node];
    while (!rows && node.includes(".")) { node = node.slice(0, node.lastIndexOf(".")); rows = t[node]; }
    $("#atext").innerHTML = rows && rows.length ? lawTextHtml(rows) : `<span class="muted small">No text for this node.</span>`;
  }).catch(() => {
    const el = $("#atext"); if (el) el.innerHTML = `<span class="muted small">The text is not available from this copy of the review. ${ins.url ? `Read it at the <a href="${esc(ins.url)}" target="_blank" rel="noopener">official source</a>, or` : ""} in the knowledge base: <span class="mono">laws/${esc(it.inst)}/text.md</span>.</span>`;
  });
}
