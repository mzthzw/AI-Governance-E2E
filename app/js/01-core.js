/* Core: state, data indexing, routing, helpers. Files in app/js are concatenated (in name order) into one IIFE. */
"use strict";
const BOOT = window.AIGOV_BOOT || {mode: "file", reviews: []};
const ICONS = window.AIGOV_ICONS || {};
const FLAGS = window.AIGOV_FLAGS || {};

const S = {
  mode: BOOT.mode,            // "file" (embedded data) | "server" (aigov serve, fetched on demand)
  multi: !!BOOT.portfolio || BOOT.mode === "server", // registry of many systems
  catalog: BOOT.reviews || [], // [{rid, meta, counts, files, data?}]
  cache: {},                  // rid -> indexed dataset
  rid: null, d: null, x: null, // current review id, dataset, indexes
  route: {page: "", id: "", q: {}},
  prevKey: "",
};

// ---------- tiny helpers
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const icon = (n, cls = "") => `<svg class="ico ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
const plural = (n, w, p) => `${n} ${n === 1 ? w : (p || w + "s")}`;
const uniq = (a) => Array.from(new Set(a));
const by = (k) => (a, b) => (a[k] > b[k] ? 1 : a[k] < b[k] ? -1 : 0);
const fmtDate = (s) => { if (!s) return "—"; const d = new Date(s + (s.length === 10 ? "T00:00:00" : "")); return isNaN(d) ? s : d.toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"}); };
const daysBetween = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
const enc = encodeURIComponent;

// ---------- vocabulary
const STATUS = {gap: "Gap", partial: "Partial", unverified: "Unverified", met: "Met", "n/a": "Not applicable", "not-applicable": "Not applicable", "not-assessed": "Not assessed"};
const STATUS_ORDER = ["gap", "partial", "unverified", "not-assessed", "met", "n/a", "not-applicable"];
const APPL = {applicable: "Applies now", upcoming: "Upcoming", "not-applicable": "Not applicable", uncertain: "Uncertain"};
const SEVS = ["blocker", "high", "medium", "low", "info"];
const SEV = {blocker: "Blocker", high: "High", medium: "Medium", low: "Low", info: "Info"};
const FSTATUS = {open: "Open", "accepted-risk": "Accepted risk", fixed: "Fixed"};
const VERDICT = {
  blocked: {label: "Cannot lawfully operate", tone: "crit", icon: "octagon-x", say: "A prohibited practice, or a legal obligation in force now is not met, in at least one jurisdiction."},
  "not-ready": {label: "Lawfulness not established", tone: "bad", icon: "triangle-alert", say: "Legal obligations in force now are only partly met or not yet verified."},
  "ready-with-conditions": {label: "Lawful now, action due", tone: "warn", icon: "circle-alert", say: "Obligations that apply now are met; obligations coming into force later are not."},
  ready: {label: "No legal blockers found", tone: "ok", icon: "circle-check", say: "Every binding obligation that applies now was assessed as met. Needs legal sign-off."},
  explorer: {label: "Library", tone: "neutral", icon: "library", say: ""},
};
const LEGAL = {unlawful: "blocked", unconfirmed: "not-ready", "action-due": "ready-with-conditions", "no-blockers": "ready"};
const KIND_ICON = {model: "brain", tool: "wrench", prompt: "message-square", datastore: "database", memory: "hard-drive", api: "server", ui: "message-circle",
  logging: "scroll-text", pipeline: "workflow", config: "settings", document: "file-text", process: "users", vendor: "building-2"};
const CAT = {governance: "Governance", transparency: "Transparency", "automated-decisions": "Automated decisions", data: "Data protection", fairness: "Fairness",
  "human-oversight": "Human oversight", agent: "Agent safety", logging: "Logging and traceability", monitoring: "Monitoring", incident: "Incident response",
  safety: "Content safety", gpai: "General-purpose AI"};
const catLabel = (c) => CAT[c] || (c || "").replace(/-/g, " ").replace(/^./, (m) => m.toUpperCase());
const REGIME = {
  "eu-ai-act": ["EU AI Act", "eu"], "eu-gdpr-ai": ["GDPR", "eu"], "eu-adjacent": ["EU digital laws", "eu"], uk: ["United Kingdom", "gb"],
  "us-federal": ["US federal", "us"], "us-ca": ["California", "us"], "us-co": ["Colorado", "us"], "us-tx": ["Texas", "us"], "us-il": ["Illinois", "us"],
  "us-ny": ["New York State", "us"], "us-nyc": ["New York City", "us"], "us-ut": ["Utah", "us"], cn: ["China", "cn"], kr: ["South Korea", "kr"],
  jp: ["Japan", "jp"], vn: ["Vietnam", "vn"], sg: ["Singapore", "sg"], in: ["India", "in"], au: ["Australia", "au"], ca: ["Canada", "ca"], br: ["Brazil", "br"],
  "coe-convention": ["Council of Europe", null, "CoE"], "nist-ai-rmf": ["NIST AI RMF", null, "NIST"], "iso-42001": ["ISO/IEC 42001", null, "ISO"],
  "owasp-llm": ["OWASP LLM Top 10", null, "OWASP"], "owasp-agentic": ["OWASP Agentic Top 10", null, "OWASP"], "ms-rai": ["Microsoft RAI Standard", null, "MSFT"],
};
const rShort = (id) => (REGIME[id] || [id])[0];
const flagCache = {};
function flag(id, lg = false) {
  const m = REGIME[id] || [id, null, (id || "?").slice(0, 3).toUpperCase()];
  if (m[1] && FLAGS[m[1]]) {
    flagCache[m[1]] = flagCache[m[1]] || "data:image/svg+xml;charset=utf-8," + encodeURIComponent(FLAGS[m[1]]);
    return `<img class="flag${lg ? " lg" : ""}" src="${flagCache[m[1]]}" alt="">`;
  }
  return `<span class="mono-badge${lg ? " lg" : ""}">${esc(m[2] || "")}</span>`;
}
const st = (s) => `<span class="st ${s === "n/a" || s === "not-applicable" ? "na" : esc(s)}">${esc(STATUS[s] || s)}</span>`;
const sev = (s) => s ? `<span class="sev ${esc(s)}"><i><b></b><b></b><b></b></i>${esc(SEV[s] || s)}</span>` : `<span class="faint">—</span>`;
const verdictPill = (v) => { const m = VERDICT[v] || VERDICT.explorer; return `<span class="verdict ${m.tone}">${icon(m.icon)}${m.label}</span>`; };
const worst = (arr) => { let best = null; for (const s of arr) if (s && (best === null || STATUS_ORDER.indexOf(s) < STATUS_ORDER.indexOf(best))) best = s; return best; };
const AV_COL = ["#4053d6", "#16875a", "#c2710c", "#8f3fd1", "#0f7f9a", "#c03a6b", "#5b6474"];
const avatar = (name) => { if (!name) return ""; let h = 0; for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `<span class="avatar" style="background:${AV_COL[h % AV_COL.length]}" title="${esc(name)}">${esc(name.replace(/[^A-Za-z]/g, "").slice(0, 2))}</span>`; };
function statusBar(counts) {
  const parts = ["gap", "partial", "unverified", "met"].map((k) => [k, counts[k] || 0]).filter((p) => p[1]);
  return `<div class="bar">${parts.map(([k, n]) => `<span class="${k}" style="flex-grow:${n}" title="${n} ${STATUS[k].toLowerCase()}"></span>`).join("")}</div>`;
}

// ---------- local reviewer decisions (persisted in this browser only)
const LS = {
  key: () => `aigov:${S.d.meta.system}:${S.d.meta.review_date}`,
  get() { try { return JSON.parse(localStorage.getItem(this.key()) || "{}"); } catch (e) { return {}; } },
  set(v) { localStorage.setItem(this.key(), JSON.stringify(v)); },
  finding(id) { return (this.get().findings || {})[id] || null; },
  setFinding(id, patch) { const v = this.get(); v.findings = v.findings || {}; v.findings[id] = Object.assign({}, v.findings[id], patch, {at: new Date().toISOString()}); this.set(v); },
};
const fStatus = (f) => ((LIVE.editable() ? null : LS.finding(f.id)) || {}).status || f.status || "open";

// ---------- dataset indexing
function indexData(d) {
  const x = {prov: {}, ctrl: {}, find: {}, comp: {}, reg: {}, provByReg: {}, cls: {}};
  d.provisions.forEach((p) => { x.prov[p.id] = p; (x.provByReg[p.regime] = x.provByReg[p.regime] || []).push(p); });
  d.controls.forEach((c) => (x.ctrl[c.id] = c));
  d.findings.forEach((f) => (x.find[f.id] = f));
  d.components.forEach((c) => (x.comp[c.id] = c));
  d.regimes.forEach((r) => (x.reg[r.id] = r));
  x.art = {}; (d.articles || []).forEach((a) => (x.art[a.id] = a));
  (d.classification || []).forEach((c) => (x.cls[c.jurisdiction] = c));
  x.explorer = d.meta.verdict === "explorer";
  x.ctrlStatus = (cid) => (x.ctrl[cid] ? x.ctrl[cid].status : "not-assessed");
  x.compStatus = (c) => worst((c.controls || []).map(x.ctrlStatus).filter((s) => s !== "not-applicable")) || "unverified";
  x.live = (p) => p.applicability !== "not-applicable";
  return x;
}

async function loadReview(rid) {
  if (S.cache[rid]) return S.cache[rid];
  let entry = S.catalog.find((r) => r.rid === rid);
  let data = entry && entry.data;
  if (!data && entry && entry.script) {
    window.AIGOV_DATA = window.AIGOV_DATA || {};
    if (!window.AIGOV_DATA[rid]) await new Promise((ok, fail) => { const sc = document.createElement("script"); sc.src = entry.script; sc.onload = ok; sc.onerror = () => fail(new Error("Could not load " + entry.script)); document.head.appendChild(sc); });
    data = window.AIGOV_DATA[rid];
  }
  if (!data && S.mode === "server") {
    const res = await fetch(rid === "kb" ? "/api/kb" : `/api/review/${enc(rid)}`);
    if (!res.ok) throw new Error("Review not found");
    data = await res.json();
  }
  if (!data) throw new Error("Review not found");
  S.cache[rid] = {d: data, x: indexData(data), entry: entry || {rid, files: {}}};
  return S.cache[rid];
}

// ---------- routing:  #/<rid>/<page>/<id>?k=v
function parseHash() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [path, qs] = raw.split("?");
  const parts = path.split("/").filter(Boolean).map(decodeURIComponent);
  const q = {}; new URLSearchParams(qs || "").forEach((v, k) => (q[k] = v));
  return {rid: parts[0] || "", page: parts[1] || "", id: parts.slice(2).join("/"), q};
}
const href = (page, id, q) => {
  let h = `#/${enc(S.rid)}/${page}`;
  if (id) h += "/" + enc(id);
  if (q) { const s = new URLSearchParams(Object.entries(q).filter(([, v]) => v !== "" && v != null && v !== false)).toString(); if (s) h += "?" + s; }
  return h;
};
const go = (h) => { if (location.hash !== h) location.hash = h; else render(); };
const setQuery = (patch) => { const q = Object.assign({}, S.route.q, patch); history.replaceState(null, "", href(S.route.page, S.route.id, q)); S.route.q = q; };

