/* Obligations: law navigator + obligations register; provision record page. */
PAGES.obligations = {
  title: "Obligations",
  csv() { return [["Law", "Reference", "Title", "Group", "Mandatory", "Applicability", "Applies from", "Status", "Controls"], ...this.rows.map((p) => [rShort(p.regime), p.ref, p.title, p.group, p.mandatory ? "yes" : "no", p.applicability, p.applies_from, p.status, p.controls.join(" ")])]; },
  render(view, r) {
    if (r.id) return provisionPage(view, r.id);
    const d = S.d, x = S.x, q = r.q;
    const law = q.law || "", appl = q.appl || (x.explorer ? "all" : "live");
    renderTopbar([...baseCrumbs(), ["Obligations", href("obligations")], ...(law ? [[esc(rShort(law))]] : [])].map((c, i, a) => i === a.length - 1 ? [c[0]] : c));
    const openN = (rid) => d.provisions.filter((p) => p.regime === rid && x.live(p) && p.mandatory && ["gap", "partial"].includes(p.status)).length;
    const liveN = (rid) => d.provisions.filter((p) => (!rid || p.regime === rid) && (x.explorer || x.live(p))).length;
    const treeItem = (rid) => `<a href="${href("obligations", "", {law: rid})}" class="${law === rid ? "on" : ""}">${flag(rid)}<span class="lbl">${esc(rShort(rid))}</span>
      ${!x.explorer && openN(rid) ? `<span class="n alert" data-tip="Mandatory obligations with gaps">${openN(rid)}</span>` : `<span class="n">${liveN(rid)}</span>`}</a>`;
    const juris = d.regimes.filter((g) => g.type !== "framework"), fw = d.regimes.filter((g) => g.type === "framework");
    view.innerHTML = `<div class="page full"><div class="split">
      <div class="pane-l tree">
        <a href="${href("obligations")}" class="${!law ? "on" : ""}">${icon("layers", "sm")}<span class="lbl">All laws</span><span class="n">${liveN("")}</span></a>
        <div class="tree-h">Laws</div>${juris.map((g) => treeItem(g.id)).join("")}
        ${fw.length ? `<div class="tree-h">Frameworks (not law)</div>${fw.map((g) => treeItem(g.id)).join("")}` : ""}
      </div>
      <div class="pane-r"><div class="page" style="padding-top:24px">${law ? lawHeader(law) : `<div class="ph"><div><h1>Obligations</h1><p class="lede">${x.explorer
        ? "Every article, annex and section in the knowledge base, with the controls that implement it."
        : "Every provision of the laws in scope, whether it applies to this system and when, and how well the controls behind it are met."}</p></div></div>`}
        <div class="toolbar">
          <div class="seg" id="oappl">${(x.explorer ? [["all", "All"]] : [["live", "In scope"], ["applicable", "Applies now"], ["upcoming", "Upcoming"], ["not-applicable", "Not applicable"], ["all", "All"]])
            .map(([k, l]) => `<button data-k="${k}" class="${appl === k ? "on" : ""}">${l}</button>`).join("")}</div>
          ${x.explorer ? "" : `<label class="toggle"><input type="checkbox" id="oopen" ${q.status === "open" ? "checked" : ""}>Gaps only</label>`}
          ${q.from ? `<span class="focus-chip">From ${fmtDate(q.from)}<button id="ofrom">${icon("x", "sm")}</button></span>` : ""}
          ${q.group ? `<span class="focus-chip">${esc(q.group)}<button id="ogrp">${icon("x", "sm")}</button></span>` : ""}
          <span class="grow"></span><span class="input-wrap">${icon("search", "sm")}<input class="input" id="oq" placeholder="Filter by article or keyword" value="${esc(q.q || "")}"></span>
        </div><div id="olist"></div></div></div>
    </div></div>`;
    const draw = () => {
      const qq = (q.q || "").toLowerCase();
      const rows = d.provisions.filter((p) => (!law || p.regime === law) && (!q.group || p.group === q.group) && (!q.from || p.applies_from === q.from) &&
        (appl === "all" || (appl === "live" ? x.live(p) : p.applicability === appl)) && (q.status !== "open" || ["gap", "partial"].includes(p.status)) &&
        (!qq || `${p.ref} ${p.title} ${p.obligation} ${p.group}`.toLowerCase().includes(qq)));
      this.rows = rows;
      const cols = "120px minmax(0,1fr) 128px 112px 16px";
      const groups = {}; rows.forEach((p) => { const k = (law ? "" : rShort(p.regime) + " — ") + p.group; (groups[k] = groups[k] || []).push(p); });
      let i = 0;
      $("#olist").innerHTML = rows.length ? `<div class="list"><div class="list-h" style="grid-template-columns:${cols}"><span>Reference</span><span>Obligation</span><span>Applies</span><span>Status</span><span></span></div>
        ${Object.entries(groups).map(([g, ps]) => `<div class="group-h">${law ? "" : flag(ps[0].regime)}${esc(g)}<span class="n">${ps.length}</span></div>` + ps.map((p) => `<a class="row" style="--i:${i++};grid-template-columns:${cols}" href="${L.prov(p.id)}">
          <span class="mono small" style="color:var(--text-2)">${esc(p.ref)}</span>
          <div class="two"><div class="t">${esc(p.title)}${p.mandatory ? "" : ` <span class="tag" style="height:18px;font-size:11px">Good practice</span>`}</div><div class="s">${esc(p.obligation)}</div></div>
          <span>${p.applicability === "upcoming" ? `<span class="tag upcoming">${fmtDate(p.applies_from)}</span>` : p.applicability === "applicable" ? `<span class="small muted">Now</span>` : `<span class="small faint">${esc(APPL[p.applicability] || p.applicability)}</span>`}</span>
          ${x.explorer ? `<span class="small muted">${plural(p.controls.length, "control")}</span>` : st(p.status)}${icon("chevron-right", "go")}</a>`).join("")).join("")}</div>`
        : `<div class="list"><div class="empty">${icon("scale")}<div>No obligations match these filters.</div></div></div>`;
    };
    draw();
    $("#oappl").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; setQuery({appl: b.dataset.k}); PAGES.obligations.render(view, S.route); };
    const oo = $("#oopen"); if (oo) oo.onchange = (e) => { setQuery({status: e.target.checked ? "open" : ""}); q.status = e.target.checked ? "open" : ""; draw(); };
    $("#oq").oninput = (e) => { setQuery({q: e.target.value}); q.q = e.target.value; draw(); };
    const of = $("#ofrom"); if (of) of.onclick = () => go(href("obligations", "", Object.assign({}, q, {from: ""})));
    const og = $("#ogrp"); if (og) og.onclick = () => go(href("obligations", "", Object.assign({}, q, {group: ""})));
  },
};

