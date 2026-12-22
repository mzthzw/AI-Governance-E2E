/* Relationship maps: layered layout (crossing-reduced), animated connectors, lineage highlight, pan/zoom. */
const COLS = [
  {key: "law", label: "Laws", icon: "landmark"},
  {key: "obl", label: "Obligations", icon: "scale"},
  {key: "ctl", label: "Controls", icon: "shield-check"},
  {key: "cmp", label: "Components", icon: "boxes"},
  {key: "fnd", label: "Findings", icon: "flag"},
];

// ---- node factories (consistent look everywhere)
const N = {
  law: (r) => ({id: "R:" + r.id, col: "law", title: rShort(r.id), sub: r.type === "framework" ? "Framework" : (r.status || "").replace(/-/g, " "),
    lead: flag(r.id), st: worst(Object.keys(r.status_counts || {})), href: L.reg(r.id), kind: "law", ref: r}),
  obl: (p) => ({id: "P:" + p.id, col: "obl", title: `${p.ref} · ${p.title}`, sub: rShort(p.regime) + (p.applicability === "upcoming" ? ` · from ${fmtDate(p.applies_from)}` : ""),
    st: p.status, href: L.prov(p.id), kind: "obl", ref: p}),
  group: (rid, g, ps) => ({id: `G:${rid}|${g}`, col: "obl", title: g, sub: `${rShort(rid)} · ${plural(ps.length, "obligation")}`, st: worst(ps.map((p) => p.status)),
    badge: ps.length, group: true, kind: "group", ref: {regime: rid, group: g, items: ps}, href: href("obligations", "", {law: rid, group: g})}),
  ctl: (c) => ({id: "C:" + c.id, col: "ctl", title: c.id, sub: c.title, st: c.status, href: L.ctrl(c.id), kind: "ctl", ref: c, mono: true}),
  cmp: (c, x) => ({id: "K:" + c.id, col: "cmp", title: c.name, sub: c.kind + (c.location ? " · " + c.location : ""), lead: icon(KIND_ICON[c.kind] || "boxes", "sm"),
    st: x.compStatus(c), href: L.comp(c.id), kind: "cmp", ref: c}),
  fnd: (f) => ({id: "F:" + f.id, col: "fnd", title: f.id, sub: f.title, st: f.severity, href: L.find(f.id), kind: "fnd", ref: f, mono: true}),
};

// ---- the full traceability model for the current review
function traceModel({group = true, gapsOnly = false, law = ""} = {}) {
  const d = S.d, x = S.x, nodes = new Map(), edges = [];
  const add = (n) => { if (!nodes.has(n.id)) nodes.set(n.id, n); return n.id; };
  const edge = (s, t, cls) => edges.push([s, t, cls || ""]);
  const provs = d.provisions.filter((p) => x.live(p) && (!law || p.regime === law) && (!gapsOnly || ["gap", "partial"].includes(p.status)));
  const regs = d.regimes.filter((r) => provs.some((p) => p.regime === r.id));
  regs.forEach((r) => add(N.law(r)));
  const ctrlIds = new Set();
  const groups = {};
  provs.forEach((p) => {
    let pid;
    if (group) { const k = p.regime + "|" + p.group; (groups[k] = groups[k] || []).push(p); pid = `G:${k}`; }
    else { pid = add(N.obl(p)); edge("R:" + p.regime, pid); }
    p.controls.forEach((cid) => { if (x.ctrl[cid] || x.explorer) { ctrlIds.add(cid); edge(pid, "C:" + cid, x.ctrlStatus(cid)); } });
  });
  Object.entries(groups).forEach(([k, ps]) => { const [rid, g] = k.split("|"); add(N.group(rid, g, ps)); edge("R:" + rid, `G:${k}`); });
  ctrlIds.forEach((cid) => {
    const c = x.ctrl[cid] || {id: cid, title: cid, status: "not-assessed", components: [], findings: []};
    add(N.ctl(c));
    (c.components || []).forEach((k) => { if (x.comp[k]) { add(N.cmp(x.comp[k], x)); edge("C:" + cid, "K:" + k, c.status); } });
    (c.findings || []).forEach((f) => { if (x.find[f]) { add(N.fnd(x.find[f])); edge("C:" + cid, "F:" + f, c.status); } });
  });
  d.findings.forEach((f) => (f.components || []).forEach((k) => { if (nodes.has("F:" + f.id) && nodes.has("K:" + k)) edge("K:" + k, "F:" + f.id); }));
  // dedupe edges
  const seen = new Set();
  return {nodes: Array.from(nodes.values()), edges: edges.filter((e) => nodes.has(e[0]) && nodes.has(e[1]) && !seen.has(e[0] + ">" + e[1]) && seen.add(e[0] + ">" + e[1]))};
}

