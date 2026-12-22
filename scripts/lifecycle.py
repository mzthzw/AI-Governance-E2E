"""Life after the first review: baselines, what changed since, incidents and what is due.

A review is signed off against three things that keep moving:

  * the code: the target's git commit (plus uncommitted files), or content hashes for a plain folder
  * the knowledge base: provisions, controls, jurisdiction entries, full legal texts and their triage
  * the calendar: obligations that start applying, the review cycle, incident reporting deadlines

`aigov publish` records the first two in reviews/<slug>/baseline.json (a copy goes into the snapshot).
`aigov update` compares the system with its baseline and turns the difference into one scoped
re-check: the coding agent reads the changed files and the changed law, not the whole code base.
When that re-check is done the baseline moves forward, so the next update starts from there.

`aigov due` lists what needs attention across the registry: reviews past their cycle, reports owed
for incidents, obligations about to apply, changed code or law, stale test runs.
"""
from __future__ import annotations

import copy
import datetime as dt
import difflib
import hashlib
import re
import json
import subprocess
from pathlib import Path

import yaml

import ai_inventory
import build_review
import kb as kbmod
import system as sysm

ROOT = kbmod.ROOT
DEFAULT_REVIEW_DAYS = 365
STAGES = ["pre-production", "pilot", "production", "retired"]
KINDS = {
    "serious-incident": "Serious incident (death, serious harm to health, critical infrastructure disruption, fundamental-rights infringement, serious property or environmental harm)",
    "personal-data-breach": "Personal data breach",
    "security-incident": "Security incident (compromise of the system, its data or infrastructure)",
    "exploited-vulnerability": "Actively exploited vulnerability",
    "critical-safety-incident": "Critical safety incident (frontier model)",
    "harmful-output": "Harmful, discriminatory or misleading output",
    "malfunction": "Malfunction or unexpected behaviour",
    "other": "Other",
}
FLAGS = {
    "death": "A person may have died as a result",
    "widespread": "Widespread infringement (several Member States or many people)",
    "critical-infrastructure": "Serious and irreversible disruption of critical infrastructure",
    "high-risk-to-individuals": "Likely to result in a high risk to the people affected",
    "imminent-risk": "Imminent risk of death or serious physical injury",
    "over-500-in-a-state": "More than 500 residents of one US state affected",
}
INC_SEVERITIES = ["critical", "high", "medium", "low"]


def today() -> dt.date:
    return dt.date.today()


def _h(b: bytes, n: int = 16) -> str:
    return hashlib.sha256(b).hexdigest()[:n]


def _hj(obj, n: int = 16) -> str:
    return _h(json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False).encode(), n)


def _git(cwd: Path, *args, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=timeout)


def _date(v) -> dt.date | None:
    if not v:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _when(v) -> dt.datetime | None:
    """An ISO date or date-time; a bare date means the start of that day."""
    if not v:
        return None
    s = str(v).strip().replace(" ", "T")
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return t.replace(tzinfo=None)


# --------------------------------------------------------------------------- knowledge-base fingerprint

_FILE_HASH: dict = {}


def _files_hash(paths: list[Path]) -> str:
    key = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in paths if p.exists())
    if key not in _FILE_HASH:
        h = hashlib.sha256()
        for p in paths:
            if p.exists():
                h.update(p.read_bytes())
        _FILE_HASH[key] = h.hexdigest()[:16]
    return _FILE_HASH[key]


def manifest() -> list[dict]:
    out = []
    man = ROOT / "laws" / "manifest.yaml"
    if not man.exists():
        return out
    for f in [man] + sorted((ROOT / "laws" / "manifest.d").glob("*.yaml")):
        out += (yaml.safe_load(f.read_text()) or {}).get("instruments") or []
    return out


_RULES: dict = {}


def incident_rules() -> list[dict]:
    p = ROOT / "requirements" / "incident-reporting.yaml"
    if not p.exists():
        return []
    k = p.stat().st_mtime_ns
    if _RULES.get("k") != k:
        _RULES.update(k=k, rules=(yaml.safe_load(p.read_text()) or {}).get("rules") or [])
    return _RULES["rules"]


