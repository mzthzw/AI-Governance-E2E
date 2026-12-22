/* Shell: sidebar, top bar, command palette, export menu, theme, router dispatch. */
const PAGES = {}; // name -> {title, render(view) }
const LOGO = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4.5 6v5.5c0 4.4 3.1 8.2 7.5 9.5 4.4-1.3 7.5-5.1 7.5-9.5V6z"/><path d="m8.8 12.2 2.2 2.2 4.4-4.6"/></svg>`;

function navItems() {
  const x = S.x, d = S.d;
  if (x.explorer) return [
    ["Library", [["obligations", "Obligations", "scale", d.provisions.length], ["controls", "Controls", "shield-check", d.controls.length], ["map", "Traceability map", "network"], ["coverage", "Coverage", "grid-3x3"]]],
  ];
  const openF = d.findings.filter((f) => fStatus(f) === "open");
  const blockers = openF.filter((f) => ["blocker", "high"].includes(f.severity)).length;
  return [
    ["Review", [["overview", "Overview", "house"], ["findings", "Findings", "flag", openF.length, blockers > 0],
      ["obligations", "Obligations", "scale", d.counts.mandatory_gaps, false, "mandatory obligations with gaps"],
      ...((d.articles || []).length ? [["laws", "Law text", "book-open", d.counts.articles_needing_decision || null, (d.counts.articles_needing_decision || 0) > 0, "articles need a reviewer decision"]] : []), ["controls", "Controls", "shield-check", d.controls.filter((c) => c.status === "gap").length, false, "controls with gaps"]]],
    ["Maps", [["system", "System map", "boxes"], ["map", "Traceability map", "network"], ["coverage", "Coverage matrix", "grid-3x3"]]],
    ["Records", [["tests", "Test runs", "flask-conical", (d.test_runs || []).length || null, (d.test_runs || []).some((t) => t.outcome === "fail") && testWarnings().length > 0, "test runs"],
      ["incidents", "Incidents", "shield-alert", openIncidents().length || null, openIncidents().some((i) => i.overdue), "open incidents"],
      ["evidence", "Evidence", "file-search"], ["sources", "Sources and currency", "library"]]],
    ["Manage", [...(d.since ? [["changes", "Since last review", "history", attention().overdue + attention().soon || null, attention().overdue > 0, "items due or overdue"]] : []),
      ["questions", "Questions", "message-circle", questionCount() || null, questionCount() > 0, "questions waiting for an answer"],
      ...(LIVE.slug() || S.d.activity ? [["activity", "Activity", "activity", openReqs(), false, "requests waiting for the agent"]] : []), ["settings", "Settings", "sliders-horizontal"]]],
  ];
}

function renderShell() {
  const d = S.d, page = S.route.page;
  const v = VERDICT[d.meta.verdict] || VERDICT.explorer;
  const multi = S.multi;
  const nav = navItems().map(([h, items]) => `<div class="nav-h">${h}</div><nav class="nav">${items.map(([p, label, ic, n, alert, tipText]) =>
    `<a href="${href(p)}" id="nav-${p}" class="${page === p ? "on" : ""}">${icon(ic)}<span>${label}</span>${n != null ? `<span ${!n && p === "activity" ? 'style="display:none"' : ""} class="count${alert ? " alert" : ""}" ${tipText ? `data-tip="${n} ${tipText}"` : ""}>${n}</span>` : ""}</a>`).join("")}</nav>`).join("");
  $("#side").innerHTML = `
    <div class="brand"><span class="brand-mark">${LOGO}</span><span class="brand-name">AI-Gov</span><span class="brand-sub">Governance</span></div>
    <button class="switcher" id="sw" ${multi ? "" : "disabled style='cursor:default'"} data-align="left">
      <span class="vdot ${v.tone}"></span>
      <span class="sw-txt"><div class="sw-name">${esc(d.meta.system)}</div><div class="sw-sub">${S.x.explorer ? `Library · ${d.provisions.length} provisions` : `${v.label} · ${LIVE.snapshot() ? "snapshot " + fmtDate(d.meta.review_date) : LIVE.entry().kind === "working" ? "working copy" : fmtDate(d.meta.review_date)}`}</div></span>
      ${multi ? icon("chevrons-up-down", "sm") : ""}
    </button>
    ${nav}
    <div class="side-foot"><nav class="nav">
      ${multi ? `<a href="#/">${icon("layers")}<span>All systems</span></a>` : ""}
      ${multi && !S.x.explorer && (S.mode === "server" || S.catalog.some((r) => r.rid === "kb")) ? `<a href="#/kb/obligations">${icon("library")}<span>Knowledge base</span></a>` : ""}
      <a href="javascript:void 0" id="theme">${icon(document.documentElement.dataset.theme === "dark" ? "sun" : "moon")}<span>${document.documentElement.dataset.theme === "dark" ? "Light" : "Dark"} theme</span></a>
    </nav></div>`;
  $("#theme").onclick = toggleTheme;
  if (multi) $("#sw").onclick = (e) => switcher(e.currentTarget);
}