// Neighbourhood of one record, for the map on its detail page.
function neighbourhood(kind, id) {
  const d = S.d, x = S.x, nodes = new Map(), edges = [];
  const add = (n) => { nodes.set(n.id, n); return n.id; };
  const E = (s, t, c) => edges.push([s, t, c || ""]);
  const provNode = (p) => { add(N.law(x.reg[p.regime] || {id: p.regime, status_counts: {}})); add(N.obl(p)); E("R:" + p.regime, "P:" + p.id); return "P:" + p.id; };
  const ctlNode = (c) => add(N.ctl(c));
  if (kind === "obl") {
    const p = x.prov[id]; provNode(p);
    p.controls.forEach((cid) => { const c = x.ctrl[cid]; if (!c) return; ctlNode(c); E("P:" + p.id, "C:" + cid, c.status);
      (c.components || []).forEach((k) => x.comp[k] && (add(N.cmp(x.comp[k], x)), E("C:" + cid, "K:" + k, c.status)));
      (c.findings || []).forEach((f) => x.find[f] && (add(N.fnd(x.find[f])), E("C:" + cid, "F:" + f, c.status))); });
  } else if (kind === "ctl") {
    const c = x.ctrl[id]; ctlNode(c);
    (c.provisions || []).map((pid) => x.prov[pid]).filter((p) => p && x.live(p)).forEach((p) => E(provNode(p), "C:" + c.id, c.status));
    (c.components || []).forEach((k) => x.comp[k] && (add(N.cmp(x.comp[k], x)), E("C:" + c.id, "K:" + k, c.status)));
    (c.findings || []).forEach((f) => x.find[f] && (add(N.fnd(x.find[f])), E("C:" + c.id, "F:" + f, c.status)));
  } else if (kind === "fnd") {
    const f = x.find[id]; add(N.fnd(f));
    (f.controls || []).forEach((cid) => { const c = x.ctrl[cid]; if (!c) return; ctlNode(c); E("C:" + cid, "F:" + f.id, c.status);
      (f.provisions || []).map((pid) => x.prov[pid]).filter((p) => p && p.controls.includes(cid)).forEach((p) => E(provNode(p), "C:" + cid, c.status)); });
    (f.components || []).forEach((k) => x.comp[k] && (add(N.cmp(x.comp[k], x)), E("K:" + k, "F:" + f.id)));
  } else if (kind === "cmp") {
    const k = x.comp[id]; add(N.cmp(k, x));
    (k.controls || []).forEach((cid) => { const c = x.ctrl[cid]; if (!c) return; ctlNode(c); E("C:" + cid, "K:" + k.id, c.status);
      (c.provisions_mandatory || c.provisions || []).map((pid) => x.prov[pid]).filter((p) => p && p.applicability === "applicable").slice(0, 6).forEach((p) => E(provNode(p), "C:" + cid, c.status)); });
    (k.findings || []).forEach((f) => x.find[f] && (add(N.fnd(x.find[f])), E("K:" + k.id, "F:" + f)));
  }
  const focus = {obl: "P:", ctl: "C:", fnd: "F:", cmp: "K:"}[kind] + id;
  const seen = new Set();
  return {nodes: Array.from(nodes.values()), edges: edges.filter((e) => !seen.has(e[0] + ">" + e[1]) && seen.add(e[0] + ">" + e[1])), focus};
}

// Keep only what is connected to `id` (ancestors + descendants).
function lineage(edges, id) {
  const out = {}, inn = {};
  edges.forEach(([s, t]) => { (out[s] = out[s] || []).push(t); (inn[t] = inn[t] || []).push(s); });
  const keep = new Set([id]);
  // Components are context, not a path: tracing upstream from a finding must not climb through a
  // component into every other control on it (that control did not cause this finding).
  const walk = (start, adj, up) => { const q = [start]; while (q.length) { const n = q.pop(); (adj[n] || []).forEach((m) => {
    if (keep.has(m)) return; keep.add(m); if (!(up && m.startsWith("K:") && !id.startsWith("K:"))) q.push(m); }); } };
  walk(id, out, false); walk(id, inn, true);
  return keep;
}