def kb_commit() -> dict:
    paths = ["jurisdictions", "requirements", "controls", "laws"]
    try:
        c = _git(ROOT, "log", "-1", "--format=%H %cs", "--", *paths, timeout=20).stdout.split()
        dirty = bool(_git(ROOT, "status", "--porcelain", "--", *paths, timeout=20).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return {}
    return {"commit": c[0][:12] if c else "", "date": c[1] if len(c) > 1 else "", "uncommitted_changes": dirty}


def _prov_view(p: dict) -> dict:
    v = {k: p.get(k) for k in ("instrument", "ref", "title", "obligation", "mandatory", "applies_if", "requires", "roles", "controls", "verify")}
    v["applies_from"] = p["applies_from"].isoformat() if p.get("applies_from") else None
    return v


def unit_hashes(inst_ids: list[str]) -> dict[str, dict[str, str]]:
    """Per article of each full legal text: a hash of its text and its triage rule."""
    out = {}
    for inst in kbmod.load_laws(with_text=True):
        if inst["id"] not in inst_ids:
            continue
        texts = kbmod.unit_texts(inst)
        out[inst["id"]] = {n["id"]: _hj([texts.get(n["id"]), eff], 10) for n, _p, eff, _o in kbmod.walk_units(inst)}
    return out


def fingerprint(kb, in_scope: list[str], units: bool = False) -> dict:
    """What a review of these jurisdictions depends on in the knowledge base, hashed so a later
    knowledge base can be compared with it."""
    regs = {}
    for rid in in_scope:
        e = kb.regimes.get(rid)
        if not e:
            continue
        f = ROOT / e["file"] if e.get("file") else None
        regs[rid] = {"status": e.get("status"), "last_verified": str(e.get("last_verified") or ""),
                     "confidence": e.get("confidence"),
                     "hash": _hj(e, 8) + (_files_hash([f])[:8] if f and f.is_file() else "")}
    provs = {p["id"]: _prov_view(p) for p in kb.provisions if p["regime"] in in_scope}
    cids = sorted({c for p in provs.values() for c in p["controls"]})
    controls = {c: _hj(kb.controls[c], 12) for c in cids if c in kb.controls}
    laws = {}
    for m in manifest():
        d = ROOT / "laws" / m["id"]
        if m.get("regime") in in_scope and (d / "tree.json").exists():
            laws[m["id"]] = _files_hash([d / "tree.json", d / "triage.yaml"])
    rules = {r["id"]: _hj(r, 12) for r in incident_rules() if r.get("regime") in in_scope}
    fp = {"kb": kb_commit(), "jurisdictions": list(in_scope), "regimes": regs, "provisions": provs, "controls": controls,
          "laws": laws, "incident_rules": rules}
    fp["digest"] = _hj({k: fp[k] for k in ("regimes", "provisions", "controls", "laws", "incident_rules")}, 12)
    if units:
        fp["units"] = unit_hashes(list(laws))
    return fp


# --------------------------------------------------------------------------- the code under review

def _in_scope(path: str, inc, exc) -> bool:
    parts = path.split("/")
    if any(p in ai_inventory.SKIP_DIRS for p in parts[:-1]):
        return False
    return ai_inventory.in_scope(path, inc or None, exc or None)


def _sha_file(p: Path) -> str:
    try:
        st = p.stat()
        if st.st_size > 8 * 1024 * 1024:
            return f"size:{st.st_size}"
        return _h(p.read_bytes(), 12)
    except OSError:
        return "missing"


MAX_LINE_FILE = 20000   # longer files are compared as a whole
MAX_LINES = 1_500_000   # line fingerprints kept per baseline, in total


def _line_hashes(p: Path) -> list[str] | None:
    try:
        b = p.read_bytes()
    except OSError:
        return None
    if b"\0" in b[:4096]:
        return None
    lines = b.splitlines()
    if len(lines) > MAX_LINE_FILE:
        return None
    return [hashlib.blake2s(x.rstrip(), digest_size=3).hexdigest() for x in lines]


def _git_root(t: Path) -> Path | None:
    base = t if t.is_dir() else t.parent
    try:
        r = _git(base, "rev-parse", "--show-toplevel", timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    top = Path(r.stdout.strip()).resolve()
    return None if top == ROOT.resolve() else top


def code_state(data: dict) -> dict | None:
    """The state of the scoped code: git HEAD plus uncommitted files (with content hashes), or content
    hashes of every scoped file for a folder that is not its own git repository."""
    t = sysm.target_path(data)
    if not t:
        return None
    inc, exc = sysm.scope_of(data)
    if _git_root(t):
        cwd = t if t.is_dir() else t.parent
        head = _git(cwd, "rev-parse", "HEAD").stdout.strip()
        dirty = set(_git(cwd, "diff", "--name-only", "--relative", "HEAD").stdout.split("\n"))
        dirty |= set(_git(cwd, "ls-files", "--others", "--exclude-standard").stdout.split("\n"))
        files = {p: _sha_file(cwd / p) for p in sorted(x for x in dirty if x) if _in_scope(p, inc, exc)}
        return {"kind": "git", "head": head, "dirty": files}
    files, lines, total = {}, {}, 0
    cands = [(t.name, t)] if t.is_file() else [(p.relative_to(t).as_posix(), p) for p in sorted(t.rglob("*")) if p.is_file()]
    for rel, p in cands:
        if ".git" in rel.split("/") or not _in_scope(rel, inc, exc):
            continue
        files[rel] = _sha_file(p)
        lh = _line_hashes(p) if total < MAX_LINES else None
        if lh is not None:
            lines[rel] = lh
            total += len(lh)
        if len(files) > 50000:
            break
    # line fingerprints let `aigov update` tell which lines changed, so only evidence on those lines is re-checked
    return {"kind": "files", "files": files, "lines": lines}


def code_changes(data: dict, base: dict | None) -> dict:
    """Files in scope that changed since the baseline: [{path, change}] with change added | modified | deleted | renamed."""
    meta = data["meta"]
    t = sysm.target_path(data)
    if not t:
        return {"available": False, "reason": f"the target {meta.get('target') or '(not recorded)'} is not on this machine; "
                                              f"point the record at it with `aigov set <system> --target PATH`"}
    inc, exc = sysm.scope_of(data)
    cur = code_state(data)
    note = ""
    if not base:
        c = str(meta.get("commit") or "")
        if cur and cur["kind"] == "git" and c and _git(t if t.is_dir() else t.parent, "cat-file", "-e", c + "^{commit}").returncode == 0:
            base = {"kind": "git", "head": c, "dirty": {}}
            note = f"No baseline recorded yet; comparing with the commit noted when the review started ({c[:10]})."
        else:
            return {"available": False, "reason": "no baseline yet: publish the review (`aigov publish`) to record what was reviewed"}
    if not cur or cur["kind"] != base.get("kind"):
        return {"available": False, "reason": "the target is no longer the same kind of source (git repository or folder) as when it was reviewed"}
    out: dict[str, dict] = {}
    if cur["kind"] == "git":
        cwd = t if t.is_dir() else t.parent
        bh = base.get("head") or ""
        if _git(cwd, "cat-file", "-e", bh + "^{commit}").returncode != 0:
            return {"available": False, "reason": f"the reviewed commit {bh[:10]} is not in this clone; fetch it, then run update again"}
        diff = _git(cwd, "diff", "--name-status", "--relative", "-M", bh).stdout
        for line in diff.splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            code = parts[0][:1]
            if code == "R" and len(parts) == 3:
                out[parts[2]] = {"path": parts[2], "change": "renamed", "from": parts[1]}
            else:
                out[parts[1]] = {"path": parts[1], "change": {"A": "added", "D": "deleted"}.get(code, "modified")}
        for p in _git(cwd, "ls-files", "--others", "--exclude-standard").stdout.split("\n"):
            if p and p not in out:
                out[p] = {"path": p, "change": "added"}
        # files that were uncommitted at review time and are still in the reviewed state are not changes
        for p, h in (base.get("dirty") or {}).items():
            now = cur["dirty"].get(p) or _sha_file(cwd / p)
            if now == h:
                out.pop(p, None)
            elif p not in out:
                out[p] = {"path": p, "change": "deleted" if now == "missing" else "modified"}
        # changed line ranges, numbered as in the reviewed version
        hunks: dict[str, list] = {}
        fpath = None
        for line in _git(cwd, "diff", "-U0", "--relative", "-M", bh).stdout.splitlines():
            if line.startswith("--- "):
                fpath = line[6:] if line.startswith("--- a/") else None
            elif line.startswith("+++ ") and fpath is None:
                fpath = line[6:] if line.startswith("+++ b/") else None
            elif line.startswith("@@") and fpath:
                m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
                if m:
                    hunks.setdefault(fpath, []).append([int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1),
                                                        int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)])
        for p, f in out.items():
            if f["change"] == "modified" and p in hunks and p not in (base.get("dirty") or {}):
                f["hunks"] = hunks[p]
        head = cur["head"][:10] + (" + uncommitted changes" if cur["dirty"] else "")
        basel = bh[:10]
    else:
        bf, cf = base.get("files") or {}, cur["files"]
        for p in sorted(set(bf) | set(cf)):
            if p not in cf:
                out[p] = {"path": p, "change": "deleted"}
            elif p not in bf:
                out[p] = {"path": p, "change": "added"}
            elif bf[p] != cf[p]:
                out[p] = {"path": p, "change": "modified"}
                old, new = (base.get("lines") or {}).get(p), cur["lines"].get(p)
                if old is not None and new is not None:
                    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
                    out[p]["hunks"] = [[i1 + 1, i2 - i1, j1 + 1, j2 - j1] for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]
        head, basel = "working folder", "file fingerprints"
    files = sorted((f for f in out.values() if _in_scope(f["path"], inc, exc)), key=lambda f: f["path"])
    return {"available": True, "kind": cur["kind"], "base": basel, "head": head, "files": files, "note": note,
            "target": str(t), "diff_command": _diff_command(t, cur["kind"], base)}


def _diff_command(t: Path, kind: str, base: dict) -> str:
    if kind == "git":
        return f"git -C {t if t.is_dir() else t.parent} diff {str(base.get('head', ''))[:12]} -- <path>"
    return ""


def _file_of(ref: str) -> str:
    return str(ref or "").split(":")[0].strip().lstrip("./").replace("\\", "/")


def _same(a: str, b: str) -> bool:
    if not a or not b:
        return False
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def _lines_of(ref: str) -> list[tuple[int, int]] | None:
    """'a.py:12', 'a.py:12-20' or 'a.py:27,41-42' -> [(12, 12)], [(12, 20)], [(27, 27), (41, 42)]."""
    m = re.search(r":\s*([\d\s,–-]+)$", str(ref or ""))
    if not m:
        return None
    out = []
    for part in m.group(1).split(","):
        nums = [int(x) for x in re.findall(r"\d+", part)]
        if nums:
            out.append((nums[0], nums[-1]))
    return out or None


