/* Overview: verdict, release gates, next actions, laws in scope, obligation timeline, open questions. */
PAGES.overview = {
  title: "Overview",
  render(view) {
    const d = S.d, x = S.x, m = d.meta, p = d.profile || {};
    renderTopbar([...baseCrumbs().slice(0, -1), [esc(m.system)]]);
    const v = VERDICT[m.verdict] || VERDICT.explorer;
    const open = d.findings.filter((f) => fStatus(f) === "open").sort((a, b) => SEVS.indexOf(a.severity) - SEVS.indexOf(b.severity));
    view.innerHTML = `<div class="page">
      <div class="hero">
        <div>
          <div class="ph" style="margin:0"><div>
            <div class="kicker">${icon("bot", "sm")}AI system review${m.review_type ? ` · ${esc(m.review_type)}` : ""}</div>
            <h1>${esc(m.system)}</h1>
            <p class="lede">${esc(p.intended_purpose || "")}</p>
          </div></div>
          <div class="meta">
            <span>${icon("calendar", "sm")}${fmtDate(m.review_date)}</span>
            ${m.target ? `<span>${icon("folder-open", "sm")}<code>${esc(m.target)}</code></span>` : ""}
            ${m.commit ? `<span>${icon("git-commit-horizontal", "sm")}<code>${esc(m.commit)}</code></span>` : ""}
            ${m.reviewer ? `<span>${icon("user", "sm")}${esc(m.reviewer)}</span>` : ""}
          </div>
        </div>
        <div style="text-align:right">${verdictPill(m.verdict)}<div class="small muted" style="margin-top:8px;max-width:240px">${esc(v.say)}</div></div>
      </div>

      ${m.summary ? `<div class="prose" style="margin-bottom:32px"><p>${esc(m.summary)}</p></div>` : ""}

      ${sinceSection()}
      ${questionCount() ? `<a class="callout qcall" href="${href("questions")}">${icon("message-circle")}<div><b>${plural(questionCount(), "question")} need an answer from your team.</b> Facts that are not in the code: ownership, open questions, the risk profile, controls to confirm and article decisions. <span class="muted">Or run <span class="mono">./aigov ask ${esc(LIVE.cmdSys())}</span>.</span></div>${icon("chevron-right", "go")}</a>` : ""}
      ${(m.legal || []).length ? `<section class="sec"><div class="sec-h"><h2>Can it lawfully operate?</h2><span class="sub">One answer per jurisdiction, from binding law only. Analysis for legal sign-off, not legal advice.</span></div>
        <div class="list">${m.legal.map((j, i) => `<div class="row" style="--i:${i};grid-template-columns:minmax(160px,220px) minmax(0,1fr) auto;cursor:default;align-items:start">
          <div class="two"><div style="font-weight:560">${flag(j.laws[0])} ${esc(j.name)}</div><div class="s">${j.laws.map((l) => `<a href="${L.reg(l)}">${esc(rShort(l))}</a>`).join(" · ")}</div></div>
          <div class="small" style="white-space:normal">${j.reasons.map((r) => `<div>${esc(r)}</div>`).join("")}
            ${[...j.blocking, ...j.unconfirmed].length ? `<div class="flags" style="margin-top:6px;flex-wrap:wrap">${[...new Set([...j.blocking, ...j.unconfirmed])].slice(0, 12).map((pid) => { const pp = S.x.prov[pid], aa = S.x.art[pid];
              if (aa) return `<a class="tag outline" href="${L.art(pid)}" data-tip="${esc(aa.inst)}: ${esc(aa.title || aa.ref)} (${esc((ASTATE[aa.state] || [aa.state])[0])})">${j.laws.length > 1 ? esc(rShort(aa.regime)) + " " : ""}${esc(aa.ref)}</a>`;
              return pp ? `<a class="tag outline" href="${L.prov(pid)}" data-tip="${esc(pp.instrument)}: ${esc(pp.title)}">${j.laws.length > 1 ? esc(rShort(pp.regime)) + " " : ""}${esc(pp.ref)}</a>` : ""; }).join("")}${j.blocking.length + j.unconfirmed.length > 12 ? `<a class="tag outline" href="${href("obligations", "", {status: "open"})}">+ more</a>` : ""}</div>` : ""}
            ${j.due.length ? `<div class="faint" style="margin-top:4px">Due: ${j.due.slice(0, 6).map((x) => S.x.prov[x.provision] ? `${esc(S.x.prov[x.provision].ref)} (${fmtDate(x.applies_from)})` : "").filter(Boolean).join(", ")}</div>` : ""}
            ${j.articles && j.articles.total ? `<div style="margin-top:6px"><a class="small" href="${href("laws", "", {state: j.articles.needs_decision ? "needs-decision" : "live"})}">${icon("book-open", "sm")} ${j.articles.total} articles of the full legal text: ${j.articles.applies} apply now${j.articles.needs_decision ? `, ${j.articles.needs_decision} need a decision` : ""}${j.articles.gap ? `, ${j.articles.gap} with gaps` : ""}</a></div>` : ""}</div>
          <div>${verdictPill(LEGAL[j.verdict])}</div></div>`).join("")}</div></section>` : ""}

      <section class="sec"><div class="sec-h"><h2>Release gates</h2><span class="sub">What stands between this system and production</span></div>
        <div class="gates">${gates().map((g, i) => `<a class="gate ${g.tone}" style="--i:${i}" href="${g.href}">
          <div class="line"><i></i></div><div class="dot">${icon(g.icon)}</div><h4>${g.title}</h4><p>${g.text}</p></a>`).join("")}</div>
      </section>

      <div class="grid-2 sec">
        <section><div class="sec-h"><h2>Next actions</h2><span class="sub">${plural(open.length, "open finding")}</span><a class="more" href="${href("findings")}">All findings ${icon("arrow-right", "sm")}</a></div>
          ${open.length ? open.slice(0, 7).map((f, i) => `<a class="action" style="--i:${i}" href="${L.find(f.id)}">
            ${sev(f.severity)}
            <div style="min-width:0"><div class="t">${esc(f.title)}</div>
              <div class="s"><span class="mono">${f.id}</span>${f.due ? `<span>${icon("clock", "sm")} ${esc(f.due)}</span>` : ""}${f.effort ? `<span>Effort ${esc(f.effort)}</span>` : ""}<span class="flags">${(f.regimes || []).slice(0, 5).map((r) => flag(r)).join("")}</span></div></div>
            ${f.owner ? `<span style="display:flex;align-items:center;gap:6px" class="small muted">${avatar(f.owner)}${esc(f.owner)}</span>` : ""}</a>`).join("")
            : `<div class="callout ok">${icon("circle-check")}No open findings.</div>`}
        </section>
        <section><div class="sec-h"><h2>Laws in scope</h2><a class="more" href="${href("obligations")}">Obligations ${icon("arrow-right", "sm")}</a></div>
          ${lawRows(d.regimes.filter((r) => r.type !== "framework"))}
          ${d.regimes.some((r) => r.type === "framework") ? `<div class="sec-h" style="margin-top:22px"><h2 style="font-size:13.5px">Frameworks (opt-in)</h2><span class="sub">Not law; do not affect the verdict</span></div>
          ${lawRows(d.regimes.filter((r) => r.type === "framework"))}` : ""}
        </section>
      </div>

      <section class="sec"><div class="sec-h"><h2>Obligation timeline</h2><span class="sub">When applicable and upcoming obligations take effect</span></div>
        <div class="card pad">${timeline()}</div></section>

      ${(d.open_questions || []).length ? `<section class="sec"><div class="sec-h"><h2>Open questions</h2><span class="sub">Answers could change the assessment</span></div>
        <div class="list">${d.open_questions.map((q, i) => `<div class="row" style="--i:${i};grid-template-columns:48px minmax(0,1fr) auto;cursor:default">
          <span class="id">${esc(q.id || "")}</span><div class="two"><div style="font-weight:520">${esc(q.question)}</div>${q.impact ? `<div class="s" style="white-space:normal">${esc(q.impact)}</div>` : ""}${q.answer ? `<div class="s qans">${icon("check", "sm")}<span><b>Answered</b> by ${esc(actorLabel(q.answered_by || ""))}${q.answered_at ? `, ${esc(fmtDate(q.answered_at))}` : ""}: ${esc(q.answer)}</span></div>` : ""}</div>
          <span class="flags">${(q.affects || []).map((a) => x.ctrl[a] ? `<a class="tag outline mono" href="${L.ctrl(a)}">${esc(a)}</a>` : x.prov[a] ? `<a class="tag outline" href="${L.prov(a)}">${esc(x.prov[a].ref)}</a>` : `<span class="tag outline">${esc(a)}</span>`).join("")}</span></div>`).join("")}</div></section>` : ""}

      <p class="small faint" style="margin-top:40px">${esc(m.disclaimer || "")}</p>
    </div>`;
  },
};