function renderTopbar(crumbs, actions = "") {
  $("#crumbs").innerHTML = crumbs.map((c, i) => i === crumbs.length - 1 ? `<span class="cur">${c[0]}</span>` : `<a href="${c[1]}">${c[0]}</a><span class="sep">/</span>`).join("");
  $("#top-actions").innerHTML = actions + (S.d ? `<button class="btn sm" id="exp">${icon("download", "sm")}Export</button>` : "");
  const ex = $("#exp"); if (ex) ex.onclick = () => exportMenu(ex);
}

function exportMenu(anchor) {
  const e = S.cache[S.rid].entry, f = e.files || {};
  const link = (k) => f[k] ? (S.mode === "server" ? "/f/" + f[k].split("/").map(enc).join("/") : f[k]) : null;
  const xl = link("xlsx"), js = link("json");
  popover(anchor, `
    ${xl ? `<a href="${xl}" download>${icon("grid-3x3")}<span><div>Workbook</div><div class="s">Excel, all registers and matrices</div></span></a>` : ""}
    <button class="mi" data-act="json">${icon("file-code")}<span><div>Review data</div><div class="s">Traceability dataset (JSON)</div></span></button>
    ${PAGES[S.route.page]?.csv ? `<button class="mi" data-act="csv">${icon("list")}<span><div>This view as CSV</div><div class="s">Rows currently shown</div></span></button>` : ""}
    ${!S.x.explorer ? `<button class="mi" data-act="dec">${icon("square-pen")}<span><div>Reviewer decisions</div><div class="s">Status changes and notes made here</div></span></button>` : ""}
    <hr><button class="mi" data-act="print">${icon("printer")}<span>Print this page</span></button>`, (p, close) => {
    p.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-act]"); if (!b) return; close();
      const slug = (S.d.meta.system || "review").toLowerCase().replace(/[^a-z0-9]+/g, "-");
      if (b.dataset.act === "json") { if (js && S.mode === "server") location.href = js; else download(slug + ".data.json", JSON.stringify(S.d, null, 2)); }
      if (b.dataset.act === "csv") download(`${slug}-${S.route.page}.csv`, csv(PAGES[S.route.page].csv()), "text/csv");
      if (b.dataset.act === "dec") download(`${slug}-decisions.json`, JSON.stringify(Object.assign({system: S.d.meta.system, review_date: S.d.meta.review_date}, LS.get()), null, 2));
      if (b.dataset.act === "print") window.print();
    });
  });
}

function switcher(anchor) {
  const items = latestPerSystem().map((r) => { const v = VERDICT[r.meta.verdict] || VERDICT.explorer;
    return `<a href="#/${enc(r.rid)}/overview"><span class="vdot ${v.tone}"></span><span style="min-width:0"><div>${esc(r.meta.system)}</div><div class="s">${v.label} · ${fmtDate(r.meta.review_date)}</div></span></a>`; }).join("");
  popover(anchor, `${items}<hr><a href="#/">${icon("layers")}<span>All systems</span></a>${S.mode === "server" || S.catalog.some((r) => r.rid === "kb") ? `<a href="#/kb/obligations">${icon("library")}<span>Knowledge base</span></a>` : ""}`).style.width = anchor.offsetWidth + "px";
}