def _touches(f: dict, ref: str, window: int = 3, body: int = 0) -> bool:
    """Whether a change to file f touches the lines a reference cites (body: lines after a single-line
    reference that still belong to it, e.g. a function body). Without line numbers on either side, any
    change to the file counts."""
    if f["change"] != "modified" or "hunks" not in f:
        return True
    rs = _lines_of(ref)
    if not rs:
        return True
    for a, b in rs:
        lo, hi = a - window, b + window + (body if a == b and len(rs) == 1 else 0)
        if any(h[0] <= hi and h[0] + max(h[1], 1) - 1 >= lo for h in f["hunks"]):
            return True
    return False


def map_changes(data: dict, files: list[dict]) -> dict:
    """Which components, controls and findings rest on the changed lines. A control is re-checked when
    the lines its evidence cites changed (or the file was added, deleted or renamed); a control whose
    evidence is elsewhere in a changed file is listed as 'same file', for the agent to look at only if
    the diff touches it."""
    by_path = {}
    for f in files:
        by_path[f["path"]] = f
        if f.get("from"):
            by_path[f["from"]] = {**f, "change": "renamed"}

    def hits(ref: str, body: int = 0) -> tuple[bool, bool]:
        fp = _file_of(ref)
        fs = [f for p, f in by_path.items() if _same(fp, p)]
        if not fs:
            return False, False
        return True, any(_touches(f, ref, body=body) for f in fs)

    deleted = {f["path"] for f in files if f["change"] == "deleted"} | {f["from"] for f in files if f.get("from")}
    comps, strong_comp = [], set()
    for c in data.get("components", []):
        inf, strong = hits(c.get("location", ""), body=10)
        if inf:
            comps.append({"id": c["id"], "name": c["name"], "location": c.get("location", ""), "lines_changed": strong})
            if strong:
                strong_comp.add(c["id"])
    controls, same_file, gone = {}, {}, {}
    for c in data.get("controls", []):
        ev = [e for e in c.get("evidence", []) if e.get("kind") in ("code", "config")]
        strong = [e["ref"] for e in ev if hits(e.get("ref"))[1]]
        weak = [e["ref"] for e in ev if hits(e.get("ref"))[0] and e["ref"] not in strong]
        via = [k for k in c.get("components", []) if k in strong_comp]
        if strong or via:
            controls[c["id"]] = {"id": c["id"], "status": c.get("status"), "evidence": strong, "components": via}
        elif weak:
            same_file[c["id"]] = {"id": c["id"], "status": c.get("status"), "evidence": weak}
        lost = [e["ref"] for e in ev if any(_same(_file_of(e.get("ref")), d) for d in deleted)]
        if lost and c.get("status") in ("met", "partial"):
            gone[c["id"]] = lost
    findings = []
    for f in data.get("findings", []):
        hs = [hits(e.get("ref")) for e in f.get("evidence", [])]
        if any(h[1] for h in hs) or set(f.get("components", [])) & strong_comp:
            findings.append({"id": f["id"], "title": f["title"], "status": f.get("status", "open"), "controls": f.get("controls", [])})
            for cid in f.get("controls", []):
                if cid not in controls:
                    same_file.pop(cid, None)
                    controls[cid] = {"id": cid, "status": next((c.get("status") for c in data.get("controls", []) if c["id"] == cid), "not-assessed"),
                                     "evidence": [], "components": [], "via_finding": f["id"]}
    # changed lines no record points at: new code the last review has not seen
    refs: dict[str, list] = {}
    for c in data.get("components", []):
        refs.setdefault(_file_of(c.get("location", "")), []).append((c.get("location", ""), 10))
    for c in data.get("controls", []) + data.get("findings", []):
        for e in c.get("evidence", []):
            refs.setdefault(_file_of(e.get("ref")), []).append((e.get("ref"), 0))
    unmapped, uncovered = [], []
    for f in files:
        rs = [r for k, v in refs.items() if k and _same(f["path"], k) for r in v]
        if not rs:
            unmapped.append(f["path"])
        elif f["change"] == "modified" and f.get("hunks"):
            lone = [h for h in f["hunks"] if not any(_touches({**f, "hunks": [h]}, r, body=b) for r, b in rs)]
            if lone:
                uncovered.append({"path": f["path"], "hunks": lone})
    return {"components": comps, "controls": sorted(controls.values(), key=lambda c: c["id"]),
            "same_file": sorted(same_file.values(), key=lambda c: c["id"]), "findings": findings,
            "evidence_deleted": gone, "unmapped": unmapped, "uncovered": uncovered}


def scan_changes(data: dict, files: list[dict], kb) -> dict:
    """Run the scanner on the changed files only: new capabilities, risky patterns and profile tags."""
    t = sysm.target_path(data)
    live = [f["path"] for f in files if f["change"] != "deleted"]
    if not t or not live or not t.is_dir():
        return {"files_scanned": 0, "new_tags": {}, "red_flags": [], "signals": []}
    _inc, exc = sysm.scope_of(data)
    rep = ai_inventory.build_report(t, 2, live[:400], exc or None)
    tags = set(data.get("profile", {}).get("tags", []))
    new = {k: v for k, v in rep["inferred_tags"].items() if k not in tags}
    byp = {f["path"]: f for f in files}

    def fresh(ex) -> bool:  # the hit is in a new file or on a changed line (numbered as now)
        f = byp.get(ex["file"])
        if not f or f["change"] != "modified" or "hunks" not in f:
            return True
        return any(len(h) > 2 and h[2] <= ex["line"] <= h[2] + max(h[3], 1) - 1 for h in f["hunks"])

    sig = []
    for cat, items in rep["signals"].items():
        for it in items:
            exs = [e for e in it["examples"] if fresh(e)]
            if it["examples"] and not exs:
                continue
            ex = exs[0] if exs else None
            sig.append({"category": cat, "rule": it["rule"], "label": it["label"], "where": f"{ex['file']}:{ex['line']}" if ex else ""})
    rf = [s for s in sig if s["category"] == "red_flag"]
    suggested = sorted(set(ai_inventory.applicable_controls(set(new)) or []) - {c["id"] for c in data.get("controls", [])}) if new else []
    return {"files_scanned": rep["files_scanned"], "new_tags": new, "red_flags": rf,
            "signals": [s for s in sig if s["category"] != "red_flag"][:40], "suggested_controls": [c for c in suggested if c in kb.controls]}


# --------------------------------------------------------------------------- the knowledge base

def _appl(view: dict, tags: set, roles: set, on: dt.date) -> str:
    p = dict(view)
    p["applies_from"] = _date(view.get("applies_from"))
    for k in ("applies_if", "requires", "roles"):
        p[k] = p.get(k) or []
    return kbmod.applicability(p, tags, roles, on)[0]