// ---- layout + render
function renderGraph(host, g, opt = {}) {
  const gapX = opt.gapX || 72, nodeH = opt.nodeH || 46, gapY = opt.gapY || 10, top = opt.headers === false ? 16 : 50, padX = 24;
  const cols = (opt.cols || COLS).filter((c) => g.nodes.some((n) => n.col === c.key));
  let colW = opt.colW || 232;
  if (opt.fitWidth && host.clientWidth) colW = Math.max(opt.minColW || 180, Math.min(opt.maxColW || 280, Math.floor((host.clientWidth - 2 - padX * 2 - (cols.length - 1) * gapX) / cols.length)));
  const colIdx = Object.fromEntries(cols.map((c, i) => [c.key, i]));
  const byCol = cols.map((c) => g.nodes.filter((n) => n.col === c.key));
  const inn = {}, out = {};
  g.edges.forEach(([s, t]) => { (out[s] = out[s] || []).push(t); (inn[t] = inn[t] || []).push(s); });
  // crossing reduction: barycentre sweeps
  const rank = {};
  const setRank = () => byCol.forEach((col) => col.forEach((n, i) => (rank[n.id] = col.length > 1 ? i / (col.length - 1) : 0.5)));
  setRank();
  const bary = (n, adj) => { const ns = (adj[n.id] || []).filter((m) => m in rank); return ns.length ? ns.reduce((a, m) => a + rank[m], 0) / ns.length : rank[n.id]; };
  for (let it = 0; it < 6; it++) {
    for (let c = 1; c < byCol.length; c++) { byCol[c].sort((a, b) => bary(a, inn) - bary(b, inn)); setRank(); }
    for (let c = byCol.length - 2; c >= 0; c--) { byCol[c].sort((a, b) => bary(a, out) - bary(b, out)); setRank(); }
  }
  // positions
  const hOf = (n) => (typeof n.h === "function" ? n.h(colW) : n.h) || nodeH;
  const colH = byCol.map((col) => col.reduce((a, n) => a + hOf(n) + gapY, -gapY));
  const maxH = Math.max(...colH, 0);
  const pos = {};
  byCol.forEach((col, ci) => {
    let y = top + (opt.align === "top" ? 0 : (maxH - colH[ci]) / 2);
    col.forEach((n) => { pos[n.id] = {x: padX + ci * (colW + gapX), y, h: hOf(n), w: colW}; y += hOf(n) + gapY; });
  });
  // pull shorter columns level with their neighbours so connectors run straight
  const tallest = colH.indexOf(maxH);
  const place = (ci) => {
    const col = byCol[ci]; if (!col.length || ci === tallest) return;
    const want = col.map((n) => { const ns = (inn[n.id] || []).concat(out[n.id] || []).filter((m) => pos[m] && pos[m].x !== pos[n.id].x);
      return ns.length ? ns.reduce((a, m) => a + pos[m].y + pos[m].h / 2, 0) / ns.length - hOf(n) / 2 : pos[n.id].y; });
    let y = top;
    col.forEach((n, i) => { y = Math.max(want[i], y); pos[n.id].y = y; y += hOf(n) + gapY; });
    let over = y - gapY - (top + maxH); // overflowed the bottom: shift back up, never above the top
    for (let i = col.length - 1; i >= 0 && over > 0; i--) {
      const n = col[i], floor = i ? pos[col[i - 1].id].y + hOf(col[i - 1]) + gapY : top;
      const room = pos[n.id].y - floor, sh = Math.min(over, Math.max(0, room)) ;
      for (let j = i; j < col.length; j++) pos[col[j].id].y -= sh;
      over -= sh;
    }
  };
  for (let it = 0; it < 2; it++) { for (let c = 0; c < byCol.length; c++) place(c); for (let c = byCol.length - 1; c >= 0; c--) place(c); }
  const W = padX * 2 + cols.length * colW + (cols.length - 1) * gapX, H = top + maxH + 28;

  const edgeSvg = g.edges.map(([s, t, cls], i) => {
    const a = pos[s], b = pos[t]; if (!a || !b) return "";
    const y1 = a.y + a.h / 2, y2 = b.y + b.h / 2;
    let dpath;
    if (Math.abs(a.x - b.x) < 1) { // same column: loop out to the right
      const xr = a.x + a.w, bend = 36 + Math.min(60, Math.abs(y2 - y1) / 4);
      dpath = `M${xr},${y1} C${xr + bend},${y1} ${xr + bend},${y2} ${xr},${y2}`;
    } else if (b.x < a.x) { // backwards
      const x1 = a.x, x2 = b.x + b.w, dx = Math.max(30, (x1 - x2) / 2);
      dpath = `M${x1},${y1} C${x1 - dx},${y1} ${x2 + dx},${y2} ${x2},${y2}`;
    } else {
      const x1 = a.x + a.w, x2 = b.x, dx = Math.max(30, (x2 - x1) / 2);
      dpath = `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`;
    }
    return `<path class="e ${esc(cls)}" data-s="${esc(s)}" data-t="${esc(t)}" pathLength="1" style="--i:${i}" d="${dpath}"/>`;
  }).join("");
  const heads = opt.headers === false ? "" : cols.map((c, i) => `<div class="col-h" style="left:${padX + i * (colW + gapX) + 2}px">${icon(c.icon, "sm")}${c.label}<span class="n">${byCol[i].length}</span></div>`).join("");
  const lanes = opt.lanes ? cols.map((c, i) => `<div class="lane" style="left:${padX + i * (colW + gapX) - 12}px;width:${colW + 24}px;top:6px;bottom:6px"></div>`).join("") : "";
  const nodesHtml = cols.flatMap((c, ci) => byCol[ci].map((n, i) => {
    const p = pos[n.id];
    const inner = opt.nodeHtml ? opt.nodeHtml(n) : `${n.lead ? `<span class="gi">${n.lead}</span>` : ""}<span class="gt"><b class="${n.mono ? "mono" : ""}">${esc(n.title)}</b>${n.sub ? `<small>${esc(n.sub)}</small>` : ""}</span>${n.badge ? `<span class="badge">${n.badge}</span>` : ""}`;
    return `<div class="gn${n.group ? " group" : ""}${n.id === g.focus ? " focus" : ""}" data-id="${esc(n.id)}" data-st="${esc(n.st || "")}" style="--c:${ci};--i:${Math.min(i, 30)};width:${p.w}px;height:${p.h}px;transform:translate(${p.x}px,${p.y}px)" ${n.tipText ? `data-tip="${esc(n.tipText)}"` : ""}>${inner}</div>`;
  })).join("");

  host.innerHTML = `<div class="graph${opt.className ? " " + opt.className : ""}" style="width:${W}px;height:${H}px">${lanes}${heads}<svg class="edges" width="${W}" height="${H}">${edgeSvg}</svg>${nodesHtml}</div>`;
  const gEl = host.firstElementChild;
  const nodeById = Object.fromEntries(g.nodes.map((n) => [n.id, n]));

  // lineage highlight on hover
  const highlight = (id) => {
    if (!id) { gEl.classList.remove("dim"); $$(".hl", gEl).forEach((e) => e.classList.remove("hl")); return; }
    const keep = lineage(g.edges, id);
    gEl.classList.add("dim");
    $$(".gn", gEl).forEach((e) => e.classList.toggle("hl", keep.has(e.dataset.id)));
    $$("path.e", gEl).forEach((e) => e.classList.toggle("hl", keep.has(e.dataset.s) && keep.has(e.dataset.t)));
  };
  let pinned = opt.selected || null;
  gEl.addEventListener("mouseover", (e) => { const n = e.target.closest(".gn"); if (n) highlight(n.dataset.id); });
  gEl.addEventListener("mouseleave", () => highlight(pinned));
  gEl.addEventListener("mouseout", (e) => { if (e.target.closest(".gn") && !e.relatedTarget?.closest?.(".gn")) highlight(pinned); });
  gEl.addEventListener("click", (e) => {
    const el = e.target.closest(".gn"); if (!el || api.dragged) return;
    const n = nodeById[el.dataset.id];
    if (opt.onSelect) { pinned = n.id; $$(".gn.sel", gEl).forEach((q) => q.classList.remove("sel")); el.classList.add("sel"); highlight(pinned); opt.onSelect(n); }
    else if (n.href) go(n.href);
  });
  gEl.addEventListener("dblclick", (e) => { const el = e.target.closest(".gn"); if (el && nodeById[el.dataset.id].href) go(nodeById[el.dataset.id].href); });
  if (pinned) { const el = $(`.gn[data-id="${CSS.escape(pinned)}"]`, gEl); if (el) { el.classList.add("sel"); highlight(pinned); } }

  const api = {el: gEl, W, H, pos, dragged: false, highlight, k: 1, tx: 0, ty: 0};
  if (opt.pan) attachPanZoom(host, gEl, api);
  return api;
}