function lawHeader(rid) {
  const x = S.x, r = x.reg[rid] || {id: rid, name: rid, status_counts: {}};
  const cls = x.cls[rid], ps = (S.d.prohibited_screen || []).find((s) => s.jurisdiction === rid);
  const cur = (S.d.currency || []).find((c) => c.id === rid);
  const open = x.explorer ? 0 : uniq((x.provByReg[rid] || []).filter((p) => x.live(p)).flatMap((p) => Object.entries(p.control_status || {}).filter(([, s]) => s !== "met" && s !== "not-applicable").map(([c]) => c))).length;
  return `<div class="ph" style="margin-bottom:18px">${open ? `<div class="actions" style="order:2"><button class="btn primary" data-lawreq="${esc(rid)}">${icon("refresh-cw", "sm")}Re-check ${plural(open, "gap")} with agent</button></div>` : ""}<div style="display:flex;gap:16px;align-items:flex-start">${flag(rid, true)}<div>
      <h1>${esc(rShort(rid))}</h1><p class="lede">${esc(r.name)}</p>
      <div class="hero" style="border:0;padding:0;margin:10px 0 0;display:flex;gap:18px;flex-wrap:wrap" ><span class="small muted">${esc((r.status || "").replace(/-/g, " "))}${r.kind ? " · " + esc(r.kind.replace(/-/g, " ")) : ""}</span>
      ${r.last_verified ? `<span class="small muted">Verified ${fmtDate(r.last_verified)}</span>` : ""}${r.confidence ? `<span class="small muted">Confidence ${esc(r.confidence)}</span>` : ""}
      ${r.file ? `<span class="small muted mono">${esc(r.file)}</span>` : ""}</div></div></div></div>
    ${!x.explorer && (cls || ps) ? `<div style="display:grid;grid-template-columns:${cls && ps ? "1fr 1fr" : "1fr"};gap:12px;margin-bottom:20px">
      ${cls ? `<div class="callout ${cls.level === "prohibited" ? "bad" : cls.level === "high" ? "warn" : ""}">${icon("scale")}<div><b>${esc(cls.result)}</b>${cls.rationale ? `<div class="muted" style="margin-top:4px">${esc(cls.rationale)}</div>` : ""}</div></div>` : ""}
      ${ps ? `<div class="callout ${ps.result === "fail" ? "bad" : ps.result === "pass" ? "ok" : "warn"}">${icon(ps.result === "fail" ? "octagon-x" : ps.result === "pass" ? "circle-check" : "circle-alert")}<div><b>Prohibited-practice screen: ${esc(ps.result)}</b>${ps.rationale ? `<div class="muted" style="margin-top:4px">${esc(ps.rationale)}</div>` : ""}</div></div>` : ""}</div>` : ""}
    ${cur && cur.notes ? `<div class="callout" style="margin-bottom:20px">${icon("history")}<div>${esc(cur.notes)}</div></div>` : ""}`;
}