def kb_changes(data: dict, kb, base_fp: dict | None, ds: dict, units: bool = True) -> dict:
    """What changed in the knowledge base since the baseline, limited to what bears on this system."""
    if not base_fp:
        return {"available": False, "reason": "no baseline yet: publish the review to record the knowledge base it used"}
    in_scope = kb.resolve_jurisdictions(data["meta"].get("jurisdictions", []))
    cur = fingerprint(kb, in_scope, units=False)
    tags, roles = set(data["profile"].get("tags", [])), set(data["profile"].get("roles", []))
    on = today()
    res = {"available": True, "since": base_fp.get("kb", {}), "now": cur["kb"], "digest_changed": cur["digest"] != base_fp.get("digest"),
           "provisions": [], "regimes": [], "controls": [], "laws": [], "articles": [], "incident_rules": [], "jurisdictions_added": []}
    res["jurisdictions_added"] = [j for j in in_scope if j not in (base_fp.get("jurisdictions") or in_scope)]
    if not res["digest_changed"]:
        return res
    bp, cp = base_fp.get("provisions", {}), cur["provisions"]
    used = {c["id"] for c in ds["controls"]}
    for pid in sorted(set(bp) | set(cp)):
        old, new = bp.get(pid), cp.get(pid)
        if old == new or (old is None and pid.split("/")[0] in res["jurisdictions_added"]):
            continue
        before = _appl(old, tags, roles, on) if old else "not-applicable"
        after = _appl(new, tags, roles, on) if new else "not-applicable"
        if before == "not-applicable" and after == "not-applicable":
            continue
        v = new or old
        fields = sorted(k for k in set(old or {}) | set(new or {}) if (old or {}).get(k) != (new or {}).get(k)) if old and new else []
        res["provisions"].append({"id": pid, "regime": pid.split("/")[0], "ref": v.get("ref"), "title": v.get("title"),
                                  "change": "added" if not old else "removed" if not new else "changed", "fields": fields,
                                  "applicability": [before, after], "controls": (new or old).get("controls", []),
                                  "applies_from": (new or old).get("applies_from")})
    for rid, e in cur["regimes"].items():
        o = (base_fp.get("regimes") or {}).get(rid)
        if not o or o == e:
            continue
        what = [f"{k} {o.get(k) or '—'} → {e.get(k) or '—'}" for k in ("status", "last_verified", "confidence") if o.get(k) != e.get(k)]
        res["regimes"].append({"id": rid, "changes": what or ["notes or checklist edited"]})
    for cid, h in cur["controls"].items():
        if cid in used and (base_fp.get("controls") or {}).get(cid) not in (None, h):
            res["controls"].append({"id": cid, "title": kb.controls[cid]["title"]})
    changed_laws = [i for i, h in cur["laws"].items() if (base_fp.get("laws") or {}).get(i) not in (None, h)]
    new_laws = [i for i in cur["laws"] if i not in (base_fp.get("laws") or {})]
    arts = {a["id"]: a for a in ds.get("articles", [])}
    bu = base_fp.get("units") or {}
    cu = unit_hashes(changed_laws + new_laws) if units and (changed_laws or new_laws) and bu else {}
    for inst in changed_laws + new_laws:
        entry = {"id": inst, "change": "added" if inst in new_laws else "changed", "units": None}
        if inst in cu:
            old_u, new_u = bu.get(inst, {}), cu[inst]
            ch = [n for n in new_u if old_u.get(n) != new_u[n]]
            gone = [n for n in old_u if n not in new_u]
            entry["units"] = len(ch) + len(gone)
            for n in ch:
                a = arts.get(f"{inst}#{n}")
                if a and a["state"] in ("applies", "upcoming", "needs-decision"):
                    res["articles"].append({"id": a["id"], "ref": a["ref"], "title": a["title"], "state": a["state"], "status": a["status"],
                                            "change": "added" if n not in old_u else "changed", "controls": a.get("controls", [])})
        res["laws"].append(entry)
    for rid, h in cur["incident_rules"].items():
        if (base_fp.get("incident_rules") or {}).get(rid) != h:
            res["incident_rules"].append(rid)
    return res


def time_changes(ds: dict, since: dt.date | None) -> list[dict]:
    """Obligations that started to apply after the last review."""
    if not since:
        return []
    out = []
    for p in ds["provisions"]:
        af = _date(p.get("applies_from"))
        if p["applicability"] == "applicable" and af and af > since:
            out.append({"id": p["id"], "regime": p["regime"], "ref": p["ref"], "title": p["title"], "applies_from": p["applies_from"],
                        "status": p["status"], "mandatory": p["mandatory"], "controls": p["controls"]})
    for a in ds.get("articles", []):
        af = _date(a.get("applies_from"))
        if a["state"] == "applies" and af and af > since:
            out.append({"id": a["id"], "regime": a["regime"], "ref": a["ref"], "title": a["title"], "applies_from": a["applies_from"],
                        "status": a["status"], "mandatory": True, "controls": a.get("controls", []), "article": True})
    return out


# --------------------------------------------------------------------------- baselines

def baseline_path(s) -> Path:
    return s.dir / "baseline.json"


def load_baseline(s) -> dict | None:
    p = baseline_path(s)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


def write_baseline(s, data: dict, kb, reason: str, snapshot: str | None = None, code: dict | None = None,
                   keep_snapshot: bool = True) -> dict:
    old = load_baseline(s) or {}
    in_scope = kb.resolve_jurisdictions(data["meta"].get("jurisdictions", []))
    b = {"at": sysm.now(), "by": sysm.actor(), "reason": reason, "as_of": today().isoformat(),
         "snapshot": snapshot or (old.get("snapshot") if keep_snapshot else None),
         "code": code if code is not None else code_state(data), "kb": fingerprint(kb, in_scope, units=True)}
    baseline_path(s).write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return b


def working_dataset(data: dict, kb, on: dt.date | None = None) -> dict:
    """The living assessment built as of today, so obligations start applying when their date comes."""
    d = copy.deepcopy(data)
    d["meta"]["as_of"] = (on or today()).isoformat()
    return build_review.build_dataset(d, kb)


# --------------------------------------------------------------------------- the update plan

def plan(s, kb=None, scan: bool = True, units: bool = True, ds: dict | None = None) -> dict:
    """Everything that changed since the system was last reviewed, and the scoped re-check that covers it."""
    kb = kb or kbmod.load()
    data = s.load()
    ds = ds or working_dataset(data, kb)
    base = load_baseline(s)
    since = _date((base or {}).get("as_of")) or _date(data["meta"].get("review_date"))
    code = code_changes(data, (base or {}).get("code"))
    if code.get("available") and code["files"]:
        code.update(map_changes(data, code["files"]))
        if scan:
            code["scan"] = scan_changes(data, code["files"], kb)
    law = kb_changes(data, kb, (base or {}).get("kb"), ds, units=units)
    newly = time_changes(ds, since)
    ctl = {c["id"]: c for c in ds["controls"]}

    recheck: dict[str, list[str]] = {}

    def want(cid, why):
        if cid in kb.controls:
            recheck.setdefault(cid, [])
            if why not in recheck[cid]:
                recheck[cid].append(why)

    for c in code.get("controls", []) if code.get("available") else []:
        if c.get("evidence"):
            want(c["id"], "cited lines changed: " + ", ".join(c["evidence"][:3]))
        if c.get("components"):
            want(c["id"], "component changed: " + ", ".join(c["components"][:3]))
        if c.get("via_finding"):
            want(c["id"], f"evidence of {c['via_finding']} changed")
    for cid in (code.get("evidence_deleted") or {}) if code.get("available") else []:
        want(cid, "evidence file deleted")
    for p in law.get("provisions", []) if law.get("available") else []:
        if p["applicability"][1] != "not-applicable":
            for cid in p["controls"]:
                want(cid, f"{p['ref']} {p['change']}")
    for a in law.get("articles", []) if law.get("available") else []:
        if a["state"] != "needs-decision":
            for cid in a.get("controls", []):
                want(cid, f"{a['ref']} text or triage changed")
    for cid in [c["id"] for c in law.get("controls", [])] if law.get("available") else []:
        want(cid, "control requirement changed")
    for n in newly:
        if n["status"] not in ("met", "n/a"):
            for cid in n["controls"]:
                if ctl.get(cid, {}).get("status") != "met":
                    want(cid, f"{n['ref']} applies since {n['applies_from']}")
    decide = [a for a in law.get("articles", []) if a["state"] == "needs-decision"] if law.get("available") else []
    sc = code.get("scan") or {}
    paths = [f["path"] for f in code.get("files", []) if f["change"] != "deleted"] if code.get("available") else []
    if not paths and recheck:
        comps = {c["id"]: c for c in data.get("components", [])}
        locs = {_file_of(comps[k]["location"]) for cid in recheck for k in (ctl.get(cid) or {}).get("components", []) if k in comps and comps[k].get("location")}
        paths = sorted(x for x in locs if x)
    lc = lifecycle(s, data)
    compared = bool(code.get("available") or law.get("available") or newly)
    items = bool(recheck or decide or sc.get("new_tags") or (code.get("available") and code.get("files"))
                 or (law.get("available") and (law["provisions"] or law["laws"] or law["regimes"] or law["controls"] or law["incident_rules"])) or newly)
    return {"system": s.slug, "since": since.isoformat() if since else None, "baseline": {k: (base or {}).get(k) for k in ("at", "by", "reason", "snapshot", "as_of")} if base else None,
            "lifecycle": lc, "code": code, "law": law, "newly_applicable": newly,
            "recheck": [{"id": c, "title": kb.controls[c]["title"], "status": (ctl.get(c) or {}).get("status", "not-assessed"), "why": w} for c, w in sorted(recheck.items())],
            "decide": decide, "paths": paths, "compared": compared, "nothing": compared and not items}