// links to records
const L = {
  prov: (id) => href("obligations", id), ctrl: (id) => href("controls", id), find: (id) => href("findings", id),
  comp: (id) => href("system", id), reg: (id) => href("obligations", "", {law: id}),
};

// ---------- small UI services
function toast(msg) { const t = document.createElement("div"); t.className = "toast"; t.innerHTML = icon("check", "sm") + esc(msg); document.body.appendChild(t); setTimeout(() => t.remove(), 2200); }
const tip = document.createElement("div"); tip.className = "tip"; document.body.appendChild(tip);
document.addEventListener("mouseover", (e) => { const el = e.target.closest("[data-tip]"); if (el) { tip.textContent = el.dataset.tip; tip.classList.add("on"); } });
document.addEventListener("mouseout", (e) => { if (e.target.closest("[data-tip]")) tip.classList.remove("on"); });
document.addEventListener("mousemove", (e) => { if (tip.classList.contains("on")) { tip.style.left = Math.min(e.clientX + 12, innerWidth - 330) + "px"; tip.style.top = e.clientY + 14 + "px"; } });
function download(name, text, type = "application/json") {
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], {type})); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function csv(rows) { return rows.map((r) => r.map((c) => `"${String(c ?? "").replace(/"/g, '""')}"`).join(",")).join("\n"); }
let popClose = null;
function popover(anchor, html, onMount) {
  if (popClose) popClose();
  const p = document.createElement("div"); p.className = "pop"; p.innerHTML = html; document.body.appendChild(p);
  const r = anchor.getBoundingClientRect();
  p.style.top = r.bottom + 6 + "px";
  const left = Math.min(Math.max(8, r.right - p.offsetWidth), innerWidth - p.offsetWidth - 8);
  p.style.left = (anchor.dataset.align === "left" ? r.left : left) + "px";
  const close = () => { p.remove(); document.removeEventListener("mousedown", out, true); popClose = null; };
  const out = (e) => { if (!p.contains(e.target) && !anchor.contains(e.target)) close(); };
  setTimeout(() => document.addEventListener("mousedown", out, true));
  p.addEventListener("click", (e) => { if (e.target.closest("a,[data-close]")) setTimeout(close); });
  popClose = close; if (onMount) onMount(p, close);
  return p;
}