function provisionPage(view, id) {
  const d = S.d, x = S.x, p = x.prov[id];
  if (!p) { view.innerHTML = `<div class="page"><div class="empty">Provision not found.</div></div>`; return; }
  const sib = (x.provByReg[p.regime] || []).filter((q) => x.explorer || x.live(q)).map((q) => q.id);
  const i = sib.indexOf(id), prev = sib[i - 1], next = sib[i + 1];
  renderTopbar([...baseCrumbs(), ["Obligations", href("obligations")], [esc(rShort(p.regime)), L.reg(p.regime)], [esc(p.ref)]],
    `<div class="pn"><a class="btn icon sm" ${prev ? `href="${L.prov(prev)}"` : "disabled"} data-tip="Previous provision">${icon("chevron-left", "sm")}</a><a class="btn icon sm" ${next ? `href="${L.prov(next)}"` : "disabled"} data-tip="Next provision">${icon("chevron-right", "sm")}</a></div>`);
  const r = x.reg[p.regime] || {};
  const ctrls = p.controls.map((c) => x.ctrl[c] || {id: c, title: c, status: "not-assessed"});
  const finds = d.findings.filter((f) => (f.provisions || []).includes(p.id));
  const days = p.applies_from ? daysBetween(d.meta.review_date, p.applies_from) : null;
  const tags = new Set((d.profile || {}).tags || []);
  const cond = (arr, all) => arr && arr.length ? `<div class="small" style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center"><span class="muted">${all ? "Requires all of" : "Triggered by any of"}</span>${arr.map((t) => `<span class="tag ${tags.has(t) ? "applicable" : "outline"}" ${tags.has(t) ? 'data-tip="Present in this system\'s profile"' : ""}>${tags.has(t) ? icon("check", "sm") : ""}${esc(t)}</span>`).join("")}</div>` : "";
  view.innerHTML = `<div class="page">
    <div class="ph"><div><div class="kicker">${flag(p.regime)}${esc(p.instrument || r.name || rShort(p.regime))}</div><h1>${esc(p.ref)} · ${esc(p.title)}</h1></div></div>
    <div class="detail"><div>
      <section class="sec"><div class="quote">${esc(p.obligation)}</div></section>
      ${x.explorer ? "" : `<section class="sec"><div class="sec-h"><h2>How it applies to this system</h2></div>
        <div class="callout ${p.applicability === "not-applicable" ? "" : p.applicability === "upcoming" ? "warn" : "bad"}" style="${p.applicability === "applicable" ? "background:var(--accent-soft);border-color:transparent" : ""}">${icon(p.applicability === "not-applicable" ? "circle-slash" : p.applicability === "upcoming" ? "calendar" : "scale")}
        <div><b>${esc(APPL[p.applicability] || p.applicability)}</b>${p.overridden ? ` <span class="tag outline">Reviewer override</span>` : ""}<div class="muted" style="margin-top:4px">${esc(p.applicability_reason || "")}</div>${cond(p.applies_if)}${cond(p.requires, true)}</div></div>
        <div style="display:flex;gap:8px;margin-top:10px"><button class="btn sm" id="pov">${icon("square-pen", "sm")}${p.overridden ? "Change override" : "Override applicability"}</button>
        ${p.applicability !== "not-applicable" && p.status !== "met" ? `<button class="btn sm" id="pask">${icon("refresh-cw", "sm")}Re-check with agent</button>` : ""}</div></section>`}
      <section class="sec"><div class="sec-h"><h2>Implemented by</h2><span class="sub">${plural(ctrls.length, "control")}</span></div>
        ${ctrls.map((c) => `<div class="card" style="margin-bottom:10px;overflow:hidden"><a class="link-row" style="border-radius:0" href="${L.ctrl(c.id)}"><span class="mono muted" style="width:56px">${esc(c.id)}</span><span class="t">${esc(c.title)}</span>${st(c.status)}</a>
          ${c.summary || (c.measures || []).length || (c.evidence || []).length ? `<div style="padding:0 12px 12px 80px">${c.summary ? `<div class="small" style="color:var(--text-2);margin-bottom:8px">${esc(c.summary)}</div>` : ""}
          ${(c.measures || []).length ? `<ul class="checks" style="margin-bottom:8px">${c.measures.map((m) => `<li>${icon("check", "sm y")}${esc(m)}</li>`).join("")}</ul>` : ""}
          ${(c.evidence || []).slice(0, 2).map(evBlock).join("")}</div>` : ""}</div>`).join("")}</section>
      ${x.explorer ? "" : `<section class="sec"><div class="sec-h"><h2>Relationship map</h2><a class="more" href="${href("map", "", {focus: "P:" + p.id, group: "0"})}">Open in traceability map ${icon("arrow-up-right", "sm")}</a></div>${miniMap(neighbourhood("obl", p.id))}</section>`}
      ${finds.length ? `<section class="sec"><div class="sec-h"><h2>Findings</h2></div><div class="links">${finds.map(findLink).join("")}</div></section>` : ""}
    </div>
    <aside class="rail">
      <div class="block"><dl class="props">
        <dt>Law</dt><dd><a href="${L.reg(p.regime)}" style="display:inline-flex;gap:8px;align-items:center">${flag(p.regime)}${esc(rShort(p.regime))}</a></dd>
        <dt>Group</dt><dd>${esc(p.group)}</dd>
        <dt>Type</dt><dd>${p.mandatory ? "Mandatory" : "Good practice"}</dd>
        ${x.explorer ? "" : `<dt>Status</dt><dd>${st(p.status)}</dd><dt>Applies</dt><dd>${esc(APPL[p.applicability] || p.applicability)}</dd>`}
        <dt>From</dt><dd>${p.applies_from ? `${fmtDate(p.applies_from)}${days > 0 ? ` <span class="small muted">· in ${days} days</span>` : ""}` : "—"}</dd>
        <dt>Binds</dt><dd>${(p.roles || []).length ? p.roles.map((q) => `<span class="tag outline">${esc(q)}</span>`).join(" ") : "<span class=muted>Any role</span>"}</dd>
      </dl></div>
      <div class="block"><div class="rail-h">Knowledge base</div><dl class="props">
        <dt>Verified</dt><dd>${fmtDate(r.last_verified)}</dd><dt>Confidence</dt><dd>${esc(r.confidence || "—")}</dd>
        ${p.verify ? `<dt>Check</dt><dd><span class="tag local">Verify against source</span></dd>` : ""}
        <dt>Source</dt><dd class="mono small" style="word-break:break-all">${esc(r.file || "—")}</dd><dt>ID</dt><dd class="mono small" style="word-break:break-all">${esc(p.id)}</dd>
      </dl></div>
    </aside></div></div>`;
  const pov = $("#pov"); if (pov) pov.onclick = () => overrideDialog(p);
  const pa = $("#pask"); if (pa) pa.onclick = () => requestDialog({title: `Re-check ${esc(rShort(p.regime))} ${esc(p.ref)}`, targets: {provisions: [p.id]}, paths: pathsFor(p.controls)});
}