def queue_update(s, p: dict, source: str, note: str = "", paths: list[str] | None = None) -> dict:
    code, law, sc = p["code"], p["law"], p["code"].get("scan") or {}
    delta = {
        "since": p["since"], "snapshot": (p.get("baseline") or {}).get("snapshot"),
        "code": {k: code.get(k) for k in ("base", "head", "diff_command", "target")} if code.get("available") else {"unavailable": code.get("reason")},
        "files": code.get("files", [])[:300] if code.get("available") else [],
        "unmapped": code.get("unmapped", [])[:100], "uncovered": code.get("uncovered", [])[:100],
        "same_file": [c["id"] for c in code.get("same_file", [])], "evidence_deleted": code.get("evidence_deleted", {}),
        "signals": [x for x in sc.get("signals", []) if x["category"] not in ("personal_data", "domain", "governance")][:30],
        "new_tags": sc.get("new_tags", {}), "red_flags": sc.get("red_flags", [])[:20], "suggested_controls": sc.get("suggested_controls", []),
        "provisions": law.get("provisions", []) if law.get("available") else [],
        "articles": law.get("articles", []) if law.get("available") else [],
        "laws": law.get("laws", []) if law.get("available") else [],
        "regimes": law.get("regimes", []) if law.get("available") else [],
        "newly_applicable": p["newly_applicable"], "decide": [a["id"] for a in p["decide"]],
        "why": {c["id"]: c["why"] for c in p["recheck"]},
    }
    return s.add_request("update", {"controls": [c["id"] for c in p["recheck"]]}, paths if paths is not None else p["paths"],
                         note, source=source, extra={"delta": delta})


def after_update(s, r: dict) -> None:
    """An update request finished: what it covered is now the reviewed state."""
    kb = kbmod.load()
    write_baseline(s, s.load(), kb, f"update {r['id']}")


def delta_brief(s, r: dict) -> list[str]:
    """The 'what changed' section of an update request's brief."""
    d = r.get("delta") or {}
    sid = s.slug or str(s.apath)
    L = ["## What changed since the last review", "",
         f"Last reviewed: {d.get('since') or 'unknown'}" + (f" (snapshot {d['snapshot']})" if d.get("snapshot") else "") + ". "
         "Review only these changes: the rest of the code base was reviewed then and has not changed.", ""]
    c = d.get("code") or {}
    if c.get("unavailable"):
        L += [f"- Code: not compared ({c['unavailable']}).", ""]
    elif d.get("files"):
        L += [f"### Code: {len(d['files'])} file(s) changed in scope ({c.get('base')} → {c.get('head')})", ""]
        if c.get("diff_command"):
            L += [f"Read each change as a diff rather than the whole file: `{c['diff_command']}`", ""]
        for f in d["files"][:80]:
            rng = ", ".join((f"{h[2]}-{h[2] + h[3] - 1}" if h[3] > 1 else str(h[2])) if h[3] else f"after {h[2] - 1}"
                            for h in f.get("hunks", [])[:10] if len(h) > 2)
            L.append(f"- {f['change']}: `{f['path']}`" + (f" (was `{f['from']}`)" if f.get("from") else "")
                     + (f": lines {rng} changed" if rng else "") + (" (read the file as it is now; removed lines are not shown)" if rng and not c.get("diff_command") else ""))
        if len(d["files"]) > 80:
            L.append(f"- … and {len(d['files']) - 80} more (see `aigov update {sid}`)")
        L.append("")
        if d.get("unmapped") or d.get("uncovered"):
            L += ["New code that no component or evidence points at yet. Check whether it adds a capability, tool, model or data flow; "
                  "if it does, add a component (with `connects_to`) in assessment.json and assess the controls it engages:", ""]
            L += [f"- `{u}` (whole file)" for u in (d.get("unmapped") or [])[:30]]
            L += [f"- `{u['path']}` lines " + ", ".join(f"{h[2]}-{h[2] + max(h[3], 1) - 1}" for h in u["hunks"][:8] if len(h) > 2)
                  for u in (d.get("uncovered") or [])[:30]]
            L.append("")
        if d.get("same_file"):
            L += ["In the same files but on unchanged lines (look again only if the diff touches them): "
                  + ", ".join(d["same_file"]), ""]
        if d.get("signals"):
            L += ["The scanner saw these in the changed lines and new files:", ""]
            L += [f"- {x['label']}" + (f" (`{x['where']}`)" if x.get("where") else "") for x in d["signals"][:20]] + [""]
        if d.get("evidence_deleted"):
            L += ["Evidence that pointed at deleted files (the control's status rests on code that is gone):", ""]
            L += [f"- {cid}: {', '.join(refs)}" for cid, refs in d["evidence_deleted"].items()] + [""]
    else:
        L += ["- Code: no changes in scope.", ""]
    if d.get("new_tags") or d.get("red_flags"):
        L += ["### The scanner found new things in the changed files", ""]
        for t, why in (d.get("new_tags") or {}).items():
            L.append(f"- possible new profile tag `{t}`: {why}")
        for f in d.get("red_flags") or []:
            L.append(f"- red flag: {f['label']}" + (f" (`{f['where']}`)" if f.get("where") else ""))
        L += ["", f"Profile tags decide which laws apply. Confirm a tag before adding it, and preview the impact: "
              f"`./aigov set {sid} --tag TAG --preview`, then without --preview. Never add one you have not confirmed in the code.", ""]
        if d.get("suggested_controls"):
            L += [f"If the tags are confirmed, these controls become relevant: {', '.join(d['suggested_controls'])}.", ""]
    law = [x for x in d.get("provisions") or [] if x["applicability"][1] != "not-applicable"]
    if law or d.get("articles") or d.get("laws") or d.get("regimes"):
        L += ["### The law or the knowledge base changed", ""]
        for x in law:
            L.append(f"- {x['regime']} {x['ref']} {x['title']}: {x['change']}" + (f" ({', '.join(x['fields'])})" if x.get("fields") else "")
                     + (f"; now {x['applicability'][1]}" if x["applicability"][0] != x["applicability"][1] else ""))
        for a in (d.get("articles") or [])[:40]:
            L.append(f"- `{a['id']}` {a['ref']} {a['title']}: text or triage {a['change']} ({a['state']})")
        for l in d.get("laws") or []:
            if not l.get("units"):
                L.append(f"- full text `{l['id']}` {l['change']}" + (" (article-level comparison not available)" if l.get("units") is None else ""))
        for g in d.get("regimes") or []:
            L.append(f"- {g['id']}: {'; '.join(g['changes'])}")
        L.append("")
        if d.get("decide"):
            L += ["Articles that changed and need a reviewer decision (do not guess; put them to the user if the code cannot tell):", ""]
            L += [f"- `./aigov decide {sid} --article {a} --applies yes|no --rationale \"...\"`" for a in d["decide"][:30]] + [""]
    if d.get("newly_applicable"):
        L += ["### Obligations that started to apply since the last review", ""]
        for n in d["newly_applicable"][:30]:
            L.append(f"- {n['regime']} {n['ref']} {n['title']} (from {n['applies_from']}, currently {n['status']})")
        L.append("")
    if d.get("why"):
        L += ["### Why each control is in this re-check", ""]
        L += [f"- {cid}: {'; '.join(w)}" for cid, w in d["why"].items()] + [""]
    return L