function openReqs() {
  const a = LIVE.editable() && LIVE.act ? LIVE.act : S.d.activity;
  return a ? (a.requests || []).filter((r) => ["pending", "in-progress"].includes(r.status)).length : 0;
}
const sysKey = (r) => r.system || r.meta.system;
function latestPerSystem() {
  const by = {};
  S.catalog.filter((r) => r.rid !== "kb").forEach((r) => { const k = sysKey(r), cur = by[k];
    if (!cur || (r.kind === "working" && cur.kind !== "working") || (r.kind === cur.kind && (r.meta.review_date || "") > (cur.meta.review_date || ""))) by[k] = r; });
  return Object.values(by);
}

function toggleTheme() {
  const dark = document.documentElement.dataset.theme !== "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  localStorage.setItem("aigov:theme", dark ? "dark" : "light");
  renderShell();
}

// ---------- command palette
function searchIndex() {
  const d = S.d, x = S.x, out = [];
  if (!x.explorer) {
    [["overview", "Overview", "house"], ["findings", "Findings", "flag"], ["system", "System map", "boxes"], ["tests", "Test runs", "flask-conical"], ["incidents", "Incidents", "shield-alert"], ["changes", "Since last review", "history"], ["evidence", "Evidence", "file-search"], ["sources", "Sources and currency", "library"], ["activity", "Activity", "activity"], ["settings", "Settings", "sliders-horizontal"]]
      .forEach(([p, t, i]) => out.push({g: "Pages", t, s: "", i, h: href(p)}));
  }
  [["obligations", "Obligations", "scale"], ["controls", "Controls", "shield-check"], ["map", "Traceability map", "network"], ["coverage", "Coverage matrix", "grid-3x3"]]
    .forEach(([p, t, i]) => out.push({g: "Pages", t, s: "", i, h: href(p)}));
  d.findings.forEach((f) => out.push({g: "Findings", t: f.title, s: f.id, i: "flag", h: L.find(f.id), k: f.id}));
  d.regimes.forEach((r) => out.push({g: "Laws", t: rShort(r.id), s: r.name, lead: flag(r.id), h: L.reg(r.id)}));
  d.provisions.forEach((p) => out.push({g: "Obligations", t: `${p.ref} · ${p.title}`, s: rShort(p.regime), i: "scale", h: L.prov(p.id), k: p.id}));
  d.controls.forEach((c) => out.push({g: "Controls", t: c.title, s: c.id, i: "shield-check", h: L.ctrl(c.id), k: c.id}));
  (d.test_runs || []).forEach((t) => out.push({g: "Test runs", t: t.name, s: t.id, i: "flask-conical", h: href("tests", t.id), k: t.tool}));
  d.components.forEach((c) => out.push({g: "Components", t: c.name, s: c.kind, i: KIND_ICON[c.kind] || "boxes", h: L.comp(c.id), k: c.location}));
  return out;
}
function openPalette() {
  if ($(".scrim")) return;
  const idx = S.d ? searchIndex() : latestPerSystem().map((r) => ({g: "AI systems", t: r.meta.system, s: `${(VERDICT[r.meta.verdict] || {}).label || ""} · ${fmtDate(r.meta.review_date)}`, i: "bot", h: `#/${enc(r.rid)}/overview`}));
  const sc = document.createElement("div"); sc.className = "scrim";
  sc.innerHTML = `<div class="palette" role="dialog" aria-label="Search"><div class="pin">${icon("search")}<input placeholder="Search findings, obligations, controls, components…" autofocus><span class="kbd">esc</span></div><div class="res"></div>
    <div class="foot"><span><span class="kbd">↑</span> <span class="kbd">↓</span> navigate</span><span><span class="kbd">↵</span> open</span></div></div>`;
  document.body.appendChild(sc);
  const inp = $("input", sc), res = $(".res", sc);
  let hits = [], cur = 0;
  const draw = () => {
    const qs = inp.value.toLowerCase().split(/\s+/).filter(Boolean);
    hits = idx.filter((it) => { const hay = `${it.t} ${it.s} ${it.k || ""} ${it.g}`.toLowerCase(); return qs.every((q) => hay.includes(q)); });
    if (!qs.length && S.d) hits = hits.filter((h) => h.g === "Pages" || h.g === "Findings" || h.g === "Laws");
    hits = hits.slice(0, 60); cur = Math.min(cur, Math.max(0, hits.length - 1));
    let g = "", html = "";
    hits.forEach((h, i) => { if (h.g !== g) { g = h.g; html += `<div class="grp">${g}</div>`; }
      html += `<div class="it${i === cur ? " on" : ""}" data-i="${i}">${h.lead || icon(h.i)}<span class="t">${esc(h.t)}</span><span class="s">${esc(h.s)}</span></div>`; });
    res.innerHTML = html || `<div class="empty">No matches</div>`;
    const on = $(".it.on", res); if (on) on.scrollIntoView({block: "nearest"});
  };
  const close = () => sc.remove();
  const pick = (i) => { const h = hits[i]; if (h) { close(); go(h.h); } };
  inp.addEventListener("input", () => { cur = 0; draw(); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { cur = Math.min(cur + 1, hits.length - 1); draw(); e.preventDefault(); }
    if (e.key === "ArrowUp") { cur = Math.max(cur - 1, 0); draw(); e.preventDefault(); }
    if (e.key === "Enter") pick(cur);
    if (e.key === "Escape") close();
  });
  res.addEventListener("click", (e) => { const it = e.target.closest(".it"); if (it) pick(+it.dataset.i); });
  res.addEventListener("mousemove", (e) => { const it = e.target.closest(".it"); if (it && +it.dataset.i !== cur) { cur = +it.dataset.i; $$(".it", res).forEach((n) => n.classList.toggle("on", +n.dataset.i === cur)); } });
  sc.addEventListener("mousedown", (e) => { if (e.target === sc) close(); });
  draw(); inp.focus();
}
document.addEventListener("keydown", (e) => {
  if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))) { e.preventDefault(); openPalette(); }
});

