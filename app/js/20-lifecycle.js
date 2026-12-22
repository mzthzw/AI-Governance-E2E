/* After the first review: what changed since (code, law, dates), what is due, incidents and their reporting deadlines.
   The same data and actions as `aigov due`, `aigov update`, `aigov diff` and `aigov incident` in the terminal. */
const DUE_KIND = {review: ["Periodic review", "calendar"], incident: ["Incident report", "shield-alert"], obligation: ["Obligation", "scale"],
  finding: ["Finding", "flag"], test: ["Test run", "flask-conical"], law: ["Law changed", "book-open"], code: ["Code changed", "git-branch"],
  request: ["Coding agent", "send"], publish: ["Publish", "lock"], error: ["Error", "circle-alert"]};
const LEVEL = {overdue: ["Overdue", "gap"], soon: ["Due", "partial"], info: ["Note", "na"]};
const INC_ST = {overdue: ["Overdue", "gap"], due: ["Due", "partial"], reported: ["Reported", "met"], "not-required": ["Not required", "na"],
  "no-clock": ["No fixed deadline", "unverified"], "not-in-force": ["Not in force yet", "na"], closed: ["Closed", "na"]};
const STAGE = {"pre-production": "Pre-production", pilot: "Pilot", production: "In production", retired: "Retired"};
const pill = (map, k) => `<span class="st ${(map[k] || [k, "na"])[1]}">${esc((map[k] || [k])[0])}</span>`;
const fmtWhen = (s) => { if (!s) return "—"; if (s.length <= 10) return fmtDate(s); const d = new Date(s); return isNaN(d) ? s : d.toLocaleString(undefined, {day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"}); };
function countdown(s) {
  if (!s) return "";
  const h = (new Date(s) - Date.now()) / 36e5;
  if (h < 0) return `${Math.abs(h) < 48 ? Math.round(-h) + " h" : Math.round(-h / 24) + " days"} late`;
  return `in ${h < 48 ? Math.round(h) + " h" : Math.round(h / 24) + " days"}`;
}
const attention = () => (S.d && S.d.counts && S.d.counts.attention) || {overdue: 0, soon: 0, kinds: []};
const openIncidents = () => (S.d.incidents || []).filter((i) => i.status !== "closed");
const LIFE_KINDS = {code: "git-branch", law: "book-open"};

// ---------------------------------------------------------------- overview block
function sinceSection() {
  const d = S.d, s = d.since;
  if (!s) return "";
  const lc = s.lifecycle || {}, a = attention();
  const code = s.code || {}, law = s.law || {};
  const lawN = law.available ? (law.provisions || []).length + (law.laws || []).length + (law.regimes || []).length + (law.controls || []).length : 0;
  const incs = openIncidents(), incOver = incs.reduce((n, i) => n + (i.overdue || 0), 0);
  const tile = (ic, title, val, sub, tone, h) => `<a class="card pad lc-tile ${tone || ""}" href="${h}">${icon(ic)}<div><div class="t">${title}</div><div class="v">${val}</div><div class="s">${sub}</div></div></a>`;
  const due = (d.due || []).filter((x) => x.level !== "info").slice(0, 5);
  return `<section class="sec"><div class="sec-h"><h2>Since the last review</h2>
      <span class="sub">${lc.last_review ? `Published ${fmtDate(lc.last_review)}` : "Not published yet"}${lc.next_review ? ` · next review ${fmtDate(lc.next_review)}` : ""} · ${esc(STAGE[lc.stage] || lc.stage || "")}</span>
      <a class="more" href="${href("changes")}">Details ${icon("arrow-right", "sm")}</a></div>
    <div class="lc-tiles">
      ${tile("git-branch", "Code", code.available ? (code.count ? plural(code.count, "file") + " changed" : "No changes") : "Not compared", code.available ? (code.count ? `${plural((code.controls || []).length, "control")} rest on the changed lines` : `${esc(code.base || "")} → ${esc(code.head || "")}`) : esc(code.reason || ""), code.count ? "warn" : "", href("changes", "", {s: "code"}))}
      ${tile("book-open", "Law", law.available ? (lawN ? plural(lawN, "change") : "No changes") : "Not compared", law.available ? (lawN ? "in the laws and knowledge base this review uses" : `knowledge base ${esc((law.now || {}).commit || "")}`) : esc(law.reason || ""), lawN ? "warn" : "", href("changes", "", {s: "law"}))}
      ${tile("calendar", "Dates", (s.newly_applicable || []).length ? plural(s.newly_applicable.length, "obligation") + " now apply" : lc.state === "overdue" ? "Review overdue" : "On track", lc.next_review ? `Next review ${fmtDate(lc.next_review)}${lc.days_left != null ? ` (${lc.days_left < 0 ? -lc.days_left + " days late" : "in " + lc.days_left + " days"})` : ""}` : "Publish to start the review cycle", (s.newly_applicable || []).length || lc.state === "overdue" ? "bad" : lc.state === "due-soon" ? "warn" : "", href("changes", "", {s: "dates"}))}
      ${tile("shield-alert", "Incidents", incs.length ? plural(incs.length, "open incident") : "None open", incOver ? `${plural(incOver, "report")} overdue` : incs.length ? "Reports on track" : "Log one when something goes wrong", incOver ? "bad" : incs.length ? "warn" : "", href("incidents"))}
    </div>
    ${due.length ? `<div class="list" style="margin-top:12px">${due.map((x, i) => dueRow(x, i)).join("")}</div>` : ""}
    ${!s.nothing ? `<div class="callout qcall" style="margin:12px 0 0">${icon("refresh-cw")}<div><b>${plural((s.recheck || []).length, "control")} to re-check.</b> One focused request covers only what changed, so the agent reads the changed lines and the changed law, not the whole code base.</div>
      <button class="btn primary sm" data-update style="margin-left:auto">${icon("send", "sm")}Re-review the changes</button></div>` : ""}
  </section>`;
}
function dueRow(x, i) {
  const k = DUE_KIND[x.kind] || [x.kind, "circle-dot"];
  const h = x.kind === "incident" ? href("incidents") : x.kind === "finding" && x.title.match(/^F-\d+/) ? L.find(x.title.match(/^F-\d+/)[0]) : ["code", "law", "review", "obligation"].includes(x.kind) ? href("changes") : x.kind === "test" ? href("tests") : x.kind === "request" ? href("activity") : href("changes");
  return `<a class="row" style="--i:${i};grid-template-columns:96px 28px minmax(0,1fr) 150px" href="${h}">${pill(LEVEL, x.level)}${icon(k[1], "sm")}
    <div class="two"><div class="t">${esc(x.title)}</div>${x.detail ? `<div class="s">${esc(x.detail)}</div>` : ""}</div>
    <span class="small muted" style="text-align:right">${x.date ? `${fmtWhen(x.date)}${x.kind === "incident" && x.date.length > 10 ? `<div class="faint">${esc(countdown(x.date))}</div>` : ""}` : ""}</span></a>`;
}
document.addEventListener("click", (e) => { if (e.target.closest("[data-update]")) { e.preventDefault(); updateDialog(); } });

// ---------------------------------------------------------------- since the last review (page)
PAGES.changes = {
  title: "Since last review",
  render(view, r) {
    renderTopbar([...baseCrumbs(), ["Since last review"]]);
    const d = S.d, s = d.since;
    if (!s) {
      view.innerHTML = `<div class="page"><div class="ph"><div><h1>Since the last review</h1></div></div><div class="callout">${icon("info")}<div>${LIVE.snapshot() ? "This is a published snapshot: it does not change. Open the working copy to see what changed since." : "Change tracking works on records in the registry. Register this review with <span class='mono'>./aigov publish</span>."}</div></div></div>`;
      return;
    }
    const lc = s.lifecycle || {}, code = s.code || {}, law = s.law || {}, df = s.diff;
    const live = LIVE.editable();
    const sec = (id, title, sub, body) => `<section class="sec" id="lc-${id}"><div class="sec-h"><h2>${title}</h2>${sub ? `<span class="sub">${sub}</span>` : ""}</div>${body}</section>`;
    const empty = (t) => `<div class="small muted">${t}</div>`;
    const rowsList = (rows) => rows.length ? `<div class="list">${rows.join("")}</div>` : "";
    const cl = (cid) => S.x.ctrl[cid] ? `<a class="tag outline mono" href="${L.ctrl(cid)}">${esc(cid)}</a>` : `<span class="tag outline mono">${esc(cid)}</span>`;
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Since the last review</h1><p class="lede">What changed in the code, the law and the calendar since this system was last reviewed${lc.last_review ? ` (published ${fmtDate(lc.last_review)})` : ""}, and what is due. Re-review only what changed.</p></div>
        <div class="actions">${!s.nothing ? `<button class="btn primary" data-update>${icon("send", "sm")}Re-review the changes</button>` : ""}</div></div>
      ${s.compared === false ? `<div class="callout" style="margin-bottom:24px">${icon("info")}<div>No baseline yet, so there is nothing to compare against. Publishing (<code>aigov publish</code>) records what was reviewed, and this page then shows what changed since. Reviews published before change tracking need one more publish.</div></div>` : ""}
      ${s.nothing ? `<div class="callout ok" style="margin-bottom:24px">${icon("circle-check")}<div>Nothing changed since the last review.${lc.state === "overdue" ? " The periodic review is due: confirm the facts on the <a href='" + href("questions") + "'>Questions</a> page, then publish." : ""}</div></div>` : ""}
      ${!live ? `<div class="fld"><label>From the terminal</label>${cmdBlock(`./aigov update ${LIVE.cmdSys()}`)}</div>` : ""}

      ${sec("due", "What is due", `Next ${60} days`, (d.due || []).length ? rowsList(d.due.map((x, i) => dueRow(x, i))) : empty("Nothing due."))}

      ${sec("cycle", "Review cycle", "", `<dl class="props" style="max-width:560px">
        <dt>Stage</dt><dd>${esc(STAGE[lc.stage] || lc.stage || "—")}</dd>
        <dt>Live since</dt><dd>${lc.launched ? fmtDate(lc.launched) : "—"}</dd>
        <dt>Last published</dt><dd>${lc.last_review ? fmtDate(lc.last_review) : "Never"}</dd>
        <dt>Reviewed every</dt><dd>${plural(lc.review_every_days || 365, "day")}</dd>
        <dt>Next review</dt><dd>${lc.next_review ? `${fmtDate(lc.next_review)} ${lc.state === "overdue" ? pill(LEVEL, "overdue") : lc.state === "due-soon" ? pill(LEVEL, "soon") : ""}` : "After the first publish"}</dd>
        <dt>Baseline</dt><dd class="small">${s.baseline ? `${esc(s.baseline.reason || "")} · ${esc(actorLabel(s.baseline.by || ""))} · ${fmtWhen((s.baseline.at || "").slice(0, 16))}` : "None yet: the first publish records what was reviewed"}</dd></dl>
        <div style="margin-top:10px"><a class="small" href="${href("settings")}">${icon("sliders-horizontal", "sm")} Change the stage or cycle in Settings</a></div>`)}

      ${sec("code", "Code", code.available ? (code.count ? `${plural(code.count, "file")} changed in scope · ${esc(code.base)} → ${esc(code.head)}` : `No changes · ${esc(code.base || "")} → ${esc(code.head || "")}`) : "Not compared",
        !code.available ? `<div class="callout">${icon("info")}<div>${esc(code.reason || "")}</div></div>`
        : code.count ? `${rowsList(code.files.map((f, i) => `<div class="row" style="--i:${i};grid-template-columns:90px minmax(0,1fr) auto;cursor:default"><span class="tag ${f.change === "added" ? "applicable" : f.change === "deleted" ? "bad" : "outline"}">${esc(f.change)}</span>
            <div class="two"><div class="t mono">${esc(f.path)}</div>${f.from ? `<div class="s">was ${esc(f.from)}</div>` : (f.hunks || []).length ? `<div class="s">lines ${esc(f.hunks.slice(0, 8).map((h) => h.length > 2 ? (h[3] > 1 ? `${h[2]}-${h[2] + h[3] - 1}` : h[3] ? String(h[2]) : `after ${h[2] - 1}`) : String(h[0])).join(", "))}</div>` : ""}</div><span></span></div>`))}
            ${(code.controls || []).length ? `<div class="small" style="margin-top:10px"><span class="muted">Controls whose evidence or components changed:</span> <span class="flags" style="flex-wrap:wrap">${code.controls.map(cl).join("")}</span></div>` : ""}
            ${code.unmapped ? `<div class="small muted" style="margin-top:6px">${plural(code.unmapped, "new file")} no component or evidence points at yet: the re-check looks at what they add.</div>` : ""}`
        : empty("No files in the review scope changed."))}

      ${sec("law", "Law and knowledge base", law.available ? `knowledge base ${esc((law.since || {}).commit || "?")} → ${esc((law.now || {}).commit || "?")}` : "Not compared",
        !law.available ? `<div class="callout">${icon("info")}<div>${esc(law.reason || "")}</div></div>`
        : (law.provisions || []).length + (law.laws || []).length + (law.regimes || []).length + (law.controls || []).length ? `${rowsList([
            ...(law.provisions || []).map((p, i) => `<a class="row" style="--i:${i};grid-template-columns:90px minmax(0,1fr) auto" href="${S.x.prov[p.id] ? L.prov(p.id) : href("obligations")}"><span class="tag ${p.change === "added" ? "applicable" : p.change === "removed" ? "bad" : "outline"}">${esc(p.change)}</span>
              <div class="two"><div class="t">${flag(p.regime)} ${esc(p.ref)} · ${esc(p.title)}</div><div class="s">${(p.fields || []).length ? "Changed: " + esc(p.fields.join(", ")) : ""}${p.applicability[0] !== p.applicability[1] ? ` ${esc(APPL[p.applicability[0]] || p.applicability[0])} → ${esc(APPL[p.applicability[1]] || p.applicability[1])}` : ""}</div></div>
              <span class="flags">${(p.controls || []).slice(0, 4).map((c) => `<span class="tag outline mono">${esc(c)}</span>`).join("")}</span></a>`),
            ...(law.laws || []).map((l, i) => `<a class="row" style="--i:${i};grid-template-columns:90px minmax(0,1fr)" href="${href("laws", "", {law: l.id})}"><span class="tag outline">text</span><div class="two"><div class="t">${esc(l.id)} ${esc(l.change)}</div><div class="s">${l.units != null ? plural(l.units, "article") + " changed" : "Run aigov update for the article-level comparison"}</div></div></a>`),
            ...(law.regimes || []).map((g, i) => `<a class="row" style="--i:${i};grid-template-columns:90px minmax(0,1fr)" href="${L.reg(g.id)}"><span class="tag outline">entry</span><div class="two"><div class="t">${flag(g.id)} ${esc(rShort(g.id))}</div><div class="s">${esc(g.changes.join("; "))}</div></div></a>`),
            ...(law.controls || []).map((c, i) => `<a class="row" style="--i:${i};grid-template-columns:90px minmax(0,1fr)" href="${L.ctrl(c.id)}"><span class="tag outline">control</span><div class="two"><div class="t">${esc(c.id)} ${esc(c.title)}</div><div class="s">Requirement changed</div></div></a>`)])}`
        : empty("Nothing that bears on this system changed in the knowledge base."))}

      ${sec("dates", "Obligations that started to apply", s.since ? `since ${fmtDate(s.since)}` : "",
        (s.newly_applicable || []).length ? rowsList(s.newly_applicable.map((n, i) => `<a class="row" style="--i:${i};grid-template-columns:110px minmax(0,1fr) 120px" href="${S.x.prov[n.id] ? L.prov(n.id) : L.art ? L.art(n.id) : href("laws")}"><span class="small muted">${fmtDate(n.applies_from)}</span>
          <div class="two"><div class="t">${flag(n.regime)} ${esc(n.ref)} · ${esc(n.title)}</div></div>${st(n.status)}</a>`)) : empty("None."))}

      ${df ? sec("diff", `Compared with the snapshot of ${fmtDate(df.snapshot.slice(0, 10))}`, df.empty ? "No differences" : "", df.empty ? "" : `
        <div class="list">
          ${df.from_verdict !== df.to_verdict ? `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">Verdict</span><div>${verdictPill(df.from_verdict)} ${icon("arrow-right", "sm")} ${verdictPill(df.to_verdict)}</div></div>` : ""}
          ${(df.legal || []).map((j) => `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">${esc(j.name)}</span><div>${verdictPill(LEGAL[j.from])} ${icon("arrow-right", "sm")} ${verdictPill(LEGAL[j.to])}</div></div>`).join("")}
          ${df.mandatory_gaps[0] !== df.mandatory_gaps[1] ? `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">Mandatory gaps</span><div>${df.mandatory_gaps[0]} ${icon("arrow-right", "sm")} <b>${df.mandatory_gaps[1]}</b></div></div>` : ""}
          ${[...df.findings.added.map((f) => `<a class="row" style="grid-template-columns:140px minmax(0,1fr)" href="${L.find(f.id)}"><span class="small muted">New finding</span><div class="t">${sev(f.severity)} <span class="mono">${esc(f.id)}</span> ${esc(f.title)}</div></a>`),
            ...df.findings.status.map((f) => `<a class="row" style="grid-template-columns:140px minmax(0,1fr)" href="${L.find(f.id)}"><span class="small muted">Finding</span><div class="t"><span class="mono">${esc(f.id)}</span> ${esc(FSTATUS[f.from] || f.from)} ${icon("arrow-right", "sm")} ${esc(FSTATUS[f.to] || f.to)} · ${esc(f.title)}</div></a>`),
            ...df.controls.map((c) => `<a class="row" style="grid-template-columns:140px minmax(0,1fr)" href="${L.ctrl(c.id)}"><span class="small muted">Control</span><div class="t"><span class="mono">${esc(c.id)}</span> ${st(c.from)} ${icon("arrow-right", "sm")} ${st(c.to)} ${esc(c.title)}</div></a>`),
            ...["added", "removed"].flatMap((k) => [...(df.jurisdictions[k] || []).map((j) => `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">Jurisdiction ${k}</span><div>${flag(j)} ${esc(rShort(j))}</div></div>`),
              ...(df.tags[k] || []).map((t) => `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">Tag ${k}</span><div class="mono">${esc(t)}</div></div>`)]),
            ...df.tests.map((t) => `<a class="row" style="grid-template-columns:140px minmax(0,1fr)" href="${href("tests")}"><span class="small muted">Test run</span><div class="t">${esc(t)}</div></a>`),
            ...df.incidents.map((t) => `<a class="row" style="grid-template-columns:140px minmax(0,1fr)" href="${href("incidents")}"><span class="small muted">Incident</span><div class="t">${esc(t)}</div></a>`)].join("")}
          ${df.provisions ? `<div class="row" style="grid-template-columns:140px minmax(0,1fr);cursor:default"><span class="small muted">Obligations</span><div class="small">${plural(df.provisions, "obligation")} changed applicability or status</div></div>` : ""}
        </div><div class="fld" style="margin-top:12px"><label>Full comparison</label>${cmdBlock(`./aigov diff ${LIVE.cmdSys()}`)}</div>`) : ""}
    </div>`;
    if (r.q.s) { const el = $("#lc-" + r.q.s, view); if (el) setTimeout(() => el.scrollIntoView({block: "start"}), 30); }
  },
};

// ---------------------------------------------------------------- re-review dialog
async function updateDialog() {
  const live = LIVE.editable();
  const cmd = `./aigov update ${LIVE.cmdSys()} --queue`;
  if (!live) {
    dialog({title: "Re-review the changes", sub: "One scoped re-check for your coding agent", body: `<p class="small muted">${LIVE.snapshot() ? "This is a published snapshot." : "Opened from a file, so the app cannot write."} In your coding agent's terminal:</p>${cmdBlock(cmd)}<p class="small muted">It compares the code, the law and the dates with the last review and queues one request that covers only the differences. <span class="mono">aigov update ${esc(LIVE.cmdSys())}</span> without <span class="mono">--queue</span> just shows them.</p>`,
      foot: `<button class="btn" data-x2>Close</button>`, onMount(el, close) { $("[data-x2]", el).onclick = close; }});
    return;
  }
  dialog({title: "Re-review the changes", sub: "Working out what changed since the last review…", wide: true,
    body: `<div class="empty">${icon("loader-circle", "spin")}<div>Comparing the code and the knowledge base with the baseline…</div></div>`,
    foot: `<span class="small muted grow">${BOOT.agent ? `${icon("play", "sm")} Runs now with the agent started by <span class="mono">aigov serve --agent</span>` : `${icon("terminal", "sm")} Waits for <span class="mono">./aigov inbox --wait</span> in your agent's terminal`}</span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="usend" disabled>${icon("send", "sm")}Send to coding agent</button>`,
    async onMount(el, close) {
      $("[data-x2]", el).onclick = close;
      let p;
      try { p = await api(sysApi("/update")); } catch (e) { $(".dlg-b", el).innerHTML = `<div class="callout bad">${icon("circle-alert")}<div>${esc(e.message)}</div></div>`; return; }
      const c = p.code || {}, sc = c.scan || {}, lw = p.law || {};
      $(".dlg-h .s", el).textContent = `Since ${p.since ? fmtDate(p.since) : "the start"}${p.baseline && p.baseline.snapshot ? ` (snapshot ${p.baseline.snapshot})` : ""}`;
      if (p.compared === false) { $(".dlg-b", el).innerHTML = `<div class="callout">${icon("info")}<div>No baseline yet, so there is nothing to compare against. Publish the review (<code>aigov publish</code>) to record one; later re-reviews start from it.</div></div>`; return; }
      if (p.nothing) { $(".dlg-b", el).innerHTML = `<div class="callout ok">${icon("circle-check")}<div>Nothing changed since the last review.</div></div>`; return; }
      $(".dlg-b", el).innerHTML = `
        <div class="readonly-note">${icon("eye", "sm")}<span>The agent reads the changed lines and the changed law and updates this review. It never changes the code under review.</span></div>
        <div class="grid-2" style="gap:16px;margin-bottom:14px">
          <div><div class="rail-h">Code</div><div class="small">${c.available ? (c.files.length ? `${plural(c.files.length, "file")} changed (${esc(c.base)} → ${esc(c.head)})` : "No changes") : esc(c.reason || "")}
            ${(c.unmapped || []).length ? `<div class="muted">${plural(c.unmapped.length, "new file")} not covered by the review yet</div>` : ""}
            ${Object.keys(sc.new_tags || {}).length ? `<div style="margin-top:4px">${Object.entries(sc.new_tags).map(([t, w]) => `<span class="tag local" data-tip="${esc(w)}">possible tag: ${esc(t)}</span>`).join(" ")}</div>` : ""}
            ${(sc.red_flags || []).map((f) => `<div style="color:var(--gap)">${icon("triangle-alert", "sm")} ${esc(f.label)} <span class="mono faint">${esc(f.where || "")}</span></div>`).join("")}</div></div>
          <div><div class="rail-h">Law and dates</div><div class="small">${lw.available ? (lw.digest_changed ? `${plural((lw.provisions || []).length, "obligation")}, ${plural((lw.articles || []).length, "article")} and ${plural((lw.laws || []).length, "legal text")} changed` : "Knowledge base unchanged") : esc(lw.reason || "")}
            ${(p.newly_applicable || []).length ? `<div>${plural(p.newly_applicable.length, "obligation")} started to apply</div>` : ""}
            ${(p.decide || []).length ? `<div>${plural(p.decide.length, "article")} need a reviewer decision</div>` : ""}</div></div></div>
        <div class="rail-h">Controls in this re-check</div>
        ${(p.recheck || []).length ? `<div class="list" style="max-height:220px;overflow:auto;margin-bottom:14px">${p.recheck.map((x, i) => `<div class="row" style="--i:${i};grid-template-columns:70px minmax(0,1fr) 110px;cursor:default"><span class="mono small">${esc(x.id)}</span><div class="two"><div class="t">${esc(x.title)}</div><div class="s">${esc(x.why.join("; "))}</div></div>${st(x.status)}</div>`).join("")}</div>`
          : `<div class="small muted" style="margin-bottom:14px">No existing control rests on the changes; the agent looks at the new code and the changed law.</div>`}
        <div class="fld"><label for="up">Look only at these paths <span class="faint">(one per line; the changed files by default)</span></label><textarea id="up" rows="3" class="mono">${esc((p.paths || []).join("\n"))}</textarea></div>
        <div class="fld"><label for="un">Note for the agent <span class="faint">(optional)</span></label><textarea id="un" rows="2" placeholder="e.g. Release 2.3 added the planner service"></textarea></div>
        <div class="fld"><label>Same thing from the terminal</label>${cmdBlock(cmd)}</div>`;
      const b = $("#usend", el); b.disabled = false;
      b.onclick = async () => {
        b.disabled = true;
        try {
          const j = await api(sysApi("/update"), {paths: $("#up", el).value.split("\n").map((x) => x.trim()).filter(Boolean), note: $("#un", el).value.trim()});
          close(); toast(`${j.request.id} sent to the coding agent`); LIVE.watch(true); renderShell();
        } catch (e) { b.disabled = false; toast(e.message); }
      };
    }});
}

// ---------------------------------------------------------------- incidents
PAGES.incidents = {
  title: "Incidents",
  csv() { return [["id", "title", "kinds", "severity", "status", "aware", "rule", "stage", "to", "due", "report status"], ...(S.d.incidents || []).flatMap((i) => (i.obligations.length ? i.obligations : [{}]).map((o) => [i.id, i.title, i.kinds.join(" "), i.severity, i.status, i.aware, o.rule || "", o.stage || "", o.to || "", o.due || "", o.status || ""]))]; },
  render(view, r) {
    renderTopbar([...baseCrumbs(), ["Incidents"]], LIVE.editable() ? `<button class="btn sm primary" id="inew">${icon("plus", "sm")}Log incident</button>` : "");
    const incs = (S.d.incidents || []).slice().sort((a, b) => (a.status === "closed") - (b.status === "closed") || (b.aware || "").localeCompare(a.aware || ""));
    const live = LIVE.editable(), sid = LIVE.cmdSys();
    const show = r.q.all ? incs : incs.filter((i) => i.status !== "closed" || i.id === r.id);
    view.innerHTML = `<div class="page">
      <div class="ph"><div><h1>Incidents</h1><p class="lede">Harmful outputs, data breaches, security and safety incidents after launch, with the reports each law in scope requires, to whom and by when. Clocks start when your organisation became aware.</p></div>
        <div class="actions">${incs.some((i) => i.status === "closed") ? `<a class="btn sm ghost" href="${href("incidents", "", {all: r.q.all ? "" : "1"})}">${r.q.all ? "Hide closed" : "Show closed"}</a>` : ""}</div></div>
      ${live ? "" : `<div class="fld"><label>Log one from the terminal</label>${cmdBlock(`./aigov incident ${sid} --new --title "..." --kind personal-data-breach --aware 2026-12-04T09:30`)}</div>`}
      ${show.length ? show.map((inc, i) => incidentCard(inc, i, live, sid)).join("") : `<div class="card"><div class="empty">${icon("shield-alert")}<div style="font-weight:560;color:var(--text);margin-bottom:6px">No ${incs.length ? "open " : ""}incidents</div><div class="small">When something goes wrong in production, log it here${live ? "" : " or in the terminal"}. AI-Gov works out which regulators must be told and by when.</div></div></div>`}
      <p class="small faint" style="margin-top:28px">Deadlines come from <span class="mono">requirements/incident-reporting.yaml</span> and bind only where the law applies to this system. Items marked “verify” should be checked against the source. Not legal advice.</p></div>`;
    const nb = $("#inew"); if (nb) nb.onclick = () => incidentDialog();
    $$("[data-rep]", view).forEach((b) => b.onclick = () => reportDialog(b.dataset.inc, b.dataset.rep, b.dataset.act));
    $$("[data-close]", view).forEach((b) => b.onclick = () => closeIncidentDialog(b.dataset.close, b.dataset.reopen === "1"));
    if (r.id) { const el = $("#inc-" + r.id, view); if (el) setTimeout(() => el.scrollIntoView({block: "start"}), 30); }
  },
};
function incidentCard(inc, i, live, sid) {
  const obs = inc.obligations || [];
  return `<section class="card pad sec inc-card" id="inc-${esc(inc.id)}" style="--i:${i}">
    <div style="display:flex;gap:12px;align-items:flex-start;margin-bottom:12px">
      <div style="min-width:0;flex:1"><div class="small muted"><span class="mono">${esc(inc.id)}</span> · ${esc(inc.kinds.map((k) => k.replace(/-/g, " ")).join(", "))} · ${esc(inc.severity)}</div>
        <h3 style="margin:4px 0 4px;font-size:16px">${esc(inc.title)}</h3>
        <div class="small muted">Aware ${fmtWhen(inc.aware)}${inc.occurred ? ` · occurred ${fmtWhen(inc.occurred)}` : ""}${(inc.flags || []).length ? ` · ${esc(inc.flags.join(", "))}` : ""}${inc.logged_by ? ` · logged by ${esc(actorLabel(inc.logged_by))}` : ""}</div>
        ${inc.description ? `<p class="small" style="margin:8px 0 0">${esc(inc.description)}</p>` : ""}</div>
      <div style="display:flex;gap:8px;align-items:center">${inc.status === "closed" ? pill(INC_ST, "closed") : inc.overdue ? pill(INC_ST, "overdue") : `<span class="st partial">Open</span>`}
        ${live ? `<button class="btn sm" data-close="${esc(inc.id)}" data-reopen="${inc.status === "closed" ? 1 : 0}">${inc.status === "closed" ? "Reopen" : "Close"}</button>` : ""}</div></div>
    ${obs.length ? `<div class="list">${obs.map((o, j) => `<div class="row" style="--i:${j};grid-template-columns:minmax(0,1fr) 170px 120px ${live ? "190px" : "0"};cursor:default">
        <div class="two"><div class="t">${flag(o.regime)} ${esc(o.stage_title)} <span class="muted" style="font-weight:450">· ${esc(o.title)}</span>${o.verify ? ` <span class="tag local" data-tip="Check the deadline and recipient against the source before relying on it">verify</span>` : ""}${o.applies === "to-confirm" ? ` <span class="tag outline" data-tip="The law applies if a reviewer confirms it (for example your role)">to confirm</span>` : ""}</div>
          <div class="s" style="white-space:normal">To ${esc(o.to)}. ${esc(o.text)}${o.record && (o.record.ref || o.record.note) ? ` <b>${esc([o.record.ref, o.record.note].filter(Boolean).join(" · "))}</b>` : ""}</div></div>
        <span class="small">${o.due ? `${fmtWhen(o.due)}<div class="faint">${["due", "overdue"].includes(o.status) ? esc(countdown(o.due)) : ""}</div>` : `<span class="muted">${o.hours ? "" : "No fixed clock"}</span>`}</span>
        ${pill(INC_ST, o.status)}
        ${live ? `<span style="display:flex;gap:6px;justify-content:flex-end">${["due", "overdue", "no-clock"].includes(o.status) ? `<button class="btn sm" data-inc="${esc(inc.id)}" data-rep="${esc(o.rule + ":" + o.stage)}" data-act="report">Reported</button><button class="btn sm ghost" data-inc="${esc(inc.id)}" data-rep="${esc(o.rule + ":" + o.stage)}" data-act="not-required">Not required</button>` : ""}</span>` : "<span></span>"}</div>`).join("")}</div>`
      : `<div class="callout">${icon("info")}<div>No reporting rule in the knowledge base binds this system for these kinds of incident. Check sector rules and contracts.</div></div>`}
    ${!live && inc.status !== "closed" && obs.some((o) => ["due", "overdue", "no-clock"].includes(o.status)) ? `<div class="fld" style="margin-top:10px"><label>Record a report</label>${cmdBlock(`./aigov incident ${sid} ${inc.id} --reported ${obs.find((o) => ["due", "overdue", "no-clock"].includes(o.status)).rule}:${obs.find((o) => ["due", "overdue", "no-clock"].includes(o.status)).stage} --on DATE --ref "..."`)}</div>` : ""}
    ${(inc.controls || []).length ? `<div class="small" style="margin-top:10px"><span class="muted">Controls involved:</span> <span class="flags">${inc.controls.map((c) => `<a class="tag outline mono" href="${L.ctrl(c)}">${esc(c)}</a>`).join("")}</span>
      <button class="btn sm ghost" data-recheck-inc="${esc(inc.id)}">${icon("refresh-cw", "sm")}Re-check them</button></div>` : ""}
    ${(inc.notes || []).length ? `<div class="small muted" style="margin-top:10px">${inc.notes.map((n) => `<div>${esc(fmtWhen((n.at || "").slice(0, 16)))} · ${esc(actorLabel(n.by || ""))}: ${esc(n.note)}</div>`).join("")}</div>` : ""}
  </section>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-recheck-inc]"); if (!b) return;
  const inc = (S.d.incidents || []).find((i) => i.id === b.dataset.recheckInc); if (!inc) return;
  requestDialog({title: `Re-check the controls behind ${inc.id}`, targets: {controls: inc.controls}, paths: pathsFor(inc.controls),
    context: `<p class="small muted">The incident suggests these controls did not work as assessed. The agent re-checks them against the code and updates the review.</p>`});
});

async function incSave(path, body, msg) {
  const cur = await api(sysApi());
  const j = await api(sysApi(path), Object.assign({etag: cur.etag}, body));
  toast(msg || j.message);
  await refreshCatalog(j.catalog);
  return j;
}
async function incidentDialog() {
  let o = {};
  try { o = (await api(sysApi())).options || {}; } catch (e) { toast(e.message); return; }
  const kinds = o.incident_kinds || {}, flags = o.incident_flags || {};
  const nowLocal = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  const chips = (all, name) => Object.entries(all).map(([k, v]) => `<label class="tchip" data-tip="${esc(v)}"><input type="checkbox" name="${name}" value="${esc(k)}" style="display:none">${esc(k.replace(/-/g, " "))}</label>`).join("");
  dialog({title: "Log an incident", sub: "AI-Gov works out which reports the laws in scope require, and by when", wide: true,
    body: `<div class="fld"><label for="it">What happened</label><input class="input" id="it" placeholder="e.g. The agent emailed one customer's account summary to another customer"></div>
      <div class="fld"><label>Kind <span class="faint">(choose all that fit)</span></label><div class="tchips" id="ik">${chips(kinds, "k")}</div></div>
      <div class="grid-2" style="gap:16px"><div class="fld"><label for="ia">Your organisation became aware</label><input class="input" type="datetime-local" id="ia" value="${nowLocal}"><div class="hint">Reporting clocks start here.</div></div>
        <div class="fld"><label for="io">It occurred <span class="faint">(if known)</span></label><input class="input" type="datetime-local" id="io"></div></div>
      <div class="fld"><label>Facts that change the deadlines</label><div class="tchips" id="if">${chips(flags, "f")}</div></div>
      <div class="grid-2" style="gap:16px"><div class="fld"><label for="is">Severity</label><select class="input" id="is">${(o.incident_severities || ["critical", "high", "medium", "low"]).map((s) => `<option${s === "medium" ? " selected" : ""}>${esc(s)}</option>`).join("")}</select></div>
        <div class="fld"><label for="ic">Controls involved <span class="faint">(comma-separated)</span></label><input class="input mono" id="ic" placeholder="e.g. DAT-02, AGT-02"></div></div>
      <div class="fld"><label for="id">Description <span class="faint">(optional)</span></label><textarea id="id" rows="3"></textarea></div>`,
    foot: `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="isave">${icon("check", "sm")}Log incident</button>`,
    onMount(el, close) {
      $("[data-x2]", el).onclick = close;
      $$(".tchip", el).forEach((c) => c.addEventListener("click", (e) => { e.preventDefault(); const i = $("input", c); i.checked = !i.checked; c.classList.toggle("on", i.checked); }));
      $("#isave", el).onclick = async (ev) => {
        const val = (n) => $$(`input[name=${n}]:checked`, el).map((i) => i.value);
        ev.currentTarget.disabled = true;
        try {
          await incSave("/incidents", {title: $("#it", el).value, kinds: val("k"), flags: val("f"), aware: $("#ia", el).value, occurred: $("#io", el).value,
            severity: $("#is", el).value, controls: $("#ic", el).value.split(",").map((x) => x.trim().toUpperCase()).filter(Boolean), description: $("#id", el).value});
          close();
        } catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
      };
    }});
}
function reportDialog(iid, rule, act) {
  const req = act === "not-required";
  const nowLocal = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  dialog({title: req ? "No report required" : "Report sent", sub: `${iid} · ${rule}`,
    body: req ? `<div class="fld"><label for="rn">Why no report is required</label><textarea id="rn" rows="3" placeholder="e.g. Unlikely to result in a risk: the data was encrypted and the key was not exposed"></textarea><div class="hint">This is the record a regulator would ask for.</div></div>`
      : `<div class="grid-2" style="gap:16px"><div class="fld"><label for="ro">Sent on</label><input class="input" type="datetime-local" id="ro" value="${nowLocal}"></div>
        <div class="fld"><label for="rr">Authority's reference <span class="faint">(optional)</span></label><input class="input" id="rr"></div></div>
        <div class="fld"><label for="rn">Note <span class="faint">(optional)</span></label><textarea id="rn" rows="2"></textarea></div>`,
    foot: `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="rsave">${icon("check", "sm")}Save</button>`,
    onMount(el, close) {
      $("[data-x2]", el).onclick = close;
      $("#rsave", el).onclick = async (ev) => {
        ev.currentTarget.disabled = true;
        try { await incSave(`/incidents/${enc(iid)}`, {action: act, rule, on: req ? "" : $("#ro", el).value, ref: req ? "" : $("#rr", el).value, note: $("#rn", el).value}); close(); }
        catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
      };
    }});
}
function closeIncidentDialog(iid, reopen) {
  dialog({title: reopen ? `Reopen ${iid}` : `Close ${iid}`, sub: reopen ? "" : "Every required report must be recorded as sent or not required first",
    body: `<div class="fld"><label for="cn">${reopen ? "Why" : "Cause and what changed"}</label><textarea id="cn" rows="3"></textarea></div>`,
    foot: `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="csave">${reopen ? "Reopen" : "Close incident"}</button>`,
    onMount(el, close) {
      $("[data-x2]", el).onclick = close;
      $("#csave", el).onclick = async (ev) => {
        ev.currentTarget.disabled = true;
        try { await incSave(`/incidents/${enc(iid)}`, {action: reopen ? "reopen" : "close", note: $("#cn", el).value}); close(); }
        catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
      };
    }});
}