# --------------------------------------------------------------------------- lifecycle and the review cycle

def snapshots(s) -> list[Path]:
    return sorted([p for p in s.dir.iterdir() if p.is_dir() and sysm.SNAP_RE.match(p.name)], key=lambda p: p.name) if s.in_registry else []


def lifecycle(s, data: dict) -> dict:
    lc = data["meta"].get("lifecycle") or {}
    snaps = snapshots(s)
    last = _date(snaps[-1].name[:10]) if snaps else None
    every = int(lc.get("review_every_days") or DEFAULT_REVIEW_DAYS)
    nxt = _date(lc.get("next_review")) or (last + dt.timedelta(days=every) if last else None)
    t = today()
    state = "never-published" if not last else "overdue" if nxt and nxt < t else "due-soon" if nxt and (nxt - t).days <= 30 else "ok"
    return {"stage": lc.get("stage") or "pre-production", "launched": lc.get("launched"), "review_every_days": every,
            "last_review": last.isoformat() if last else None, "next_review": nxt.isoformat() if nxt else None,
            "days_left": (nxt - t).days if nxt else None, "state": state, "set_next": bool(lc.get("next_review"))}


# --------------------------------------------------------------------------- incidents

def _rule_state(rule: dict, ds: dict) -> tuple[str | None, str | None, str | None]:
    prov = {p["id"]: p for p in ds.get("provisions", [])}
    arts = {a["id"]: a for a in ds.get("articles", [])}
    best, ref, af = None, None, None
    order = {"applies": 0, "to-confirm": 1, "upcoming": 2}
    for b in rule.get("basis", []):
        st, frm = None, None
        if "#" in b and b in arts:
            a = arts[b]
            st = {"applies": "applies", "upcoming": "upcoming", "needs-decision": "to-confirm"}.get(a["state"])
            frm, label = a.get("applies_from"), f"{a['inst']} {a['ref']}"
        elif b in prov:
            p = prov[b]
            st = {"applicable": "applies", "upcoming": "upcoming"}.get(p["applicability"])
            frm, label = p.get("applies_from"), f"{p['instrument']} {p['ref']}"
        if st and (best is None or order[st] < order[best]):
            best, ref, af = st, label, frm
    return best, ref, af


def incident_obligations(inc: dict, ds: dict, now: dt.datetime | None = None) -> list[dict]:
    now = now or dt.datetime.now()
    aware = _when(inc.get("aware")) or _when(inc.get("occurred"))
    kinds, flags = set(inc.get("kinds", [])), set(inc.get("flags", []))
    reps = inc.get("reports", [])
    out = []
    for rule in incident_rules():
        if not kinds & set(rule.get("kinds", [])):
            continue
        state, basis, af = _rule_state(rule, ds)
        if not state:
            continue
        for stg in rule.get("stages", []):
            if stg.get("when") and not flags & set(stg["when"]):
                continue
            rec = next((r for r in reversed(reps) if r["rule"] == rule["id"] and r.get("stage") in (None, stg["id"])), None)
            due = aware + dt.timedelta(hours=stg["hours"]) if aware and stg.get("hours") else None
            if rec:
                status = rec["status"]
            elif state == "upcoming" and af and aware and _date(af) > aware.date():
                status = "not-in-force"
            elif inc.get("status") == "closed":
                status = "closed"
            elif due:
                status = "overdue" if now > due else "due"
            else:
                status = "no-clock"
            out.append({"rule": rule["id"], "stage": stg["id"], "title": rule["title"], "stage_title": stg["title"], "regime": rule["regime"],
                        "to": stg.get("to") or rule.get("to", ""), "who": rule.get("who", ""), "text": stg.get("text", ""), "hours": stg.get("hours"),
                        "due": due.isoformat(timespec="minutes") if due else None, "status": status, "applies": state, "basis": basis,
                        "applies_from": af, "verify": bool(rule.get("verify")), "source": rule.get("source"),
                        "record": rec})
    return out


def incident_views(incs: list[dict], ds: dict) -> list[dict]:
    out = []
    for inc in incs:
        obs = incident_obligations(inc, ds)
        pending = [o for o in obs if o["status"] in ("due", "overdue") and o["due"]]
        out.append({**inc, "status": inc.get("status", "open"), "obligations": obs,
                    "overdue": sum(o["status"] == "overdue" for o in obs),
                    "next_due": min((o["due"] for o in pending), default=None)})
    return out


def new_incident(data: dict, title: str, kinds: list[str], aware: str, occurred: str | None = None, severity: str = "medium",
                 description: str = "", flags: list[str] | None = None, controls: list[str] | None = None,
                 components: list[str] | None = None, kb=None, who: str | None = None) -> dict:
    if not title.strip():
        raise ValueError("an incident needs a title")
    bad = [k for k in kinds if k not in KINDS]
    if not kinds or bad:
        raise ValueError(f"kind must be one or more of {', '.join(KINDS)}" + (f" (unknown: {', '.join(bad)})" if bad else ""))
    bad = [f for f in flags or [] if f not in FLAGS]
    if bad:
        raise ValueError(f"unknown flag(s) {', '.join(bad)}; use {', '.join(FLAGS)}")
    if not _when(aware):
        raise ValueError("--aware needs the date (and time, if known) your organisation became aware, e.g. 2026-12-04T09:30")
    if occurred and not _when(occurred):
        raise ValueError("--occurred must be an ISO date or date-time")
    if severity not in INC_SEVERITIES:
        raise ValueError(f"severity must be one of {', '.join(INC_SEVERITIES)}")
    kb = kb or kbmod.load()
    bad = [c for c in controls or [] if c not in kb.controls]
    if bad:
        raise ValueError(f"unknown control(s) {bad}")
    comp_ids = {c["id"] for c in data.get("components", [])}
    bad = [c for c in components or [] if c not in comp_ids]
    if bad:
        raise ValueError(f"unknown component(s) {bad}")
    incs = data.setdefault("incidents", [])
    iid = f"I-{max([int(i['id'][2:]) for i in incs] + [0]) + 1:03d}"
    inc = {"id": iid, "title": title.strip(), "kinds": kinds, "severity": severity, "aware": str(aware), "status": "open",
           "logged": sysm.now(), "logged_by": who or sysm.actor(), "reports": [], "notes": []}
    for k, v in (("occurred", occurred), ("description", description), ("flags", flags), ("controls", controls), ("components", components)):
        if v:
            inc[k] = v
    incs.append(inc)
    return inc


def _incident(data: dict, iid: str) -> dict:
    inc = next((i for i in data.get("incidents", []) if i["id"] == iid), None)
    if not inc:
        raise ValueError(f"no incident {iid}")
    return inc


