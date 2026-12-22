/* Questions: what AI-Gov needs a person to tell it (owner, open questions, unknowns, risk profile, controls to confirm,
   article decisions). Served by `aigov serve`, answers are written to the review and logged; opened from a file,
   each question shows the `aigov ask` command instead. The same questions come from `./aigov ask <system>`. */
const QGROUPS = [["owner", "Ownership", "user"], ["open", "Open questions", "message-circle"], ["unknown", "Unknown facts", "circle-dashed"],
  ["tag", "Risk profile", "sliders-horizontal"], ["control", "Controls to confirm", "shield-check"], ["article", "Article decisions", "book-open"]];
const QSKIP = new Set(); // skipped in this browser session
const questionCount = () => ((S.d && S.d.questions) || []).length;

function askCommand(q, choice, text) {
  const parts = ["./aigov ask", LIVE.cmdSys(), "--id", qarg(q.id)];
  if (choice) parts.push("--choice", choice);
  if (text || q.text === "required") parts.push("--answer", qarg(text || "..."));
  return parts.join(" ");
}

function qLinks(q) {
  const x = S.x, out = [];
  if (q.group === "control" && x.ctrl[q.ref]) out.push(`<a class="tag outline mono" href="${L.ctrl(q.ref)}">${esc(q.ref)}</a>`);
  if (q.group === "article") out.push(`<a class="tag outline mono" href="${L.art(q.ref)}">${esc(q.ref)}</a>`);
  (q.affects || []).forEach((a) => out.push(a.includes("#") ? `<a class="tag outline mono" href="${L.art(a)}">${esc(a)}</a>`
    : x.prov[a] ? `<a class="tag outline" href="${L.prov(a)}">${esc(x.prov[a].ref)}</a>` : x.ctrl[a] ? `<a class="tag outline mono" href="${L.ctrl(a)}">${esc(a)}</a>` : `<span class="tag outline">${esc(a)}</span>`));
  if (q.tag) out.push(`<span class="tag outline mono">${esc(q.tag)}</span>`);
  return out.join("");
}

function qCard(q, i, live) {
  const choices = (q.choices || []).map((c) => `<button class="tchip" data-choice="${esc(c.value)}">${esc(c.label)}</button>`).join("");
  return `<div class="card qcard" data-q="${esc(q.id)}" style="--i:${i}">
    <div class="qh"><span class="mono small faint">${esc(q.id)}</span><span class="flags">${qLinks(q)}</span></div>
    <div class="qp">${esc(q.prompt)}</div>
    ${q.why ? `<div class="qw small muted">${esc(q.why)}</div>` : ""}
    ${choices ? `<div class="tchips qc">${choices}</div>` : ""}
    ${q.text !== "none" ? `<div class="fld"><label>${esc(q.text_label || "Answer")}${q.text === "optional" ? ` <span class="faint">(optional)</span>` : ""}</label>
      <textarea rows="2" data-text placeholder="${q.group === "control" ? "e.g. Managers complete a 20-minute briefing, recorded in the LMS" : ""}"></textarea></div>` : ""}
    <div class="qf">${live ? `<button class="btn primary sm" data-save disabled>${icon("check", "sm")}Save answer</button><button class="btn sm ghost" data-skip>Skip for now</button>`
      : `<div class="grow" data-cmd>${cmdBlock(askCommand(q))}</div>`}</div></div>`;
}