function lawRows(regs) {
  const x = S.x;
  return regs.map((r) => {
    const cls = x.cls[r.id];
    const gaps = (r.status_counts.gap || 0) + (r.status_counts.partial || 0);
    return `<a class="law" href="${L.reg(r.id)}">${flag(r.id, true)}
      <div style="min-width:0"><div class="t">${esc(rShort(r.id))}</div><div class="s">${cls ? esc(cls.result) : `${r.applicable} applicable${r.upcoming ? ` · ${r.upcoming} upcoming` : ""}`}</div></div>
      <div><div class="c">${gaps ? `<span style="color:var(--gap);font-weight:560">${gaps} open</span>` : "No gaps"}</div>${statusBar(r.status_counts)}</div></a>`;
  }).join("");
}

function gates() {
  const d = S.d, c = d.counts;
  const ps = d.prohibited_screen || [];
  const fail = ps.find((s) => s.result === "fail"), unc = ps.find((s) => s.result === "uncertain");
  const g1 = fail ? {tone: "bad", icon: "x", text: `Failed under ${rShort(fail.jurisdiction)}`, href: L.reg(fail.jurisdiction)}
    : unc ? {tone: "warn", icon: "circle-alert", text: `Uncertain under ${rShort(unc.jurisdiction)}`, href: L.reg(unc.jurisdiction)}
    : ps.length ? {tone: "ok", icon: "check", text: "No prohibited practice found", href: href("obligations")} : {tone: "warn", icon: "circle-dashed", text: "Not screened yet", href: href("obligations")};
  const cls = d.classification || [];
  const order = ["prohibited", "high", "uncertain", "limited", "minimal", "not-in-scope"];
  const top = cls.slice().sort((a, b) => order.indexOf(a.level) - order.indexOf(b.level))[0];
  const g2 = top ? {tone: top.level === "uncertain" ? "warn" : "ok", icon: top.level === "uncertain" ? "circle-alert" : "check",
    text: `${top.level === "high" ? "High-risk" : (top.level || "").replace(/^./, (m) => m.toUpperCase())} under ${rShort(top.jurisdiction)}`, href: L.reg(top.jurisdiction)}
    : {tone: "warn", icon: "circle-dashed", text: "No classification recorded", href: href("obligations")};
  const mg = c.mandatory_gaps || 0;
  const lawsWithGaps = uniq(d.provisions.filter((p) => p.mandatory && ["applicable", "upcoming"].includes(p.applicability) && ["gap", "partial"].includes(p.status)).map((p) => p.regime)).length;
  const g3 = mg ? {tone: "bad", icon: "x", text: `${plural(mg, "mandatory obligation")} with gaps across ${plural(lawsWithGaps, "law")}`, href: href("obligations", "", {status: "open"})}
    : {tone: "ok", icon: "check", text: "No gaps in mandatory obligations", href: href("obligations")};
  const open = d.findings.filter((f) => fStatus(f) === "open");
  const hi = open.filter((f) => ["blocker", "high"].includes(f.severity)).length;
  const g4 = hi ? {tone: "bad", icon: "x", text: `${hi} blocking or high-severity of ${open.length} open`, href: href("findings")}
    : open.length ? {tone: "warn", icon: "circle-alert", text: `${plural(open.length, "condition")} to track`, href: href("findings")}
    : {tone: "ok", icon: "check", text: "All findings resolved", href: href("findings")};
  const g5 = {tone: "wait", icon: "user", text: "Legal and compliance review of this assessment", href: href("sources")};
  return [Object.assign({title: "Prohibited practices"}, g1), Object.assign({title: "Risk classification"}, g2),
    Object.assign({title: "Mandatory obligations"}, g3), Object.assign({title: "Findings"}, g4), Object.assign({title: "Human sign-off"}, g5)];
}