def record_report(data: dict, iid: str, target: str, status: str = "reported", on: str | None = None, ref: str = "", note: str = "",
                  who: str | None = None) -> str:
    """target: RULE or RULE:STAGE. status: reported | not-required (needs a note saying why)."""
    inc = _incident(data, iid)
    rid, _, stage = target.partition(":")
    rule = next((r for r in incident_rules() if r["id"] == rid), None)
    if not rule:
        raise ValueError(f"unknown reporting rule {rid}; see requirements/incident-reporting.yaml")
    if stage and stage not in {s["id"] for s in rule.get("stages", [])}:
        raise ValueError(f"{rid} has no stage {stage}; stages: {', '.join(s['id'] for s in rule['stages'])}")
    if status not in ("reported", "not-required"):
        raise ValueError("status must be reported or not-required")
    if status == "not-required" and not note.strip():
        raise ValueError("say why no report is required (--note), e.g. 'breach unlikely to result in a risk: data was encrypted'")
    if on and not _when(on):
        raise ValueError("--on must be an ISO date or date-time")
    rec = {"rule": rid, "status": status, "at": sysm.now(), "by": who or sysm.actor()}
    if stage:
        rec["stage"] = stage
    if on:
        rec["on"] = on
    if ref:
        rec["ref"] = ref
    if note:
        rec["note"] = note
    inc.setdefault("reports", []).append(rec)
    return f"{iid}: {rid}{':' + stage if stage else ''} {status}" + (f" on {on}" if on else "")


def close_incident(data: dict, iid: str, note: str, ds: dict, force: bool = False, reopen: bool = False, who: str | None = None) -> str:
    inc = _incident(data, iid)
    if reopen:
        inc["status"] = "open"
        inc.setdefault("notes", []).append({"at": sysm.now(), "by": who or sysm.actor(), "note": ("Reopened. " + note).strip()})
        return f"{iid}: reopened"
    if not note.strip():
        raise ValueError("closing needs a note: the cause and what changed")
    open_obs = [o for o in incident_obligations(inc, ds) if o["status"] in ("due", "overdue", "no-clock")]
    if open_obs and not force:
        raise ValueError(f"{len(open_obs)} report(s) not recorded: " + ", ".join(f"{o['rule']}:{o['stage']}" for o in open_obs)
                         + ". Record each as reported or not-required, or close with --force")
    inc["status"] = "closed"
    inc["closed"] = sysm.now()
    inc.setdefault("notes", []).append({"at": sysm.now(), "by": who or sysm.actor(), "note": note})
    return f"{iid}: closed"


# --------------------------------------------------------------------------- what is due

LEVELS = ["overdue", "soon", "info"]


def due(s, data: dict | None = None, ds: dict | None = None, within: int = 60, code: bool = True, kb=None) -> list[dict]:
    kb = kb or kbmod.load()
    data = data or s.load()
    ds = ds or working_dataset(data, kb)
    sid = s.slug or str(s.apath)
    t = today()
    horizon = t + dt.timedelta(days=within)
    out = []

    def add(level, kind, title, date=None, detail="", command=""):
        out.append({"system": sid, "name": data["meta"]["system"], "level": level, "kind": kind, "title": title,
                    "date": date, "detail": detail, "command": command})

    lc = lifecycle(s, data)
    if lc["state"] == "never-published":
        add("soon" if lc["stage"] in ("production", "pilot") else "info", "review", "No published review yet", None,
            "Nothing has been signed off. Finish the assessment and publish it.", f"aigov status {sid}")
    elif lc["state"] in ("overdue", "due-soon") or (lc["next_review"] and _date(lc["next_review"]) <= horizon):
        add("overdue" if lc["state"] == "overdue" else "soon", "review",
            f"Periodic review {'overdue' if lc['state'] == 'overdue' else 'due'}", lc["next_review"],
            f"Last published {lc['last_review']}; reviewed every {lc['review_every_days']} days.", f"aigov update {sid}")
    for inc in incident_views(data.get("incidents", []), ds):
        if inc["status"] == "closed":
            continue
        for o in inc["obligations"]:
            if o["status"] == "overdue":
                add("overdue", "incident", f"{inc['id']} {o['title']}: {o['stage_title']} overdue", o["due"][:16], f"To {o['to']}. {o['text']}",
                    f"aigov incident {sid} {inc['id']} --reported {o['rule']}:{o['stage']} --on DATE")
            elif o["status"] == "due":
                add("soon", "incident", f"{inc['id']} {o['title']}: {o['stage_title']} due", o["due"][:16], f"To {o['to']}. {o['text']}",
                    f"aigov incident {sid} {inc['id']} --reported {o['rule']}:{o['stage']} --on DATE")
            elif o["status"] == "no-clock":
                add("soon", "incident", f"{inc['id']} {o['title']}: {o['stage_title']} (no fixed deadline)", None, o["text"],
                    f"aigov incident {sid} {inc['id']} --reported {o['rule']}:{o['stage']} --on DATE")
    since = _date((load_baseline(s) or {}).get("as_of")) if s.in_registry else None
    since = since or _date(data["meta"].get("review_date"))
    for n in time_changes(ds, since):
        if n["status"] not in ("met", "n/a"):
            add("overdue", "obligation", f"{n['regime']} {n['ref']} applies since {n['applies_from']} and is {n['status']}", n["applies_from"],
                n["title"], f"aigov update {sid}")
    for p in ds["provisions"]:
        af = _date(p.get("applies_from"))
        if p["applicability"] == "upcoming" and af and af <= horizon and p["status"] not in ("met", "n/a"):
            add("soon", "obligation", f"{p['regime']} {p['ref']} applies from {p['applies_from']} and is {p['status']}", p["applies_from"],
                p["title"], f"aigov recheck {sid} --provision {p['id']}")
    for f in ds["findings"]:
        fd = _date(f.get("due"))
        if f.get("status", "open") == "open" and fd and fd <= horizon:
            add("overdue" if fd < t else "soon", "finding", f"{f['id']} {f['title']}", fd.isoformat(), f"Owner: {f.get('owner') or 'not set'}",
                f"aigov recheck {sid} --finding {f['id']}")
    met_by = {}
    for c in data.get("controls", []):
        for e in c.get("evidence", []):
            if e.get("kind") == "test" and c.get("status") in ("met", "partial"):
                met_by.setdefault(e["ref"], []).append(c["id"])
    for tr in data.get("test_runs", []):
        rd = _date(tr.get("run_date"))
        if rd and tr["id"] in met_by and (t - rd).days > lc["review_every_days"]:
            add("soon", "test", f"{tr['id']} {tr['name']} is {(t - rd).days} days old", rd.isoformat(),
                f"Evidence for {', '.join(met_by[tr['id']])}. Re-run it and attach the new results.", f"aigov attach {sid} RESULTS --name \"{tr['name']}\"")
    if s.in_registry:
        base = load_baseline(s)
        if base and base.get("kb"):
            in_scope = kb.resolve_jurisdictions(data["meta"].get("jurisdictions", []))
            if fingerprint(kb, in_scope)["digest"] != base["kb"].get("digest"):
                k = kb_changes(data, kb, base["kb"], ds, units=False)
                n = len([p for p in k["provisions"] if p["applicability"][1] != "not-applicable"]) + len(k["laws"]) + len(k["regimes"]) + len(k["controls"])
                if n:
                    add("soon", "law", f"The law or knowledge base changed since the last review ({n} change(s))", None,
                        "; ".join([f"{p['ref']} {p['change']}" for p in k["provisions"]][:4] + [f"{l['id']} text" for l in k["laws"]][:3]),
                        f"aigov update {sid}")
        if code:
            c = code_changes(data, (base or {}).get("code"))
            if c.get("available") and c["files"]:
                add("soon", "code", f"{len(c['files'])} file(s) in scope changed since the last review", None,
                    ", ".join(f["path"] for f in c["files"][:5]) + (" …" if len(c["files"]) > 5 else ""), f"aigov update {sid}")
        pend = [r for r in s.requests() if r["status"] in ("pending", "in-progress")]
        if pend:
            add("info", "request", f"{len(pend)} request(s) waiting for the coding agent", None, "", "aigov inbox")
        snaps = snapshots(s)
        if snaps and sysm._hash(s.apath) != sysm._hash(snaps[-1] / "assessment.json"):
            add("info", "publish", "Changes since the last published snapshot", None, "The living record differs from what was signed off.",
                f"aigov diff {sid}  ·  aigov publish {sid}")
    return sorted(out, key=lambda x: (LEVELS.index(x["level"]), x["date"] or "9999"))