function attachPanZoom(host, gEl, api) {
  const apply = (anim) => { gEl.classList.toggle("anim", !!anim); gEl.style.transform = `translate(${api.tx}px,${api.ty}px) scale(${api.k})`; };
  api.fit = (anim = true) => {
    const cw = host.clientWidth, ch = host.clientHeight;
    api.k = Math.min((cw - 40) / api.W, (ch - 40) / api.H, 1);
    api.k = Math.max(api.k, 0.25);
    api.tx = (cw - api.W * api.k) / 2; api.ty = Math.max(12, (ch - api.H * api.k) / 2);
    apply(anim);
  };
  api.zoom = (f, cx = host.clientWidth / 2, cy = host.clientHeight / 2, anim = true) => {
    const k2 = Math.min(2.2, Math.max(0.2, api.k * f));
    api.tx = cx - (cx - api.tx) * (k2 / api.k); api.ty = cy - (cy - api.ty) * (k2 / api.k); api.k = k2; apply(anim);
  };
  api.center = (id) => {
    const p = api.pos[id]; if (!p) return;
    api.k = Math.max(api.k, 0.85);
    api.tx = host.clientWidth / 2 - (p.x + p.w / 2) * api.k; api.ty = host.clientHeight / 2 - (p.y + p.h / 2) * api.k; apply(true);
  };
  host.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = host.getBoundingClientRect();
    if (e.ctrlKey || e.metaKey || Math.abs(e.deltaY) > Math.abs(e.deltaX) && !e.shiftKey) api.zoom(Math.exp(-e.deltaY * 0.0016), e.clientX - r.left, e.clientY - r.top, false);
    else { api.tx -= e.deltaX; api.ty -= e.deltaY; apply(false); }
  }, {passive: false});
  let start = null;
  host.addEventListener("pointerdown", (e) => { if (e.button !== 0) return; start = {x: e.clientX, y: e.clientY, tx: api.tx, ty: api.ty}; api.dragged = false; });
  window.addEventListener("pointermove", (e) => {
    if (!start) return;
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (!api.dragged && Math.hypot(dx, dy) < 4) return;
    api.dragged = true; host.classList.add("panning");
    api.tx = start.tx + dx; api.ty = start.ty + dy; apply(false);
  });
  window.addEventListener("pointerup", () => { start = null; host.classList.remove("panning"); setTimeout(() => (api.dragged = false)); });
  api.start = () => { // readable first view: at least 75% scale, anchored to the top-left of the content
    const cw = host.clientWidth, ch = host.clientHeight;
    const fitK = Math.min((cw - 40) / api.W, (ch - 40) / api.H, 1);
    if (fitK >= 0.6) return api.fit(false);
    api.k = Math.min(1, Math.max(0.75, (cw - 40) / api.W));
    api.tx = Math.max(12, (cw - api.W * api.k) / 2); api.ty = 8; apply(false);
  };
  requestAnimationFrame(() => api.start());
}

// Map with chrome (controls + legend) for embedding in detail pages.
function miniMap(g, {height} = {}) {
  const id = "m" + Math.random().toString(36).slice(2, 8);
  setTimeout(() => {
    const host = document.getElementById(id); if (!host) return;
    renderGraph(host, g, {fitWidth: true, gapX: 56, nodeH: 44, maxColW: 260});
  });
  return `<div class="gwrap static" id="${id}" style="${height ? `height:${height}px` : ""}"></div>`;
}
const LEGEND = `<div class="glegend">${["gap", "partial", "unverified", "met"].map((s) => st(s)).join("")}<span class="faint">Hover a node to trace its lineage</span></div>`;
