/* Live record: talks to `aigov serve` to change a review, queue work for the coding agent and follow its progress.
   Opened from a file (or a published snapshot), every action shows the equivalent terminal command instead. */
const LIVE = {
  timer: null, last: {}, act: null, dirty: false,
  entry() { return (S.cache[S.rid] && S.cache[S.rid].entry) || S.catalog.find((r) => r.rid === S.rid) || {}; },
  slug() { const e = this.entry(); return e.system || (S.d && S.d.activity && S.d.activity.system) || null; },
  editable() { const e = this.entry(); return S.mode === "server" && !!BOOT.editable && e.kind === "working" && !!e.system; },
  snapshot() { const e = this.entry(); return e.kind === "snapshot" && !!e.system; },
  working() { const s = this.slug(); return s ? S.catalog.find((r) => r.system === s && r.kind === "working") : null; },
  cmdSys() { return this.slug() || "<system>"; },
};

async function api(path, body) {
  const opt = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json", "X-AIGov-Token": BOOT.token || ""}, body: JSON.stringify(body)};
  const res = await fetch(path, opt);
  const j = await res.json().catch(() => ({}));
  if (!res.ok) { const e = new Error(j.error || res.statusText); e.status = res.status; e.body = j; throw e; }
  return j;
}
const sysApi = (rest = "") => `/api/systems/${enc(LIVE.slug())}${rest}`;

/** After a write: take the server's fresh catalog, drop cached builds of this system and redraw. */
function refreshCatalog(catalog) {
  if (catalog) S.catalog = catalog;
  const slug = LIVE.slug();
  Object.keys(S.cache).forEach((rid) => { if (!slug || rid.startsWith(slug + "/")) delete S.cache[rid]; });
  S.prevKey = "";
  return render();
}
async function reloadCatalog() { const j = await api("/api/catalog"); return refreshCatalog(j.reviews); }

const qarg = (s) => /^[\w@%+=:,./-]+$/.test(s) ? s : `"${String(s).replace(/(["\\$`])/g, "\\$1")}"`;
function copyText(t) {
  const done = () => toast("Command copied");
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(done, () => fallbackCopy(t, done)); else fallbackCopy(t, done);
}
function fallbackCopy(t, done) { const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); done(); } catch (e) { /* ignore */ } ta.remove(); }
const cmdBlock = (cmd) => `<div class="cmd"><code>${esc(cmd)}</code><button class="btn sm ghost" data-copy="${esc(cmd)}">${icon("copy", "sm")}Copy</button></div>`;
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-copy]"); if (b) copyText(b.dataset.copy);
  const lr = e.target.closest("[data-lawreq]"); if (lr) lawRequest(lr.dataset.lawreq);
});

function describeRequest(r) {
  const t = r.targets || {}, bits = [];
  if (r.kind === "update") {
    const dl = r.delta || {}, n = (dl.files || []).length;
    const what = [n ? plural(n, "changed file") : "", (dl.provisions || []).length || (dl.articles || []).length || (dl.laws || []).length ? "law changes" : "",
      (dl.newly_applicable || []).length ? plural(dl.newly_applicable.length, "newly applicable obligation") : ""].filter(Boolean);
    return `Re-review changes since ${dl.since ? fmtDate(dl.since) : "the last review"}${what.length ? ` (${what.join(", ")})` : ""}`;
  }
  if ((t.controls || []).length) bits.push(t.controls.join(", "));
  if ((t.findings || []).length) bits.push(t.findings.join(", "));
  if (t.law) bits.push(`all gaps for ${rShort(t.law)}`);
  if ((t.provisions || []).length) bits.push(t.provisions.map((p) => (S.x && S.x.prov[p] ? `${rShort(S.x.prov[p].regime)} ${S.x.prov[p].ref}` : p)).join(", "));
  const verb = {recheck: "Re-check", fix: "Re-check", assess: "Assess"}[r.kind] || r.kind;
  return `${verb} ${bits.join("; ") || "the system"}`;
}