def attention(items: list[dict]) -> dict:
    return {"overdue": sum(i["level"] == "overdue" for i in items), "soon": sum(i["level"] == "soon" for i in items),
            "kinds": sorted({i["kind"] for i in items if i["level"] != "info"})}


# --------------------------------------------------------------------------- comparing builds

def load_build(s, ref: str | None) -> tuple[str, dict]:
    """ref: a snapshot folder name, 'latest' (newest snapshot), 'previous', or None/'current' (the working copy)."""
    snaps = snapshots(s)
    if ref in (None, "current", "working"):
        p = s.dir / "current" / "review.data.json"
        if not p.exists():
            sysm.build_working(s)
        return "working copy", json.loads(p.read_text(encoding="utf-8"))
    if ref in ("latest", "previous"):
        if len(snaps) < (1 if ref == "latest" else 2):
            raise ValueError("not enough published snapshots" if snaps else "no published snapshots yet: aigov publish")
        ref = snaps[-1 if ref == "latest" else -2].name
    p = s.dir / ref / "review.data.json"
    if not p.exists():
        raise ValueError(f"no snapshot {ref}; snapshots: {', '.join(x.name for x in snaps) or 'none'}")
    return f"snapshot {ref}", json.loads(p.read_text(encoding="utf-8"))


def diff(a: dict, b: dict) -> dict:
    """What differs between two builds of the same system."""
    ma, mb = a["meta"], b["meta"]
    la = {j["id"]: j for j in ma.get("legal", [])}
    lb = {j["id"]: j for j in mb.get("legal", [])}
    legal = [{"id": k, "name": (lb.get(k) or la.get(k))["name"], "from": (la.get(k) or {}).get("verdict"), "to": (lb.get(k) or {}).get("verdict")}
             for k in sorted(set(la) | set(lb)) if (la.get(k) or {}).get("verdict") != (lb.get(k) or {}).get("verdict")]
    fa, fb = {f["id"]: f for f in a["findings"]}, {f["id"]: f for f in b["findings"]}
    findings = {"added": [{"id": i, "title": fb[i]["title"], "severity": fb[i]["severity"]} for i in fb if i not in fa],
                "removed": [{"id": i, "title": fa[i]["title"]} for i in fa if i not in fb],
                "status": [{"id": i, "title": fb[i]["title"], "from": fa[i].get("status", "open"), "to": fb[i].get("status", "open")}
                           for i in fb if i in fa and fa[i].get("status", "open") != fb[i].get("status", "open")]}
    ca, cb = {c["id"]: c for c in a["controls"]}, {c["id"]: c for c in b["controls"]}
    controls = [{"id": i, "title": (cb.get(i) or ca.get(i))["title"], "from": (ca.get(i) or {}).get("status", "not-assessed"),
                 "to": (cb.get(i) or {}).get("status", "not-assessed")} for i in sorted(set(ca) | set(cb))
                if (ca.get(i) or {}).get("status", "not-assessed") != (cb.get(i) or {}).get("status", "not-assessed")]
    pa, pb = {p["id"]: p for p in a["provisions"]}, {p["id"]: p for p in b["provisions"]}
    provisions = []
    for i in sorted(set(pa) | set(pb)):
        x, y = pa.get(i) or {}, pb.get(i) or {}
        if (x.get("applicability"), x.get("status")) != (y.get("applicability"), y.get("status")):
            v = y or x
            provisions.append({"id": i, "regime": v["regime"], "ref": v["ref"], "title": v["title"],
                               "from": [x.get("applicability", "absent"), x.get("status", "—")], "to": [y.get("applicability", "absent"), y.get("status", "—")]})
    ja, jb = set(ma.get("jurisdictions_resolved", [])), set(mb.get("jurisdictions_resolved", []))
    ta, tb = set(a.get("profile", {}).get("tags", [])), set(b.get("profile", {}).get("tags", []))
    tests = [t["id"] + " " + t["name"] for t in b.get("test_runs", []) if t["id"] not in {x["id"] for x in a.get("test_runs", [])}]
    incs = [i["id"] + " " + i["title"] for i in b.get("incidents", []) if i["id"] not in {x["id"] for x in a.get("incidents", [])}]
    sa, sb = a["counts"].get("articles_by_state", {}), b["counts"].get("articles_by_state", {})
    arts = {k: [sa.get(k, 0), sb.get(k, 0)] for k in sorted(set(sa) | set(sb)) if sa.get(k, 0) != sb.get(k, 0)}
    res = {"from": {"review_date": ma.get("review_date"), "as_of": ma.get("as_of"), "verdict": ma.get("verdict"), "generated_at": ma.get("generated_at")},
           "to": {"review_date": mb.get("review_date"), "as_of": mb.get("as_of"), "verdict": mb.get("verdict"), "generated_at": mb.get("generated_at")},
           "legal": legal, "findings": findings, "controls": controls, "provisions": provisions, "articles": arts,
           "jurisdictions": {"added": sorted(jb - ja), "removed": sorted(ja - jb)}, "tags": {"added": sorted(tb - ta), "removed": sorted(ta - tb)},
           "tests": tests, "incidents": incs,
           "mandatory_gaps": [a["counts"].get("mandatory_gaps", 0), b["counts"].get("mandatory_gaps", 0)]}
    res["empty"] = not (legal or any(findings.values()) or controls or provisions or arts or res["jurisdictions"]["added"] or res["jurisdictions"]["removed"]
                        or res["tags"]["added"] or res["tags"]["removed"] or tests or incs or ma.get("verdict") != mb.get("verdict"))
    return res


def since_summary(s, data: dict, ds: dict, kb) -> dict:
    """Compact 'since the last review' block for the app (no scanner run, no article-level law comparison)."""
    p = plan(s, kb, scan=False, units=False, ds=ds)
    code, law = p["code"], p["law"]
    out = {"since": p["since"], "baseline": p["baseline"], "lifecycle": p["lifecycle"],
           "code": ({"available": True, "base": code["base"], "head": code["head"], "files": code["files"][:60], "count": len(code["files"]),
                     "controls": [c["id"] for c in code.get("controls", [])], "unmapped": len(code.get("unmapped", []))}
                    if code.get("available") else {"available": False, "reason": code.get("reason")}),
           "law": ({"available": True, "since": law["since"], "now": law["now"],
                    "provisions": [x for x in law["provisions"] if x["applicability"][1] != "not-applicable" or x["applicability"][0] != "not-applicable"][:40],
                    "laws": law["laws"], "regimes": law["regimes"], "controls": law["controls"]}
                   if law.get("available") else {"available": False, "reason": law.get("reason")}),
           "newly_applicable": p["newly_applicable"][:40], "recheck": p["recheck"], "compared": p["compared"], "nothing": p["nothing"]}
    snaps = snapshots(s)
    if snaps and (snaps[-1] / "review.data.json").exists():
        try:
            prev = json.loads((snaps[-1] / "review.data.json").read_text(encoding="utf-8"))
            dd = diff(prev, ds)
            out["diff"] = {"snapshot": snaps[-1].name, **{k: dd[k] for k in ("legal", "findings", "controls", "jurisdictions", "tags", "tests", "incidents", "mandatory_gaps", "empty")},
                           "provisions": len(dd["provisions"]), "from_verdict": dd["from"]["verdict"], "to_verdict": dd["to"]["verdict"]}
        except (ValueError, KeyError):
            pass
    return out