function timeline() {
  const d = S.d, today = d.meta.as_of || d.meta.review_date;
  const ps = d.provisions.filter((p) => ["applicable", "upcoming"].includes(p.applicability) && p.applies_from);
  const byDate = {};
  ps.forEach((p) => { (byDate[p.applies_from] = byDate[p.applies_from] || []).push(p); });
  const minShow = new Date(new Date(today) - 400 * 864e5).toISOString().slice(0, 10);
  const dates = Object.keys(byDate).filter((k) => k >= minShow).sort();
  if (!dates.length) return `<div class="empty">No dated obligations in scope.</div>`;
  const t0 = new Date(Math.min(new Date(dates[0]), new Date(today)) - 120 * 864e5), t1 = new Date(Math.max(new Date(dates[dates.length - 1]), new Date(today)) + 150 * 864e5);
  const pct = (s) => ((new Date(s) - t0) / (t1 - t0)) * 100;
  const ticks = []; for (let y = t0.getFullYear() + 1; y <= t1.getFullYear(); y++) ticks.push(y);
  let lastPct = -100, alt = false;
  const marks = dates.map((k, i) => {
    const list = byDate[k], p = pct(k);
    alt = p - lastPct < 14 ? !alt : false; lastPct = p;
    const laws = uniq(list.map((q) => rShort(q.regime))).slice(0, 2).join(", ");
    return `<a class="tl-m${k <= today ? " past" : ""}${alt ? " alt" : ""}" style="left:${p}%;--i:${i}" href="${href("obligations", "", {from: k})}" data-tip="${esc(list.slice(0, 6).map((q) => `${rShort(q.regime)} ${q.ref}`).join(" · "))}${list.length > 6 ? " …" : ""}">
      <span class="lab">${fmtDate(k)}<small>${plural(list.length, "obligation")} · ${esc(laws)}</small></span><span class="pin"></span></a>`;
  }).join("");
  return `<div class="timeline"><div class="tl-axis"></div>
    ${ticks.map((y) => `<span class="tl-tick" style="left:${pct(y + "-01-01")}%">${y}</span>`).join("")}
    <div class="tl-today" style="left:${pct(today)}%"><span>${d.meta.as_of ? "Today" : "Review date"}</span></div>${marks}</div>`;
}