// ---------- centred dialog (a form in the middle of the screen, not a side panel)
function dialog({title, sub, body, foot, wide, onMount}) {
  const sc = document.createElement("div"); sc.className = "dlg-scrim";
  sc.innerHTML = `<div class="dlg${wide ? " wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
    <div class="dlg-h"><div><h3>${title}</h3>${sub ? `<div class="s">${sub}</div>` : ""}</div><button class="btn icon sm ghost" data-x aria-label="Close">${icon("x", "sm")}</button></div>
    <div class="dlg-b">${body}</div>${foot ? `<div class="dlg-f">${foot}</div>` : ""}</div>`;
  document.body.appendChild(sc);
  const close = () => { sc.classList.add("out"); setTimeout(() => sc.remove(), 140); document.removeEventListener("keydown", esck); };
  const esck = (e) => { if (e.key === "Escape") close(); };
  document.addEventListener("keydown", esck);
  sc.addEventListener("mousedown", (e) => { if (e.target === sc) close(); });
  $("[data-x]", sc).onclick = close;
  if (onMount) onMount($(".dlg", sc), close);
  const f = $("input:not([type=checkbox]):not([type=radio]):not([type=file]),textarea", sc); if (f) setTimeout(() => f.focus(), 30);
  return close;
}
const dialogOpen = () => !!$(".dlg-scrim");

// ---------- ask the coding agent
function pathsFor(controlIds) {
  const x = S.x, locs = [];
  controlIds.forEach((cid) => ((x.ctrl[cid] || {}).components || []).forEach((k) => { const c = x.comp[k]; if (c && c.location) locs.push(c.location.split(":")[0]); }));
  return uniq(locs);
}
function recheckCommand(o) {
  const t = o.targets, parts = ["./aigov recheck", LIVE.cmdSys()];
  if ((t.controls || []).length) parts.push("--control", t.controls.join(","));
  if ((t.findings || []).length) parts.push("--finding", t.findings.join(","));
  if (t.law) parts.push("--law", t.law);
  if ((t.provisions || []).length) parts.push("--provision", t.provisions.join(","));
  (o.paths || []).forEach((p) => parts.push("--paths", qarg(p)));
  if (o.note) parts.push("--note", qarg(o.note));
  return parts.join(" ");
}
function requestDialog({title, targets, paths = [], context = ""}) {
  const live = LIVE.editable();
  const scope = (S.d.meta.scope || {});
  const body = `${context}
    <div class="readonly-note">${icon("eye", "sm")}<span>The agent reads the code and updates this review. It never changes the code under review: fixes belong to the product team, in their repository.</span></div>
    <div class="fld"><label for="rp">Look only at these paths <span class="faint">(one per line, globs allowed, relative to <span class="mono">${esc(S.d.meta.target || "the target")}</span>)</span></label>
      <textarea id="rp" rows="3" class="mono" placeholder="${esc((scope.include || []).join("\n") || "Empty: the whole review scope")}">${esc(paths.join("\n"))}</textarea>
      <div class="hint">${(scope.include || []).length ? `Review scope: ${esc(scope.include.join(", "))}` : "No review scope set, so empty means the whole target."}${(scope.exclude || []).length ? ` · excluding ${esc(scope.exclude.join(", "))}` : ""}</div></div>
    <div class="fld"><label for="rn">Note for the agent <span class="faint">(optional)</span></label><textarea id="rn" rows="2" placeholder="e.g. The product team added the disclosure banner in PR #412"></textarea></div>
    <div id="rcmd"></div>`;
  const foot = live ? `<span class="small muted grow">${BOOT.agent ? `${icon("play", "sm")} Runs now with the agent started by <span class="mono">aigov serve --agent</span>` : `${icon("terminal", "sm")} Waits for <span class="mono">./aigov inbox --wait</span> in your agent's terminal`}</span>
      <button class="btn" data-x2>Cancel</button><button class="btn primary" id="rsend">${icon("send", "sm")}Send to coding agent</button>`
    : `<span class="small muted grow">${LIVE.snapshot() ? "This is a published snapshot." : "Opened from a file, so the app cannot write."} Run the command in your coding agent's terminal.</span><button class="btn" data-x2>Close</button>`;
  dialog({title, sub: "A focused re-check for your coding agent, limited to the code you choose", body, foot, wide: true, onMount(el, close) {
    const val = () => ({kind: "recheck", targets, paths: $("#rp", el).value.split("\n").map((s) => s.trim()).filter(Boolean), note: $("#rn", el).value.trim()});
    const drawCmd = () => { $("#rcmd", el).innerHTML = `<div class="fld"><label>${live ? "Same thing from the terminal" : "Command"}</label>${cmdBlock(recheckCommand(val()))}</div>`; };
    el.addEventListener("input", drawCmd); drawCmd();
    $("[data-x2]", el).onclick = close;
    if (live) $("#rsend", el).onclick = async (ev) => {
      ev.currentTarget.disabled = true;
      try { const j = await api(sysApi("/requests"), val()); close(); toast(`${j.request.id} sent to the coding agent`); LIVE.watch(true); renderShell(); }
      catch (e) { ev.currentTarget.disabled = false; toast(e.message); }
    };
  }});
}