PAGES.questions = {
  title: "Questions",
  async render(view, r) {
    renderTopbar([...baseCrumbs(), ["Questions"]]);
    const live = LIVE.editable();
    let qs = S.d.questions || [], answers = (S.d.answers || []).slice().reverse();
    if (live) {
      view.innerHTML = `<div class="page"><div class="empty">${icon("loader-circle", "spin")}<div>Loading questions…</div></div></div>`;
      try { const j = await api(sysApi("/questions")); qs = j.questions; answers = j.answers; } catch (e) { toast(e.message); }
    }
    qs = qs.filter((q) => !QSKIP.has(q.id));
    const counts = {}; qs.forEach((q) => counts[q.group] = (counts[q.group] || 0) + 1);
    const groups = QGROUPS.filter(([g]) => counts[g]);
    const sel = (r.q && r.q.group && counts[r.q.group]) ? r.q.group : (groups[0] || [""])[0];
    const shown = qs.filter((q) => q.group === sel);
    const limit = 40;
    view.innerHTML = `<div class="page questions">
      <div class="ph"><div><h1>Questions</h1><p class="lede">What the review still needs a person to tell it: facts that are not in the code. ${live
        ? `Answers are written to <span class="mono">reviews/${esc(LIVE.slug())}/assessment.json</span>, logged in the change history and the review is rebuilt.`
        : "Read-only here: answer with the command under each question, or run it all in the terminal."}</p></div>
        <div class="actions">${QSKIP.size ? `<button class="btn" id="qunskip">${icon("undo-2", "sm")}Show ${plural(QSKIP.size, "skipped question")}</button>` : ""}</div></div>
      ${live ? "" : `<div class="callout" style="margin-bottom:20px">${icon("terminal")}<div><b>Answer them all in the terminal.</b> AI-Gov asks one at a time and records each answer.${cmdBlock(`./aigov ask ${LIVE.cmdSys()}`)}</div></div>`}
      ${qs.length ? `<div class="qtabs">${groups.map(([g, lbl, ic]) => `<a class="qtab${g === sel ? " on" : ""}" href="${href("questions", "", {group: g})}">${icon(ic, "sm")}${esc(lbl)}<span class="count">${counts[g]}</span></a>`).join("")}</div>
        ${sel === "tag" && live && shown.length > 1 ? `<div class="small muted qbulk">Most of these will be "No" for a typical system. <button class="btn sm" id="qno">Answer No to all ${shown.length}</button></div>` : ""}
        <div class="qlist">${shown.slice(0, limit).map((q, i) => qCard(q, i, live)).join("")}</div>
        ${shown.length > limit ? `<div class="small muted" style="margin:12px 0">${shown.length - limit} more in this group appear as you answer. In the terminal: <span class="mono">./aigov ask ${esc(LIVE.cmdSys())} --only ${esc(sel)}</span></div>` : ""}`
      : `<div class="card"><div class="empty">${icon("circle-check")}<div><b>No open questions.</b> Everything AI-Gov needs from a person has been answered.</div></div></div>`}
      ${answers.length ? `<section class="sec"><div class="sec-h"><h2>Answered</h2><span class="sub">${plural(answers.length, "answer")}</span></div>
        <div class="list">${answers.slice(0, 30).map((a, i) => `<div class="row" style="--i:${i};grid-template-columns:minmax(0,1fr) auto;cursor:default"><div class="two">
          <div class="t">${esc(a.question || a.id)}</div><div class="s">${a.choice ? `<b>${esc(a.choice)}</b>${a.answer ? " · " : ""}` : ""}${esc(a.answer || "")}</div></div>
          <span class="small muted">${esc(actorLabel(a.by))} · ${esc(ago(a.at))}</span></div>`).join("")}</div></section>` : ""}
    </div>`;
    const un = $("#qunskip"); if (un) un.onclick = () => { QSKIP.clear(); this.render(view, r); };
    $$(".qcard", view).forEach((card) => {
      const q = shown.find((x) => x.id === card.dataset.q);
      let choice = null;
      const ta = $("[data-text]", card), save = $("[data-save]", card);
      const ok = () => (!(q.choices || []).length || choice) && (q.text !== "required" || (ta && ta.value.trim()));
      const sync = () => {
        if (save) save.disabled = !ok();
        const c = $("[data-cmd]", card); if (c) c.innerHTML = cmdBlock(askCommand(q, choice, ta ? ta.value.trim() : ""));
        LIVE.dirty = true;
      };
      $$("[data-choice]", card).forEach((b) => b.onclick = () => { choice = b.dataset.choice; $$("[data-choice]", card).forEach((x) => x.classList.toggle("on", x === b)); sync(); });
      if (ta) ta.addEventListener("input", sync);
      const sk = $("[data-skip]", card); if (sk) sk.onclick = () => { QSKIP.add(q.id); LIVE.dirty = false; this.render(view, r); };
      if (save) save.onclick = async () => {
        save.disabled = true;
        try {
          const j = await api(sysApi("/answers"), {id: q.id, choice, text: ta ? ta.value.trim() : ""});
          LIVE.dirty = false;
          toast(j.answered[0].message.slice(0, 120));
          (j.requests || []).forEach((rq) => toast(`${rq.id}: the agent will assess ${(rq.targets.controls || []).join(", ")}`));
          card.classList.add("done");
          setTimeout(() => this.render(view, r), 220);
        } catch (e) { save.disabled = false; toast(e.message); }
      };
    });
    const no = $("#qno");
    if (no) no.onclick = () => dialog({title: `Answer No to ${plural(shown.length, "question")}`, sub: "Each becomes a recorded answer; a tag is never added by this",
      body: `<div class="small">${shown.map((q) => `<div style="padding:3px 0">${esc(q.prompt)}</div>`).join("")}</div>`,
      foot: `<span class="grow"></span><button class="btn" data-x2>Cancel</button><button class="btn primary" id="qnogo">${icon("check", "sm")}Answer No to all</button>`,
      wide: true, onMount(el, close) {
        $("[data-x2]", el).onclick = close;
        $("#qnogo", el).onclick = async (ev) => {
          ev.currentTarget.disabled = true;
          try { const j = await api(sysApi("/answers"), {answers: shown.map((q) => ({id: q.id, choice: "no"}))}); close(); toast(`${j.answered.length} answers saved`); PAGES.questions.render(view, r); }
          catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
        };
      }});
  },
};