function overrideDialog(p) {
  const live = LIVE.editable(), cur = (S.d.provision_overrides || []).find((o) => o.id === p.id) || {};
  const opts = [["not-applicable", "Does not apply"], ["applicable", "Applies now"], ["upcoming", "Applies later"], ["uncertain", "Uncertain"]];
  dialog({title: `Override applicability of ${esc(rShort(p.regime))} ${esc(p.ref)}`, sub: `Computed: ${esc(APPL[p.applicability] || p.applicability)}. ${esc(p.applicability_reason || "")}`,
    body: `<div class="fld"><label>Applicability</label><div class="seg" id="oa" style="width:100%">${opts.map(([k, l]) => `<button data-k="${k}" class="${(cur.applicability || (p.applicability === "not-applicable" ? "applicable" : "not-applicable")) === k ? "on" : ""}" style="flex:1;justify-content:center">${l}</button>`).join("")}</div></div>
      <div class="fld"><label for="or">Rationale <span class="faint">(required; shown on the review and in the workbook)</span></label><textarea id="or" rows="3" placeholder="e.g. No EU users: geofenced at the API gateway, confirmed by legal 2026-11-20">${esc(cur.rationale || "")}</textarea></div>
      <div id="ocmd"></div>`,
    foot: live ? `${cur.id ? `<button class="btn ghost" id="orm">${icon("trash-2", "sm")}Remove override</button>` : ""}<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="ogo">${icon("check", "sm")}Save override</button>`
      : `<span class="small muted grow">Opened from a file, so the app cannot write. Run the command instead.</span><button class="btn" data-x2>Close</button>`,
    onMount(el, close) {
      let appl = $("#oa .on", el).dataset.k;
      const cmd = () => { $("#ocmd", el).innerHTML = `<div class="fld"><label>${live ? "Same thing from the terminal" : "Command"}</label>${cmdBlock(`./aigov set ${LIVE.cmdSys()} --override ${p.id}=${appl}:${qarg($("#or", el).value.trim() || "rationale")}`)}</div>`; };
      $("#oa", el).onclick = (e) => { const b = e.target.closest("button"); if (!b) return; appl = b.dataset.k; $$("#oa button", el).forEach((x) => x.classList.toggle("on", x === b)); cmd(); };
      el.addEventListener("input", cmd); cmd();
      $("[data-x2]", el).onclick = close;
      const save = async (ov, btn) => { btn.disabled = true;
        try { const j = await saveSettings({overrides: [ov]}); close(); toast(j.changes.join("; ") || "Saved"); await refreshCatalog(j.catalog); }
        catch (e) { btn.disabled = false; toast(e.message); } };
      if (live) {
        $("#ogo", el).onclick = (e) => { const why = $("#or", el).value.trim(); if (!why) return toast("A rationale is required"); save({id: p.id, applicability: appl, rationale: why}, e.currentTarget); };
        const rm = $("#orm", el); if (rm) rm.onclick = (e) => save({id: p.id, remove: true}, e.currentTarget);
      }
    }});
}