// ---------- follow requests until the agent finishes them
LIVE.watch = function (force) {
  if (!this.editable()) { this.stop(); return; }
  if (this.timer && !force) return;
  clearTimeout(this.timer);
  const slug = this.slug();
  const tick = async () => {
    if (this.slug() !== slug || !this.editable()) return this.stop();
    let j;
    try { j = await api(sysApi("/activity")); } catch (e) { this.timer = setTimeout(tick, 6000); return; }
    const prev = this.last[slug], now = {build: j.build, st: {}};
    const finished = [];
    j.requests.forEach((r) => { now.st[r.id] = r.status; if (prev && prev.st[r.id] && prev.st[r.id] !== r.status && ["done", "failed"].includes(r.status)) finished.push(r); });
    const moved = !prev || Object.keys(now.st).some((id) => now.st[id] !== prev.st[id]);
    this.last[slug] = now; this.act = j;
    const open = j.requests.filter((r) => ["pending", "in-progress"].includes(r.status)).length;
    const badge = $("#nav-activity .count"); if (badge) { badge.textContent = open; badge.style.display = open ? "" : "none"; }
    finished.forEach((r) => toast(`${r.id} ${r.status === "done" ? "finished" : "failed"}${r.result ? ": " + r.result : ""}`));
    if (prev && !dialogOpen() && !LIVE.dirty) {
      if (prev.build !== j.build || finished.length) await reloadCatalog();       // the record changed: redraw with the new build
      else if (moved && S.route.page === "activity") PAGES.activity.render($("#view"), S.route);
    }
    this.timer = setTimeout(tick, open ? 2500 : 8000);
  };
  tick();
};
LIVE.stop = function () { clearTimeout(this.timer); this.timer = null; };

// ---------- read-only banner on published snapshots
function snapshotBanner(view) {
  if (!LIVE.snapshot()) return;
  const w = LIVE.working(), page = $(".page", view);
  if (!page) return;
  const b = document.createElement("div"); b.className = "snapbar";
  b.innerHTML = `${icon("lock", "sm")}<span>Published snapshot of <b>${esc(fmtDate(S.d.meta.review_date))}</b>. This is the record that was signed off and does not change.</span>
    ${w ? `<a class="btn sm" href="#/${enc(w.rid)}/${S.route.page}${S.route.id ? "/" + enc(S.route.id) : ""}">Open the working copy ${icon("arrow-right", "sm")}</a>` : ""}`;
  page.prepend(b);
}

// ---------- write settings (used by the settings page and by provision overrides)
async function saveSettings(patch, opts = {}) {
  const cur = await api(sysApi());
  const j = await api(sysApi("/settings"), {patch, etag: opts.etag || cur.etag, queue_new: opts.queue !== false});
  return j;
}