// ---------- router
async function render() {
  const r = parseHash();
  const sc = $(".scrim"); if (sc) sc.remove();
  if (!S.multi && (!r.rid || !S.catalog.some((c) => c.rid === r.rid))) { const rid = S.catalog[0].rid; location.replace(`#/${enc(rid)}/${r.page || "overview"}`); return; }
  if (S.multi && !r.rid) { S.rid = null; S.d = null; return renderPortfolio(); }
  const view = $("#view");
  try {
    const rv = await loadReview(r.rid);
    S.rid = r.rid; S.d = rv.d; S.x = rv.x;
  } catch (e) { view.innerHTML = `<div class="page"><div class="empty">${icon("circle-alert")}<div>${esc(e.message)}</div><p><a class="btn" href="#/">Back to all systems</a></p></div></div>`; return; }
  if (!r.page || !PAGES[r.page] || (S.x.explorer && ["overview", "findings", "system", "evidence", "sources", "tests", "activity", "settings", "questions", "changes", "incidents"].includes(r.page))) {
    location.replace(href(S.x.explorer ? "obligations" : "overview")); return;
  }
  S.route = r;
  renderShell();
  const key = `${r.rid}/${r.page}/${r.id}`;
  const samePage = key === S.prevKey;
  S.prevKey = key;
  if (popClose) popClose();
  const pageDef = PAGES[r.page];
  const scroll = view.scrollTop;
  if (!samePage) LIVE.dirty = false;
  pageDef.render(view, r);
  snapshotBanner(view);
  if (samePage) view.scrollTop = scroll; else view.scrollTop = 0;
  if (LIVE.editable()) LIVE.watch(); else LIVE.stop();
  document.title = `${pageDef.title || r.page} · ${S.d.meta.system} · AI-Gov`;
}

function baseCrumbs() {
  const c = [];
  if (S.multi) c.push(["AI systems", "#/"]);
  c.push([esc(S.d.meta.system), href(S.x.explorer ? "obligations" : "overview")]);
  return c;
}
