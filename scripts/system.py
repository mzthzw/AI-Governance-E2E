"""Living system records: the single source of truth that the CLI, the local app and coding agents share.

    reviews/<slug>/
      assessment.json      living assessment (edited by `aigov set|mark|attach`, the app, and agents)
      history.jsonl        append-only change log: who changed what, when, why
      requests/            work queue from the app (or CLI) to the coding agent: R-*.json, R-*.md brief, R-*.log, R-*.target-state (fingerprint of the read-only target)
      evidence/            artefacts copied in from outside the code base (red-team / eval results, reports)
      inventory.{md,json}  last scanner output
      current/             build of the living assessment (review.html, .xlsx, .data.json, .data.js)
      baseline.json        what the last review covered: target code state + knowledge-base fingerprint (scripts/lifecycle.py)
      YYYY-MM-DD[-N]/      published snapshots (immutable record of what was signed off)
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

import ai_inventory
import app_render
import build_review
import kb as kbmod
import test_import

ROOT = Path(__file__).resolve().parent.parent
REVIEWS = ROOT / "reviews"
SNAP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(-\d+)?$")
VERDICT_LABEL = {"blocked": "CANNOT LAWFULLY OPERATE", "not-ready": "LAWFULNESS NOT ESTABLISHED",
                 "ready-with-conditions": "LAWFUL NOW, ACTION DUE", "ready": "NO LEGAL BLOCKERS FOUND"}
TODO = "TODO"


class Conflict(Exception):
    """The assessment changed since the caller read it."""


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "system"


def relpath(p) -> str:
    """A path relative to the repo when it is inside it (so records stay portable), else absolute."""
    p = Path(p).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def actor() -> str:
    return os.environ.get("AIGOV_ACTOR", "cli")


# --------------------------------------------------------------------------- system record

class System:
    def __init__(self, apath: Path, slug: str | None = None):
        self.apath = apath.resolve()
        self.in_registry = self.apath.parent.parent == REVIEWS.resolve()
        self.slug = slug or (self.apath.parent.name if self.in_registry else None)
        self.dir = self.apath.parent

    # ---- assessment
    def load(self) -> dict:
        return json.loads(self.apath.read_text(encoding="utf-8"))

    def etag(self) -> str:
        return hashlib.sha256(self.apath.read_bytes()).hexdigest()[:16]

    @contextlib.contextmanager
    def lock(self):
        lf = self.dir / ".lock"
        try:
            import fcntl
            with open(lf, "w") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                yield
        except ImportError:  # Windows: best effort
            yield

    def save(self, data: dict, action: str, summary: str, detail: dict | None = None, expect_etag: str | None = None,
             who: str | None = None) -> str:
        with self.lock():
            if expect_etag and self.apath.exists() and self.etag() != expect_etag:
                raise Conflict("The assessment changed since you loaded it (probably the agent). Reload and try again.")
            tmp = self.apath.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(self.apath)
            self.log(action, summary, detail, who)
        return self.etag()

    # ---- history
    def log(self, action: str, summary: str, detail: dict | None = None, who: str | None = None) -> None:
        if not self.in_registry:
            return
        with open(self.dir / "history.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": now(), "actor": who or actor(), "action": action, "summary": summary,
                                 "detail": detail or {}}, ensure_ascii=False) + "\n")

    def history(self, limit: int = 200) -> list[dict]:
        p = self.dir / "history.jsonl"
        if not p.exists():
            return []
        out = []
        for line in p.read_text(encoding="utf-8").splitlines()[-limit:]:
            with contextlib.suppress(ValueError):
                out.append(json.loads(line))
        return list(reversed(out))

    # ---- requests (app/CLI -> coding agent)
    @property
    def req_dir(self) -> Path:
        return self.dir / "requests"

    def requests(self) -> list[dict]:
        if not self.req_dir.exists():
            return []
        out = []
        for p in sorted(self.req_dir.glob("R-*.json")):
            with contextlib.suppress(ValueError):
                out.append(json.loads(p.read_text(encoding="utf-8")))
        return sorted(out, key=lambda r: r["created"], reverse=True)

    def request(self, rid: str) -> dict | None:
        p = self.req_dir / f"{rid}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def put_request(self, r: dict) -> dict:
        self.req_dir.mkdir(exist_ok=True)
        r["updated"] = now()
        (self.req_dir / f"{r['id']}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return r

    def add_request(self, kind: str, targets: dict, paths: list[str] | None = None, note: str = "", source: str = "cli",
                    extra: dict | None = None) -> dict:
        rid = f"R-{dt.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        r = {"id": rid, "system": self.slug, "kind": kind, "targets": {k: v for k, v in targets.items() if v},
             "paths": paths or [], "note": note, "source": source, "status": "pending", "created": now(), **(extra or {})}
        self.put_request(r)
        (self.req_dir / f"{rid}.md").write_text(brief(self, r), encoding="utf-8")
        self.log("request", f"Requested {describe_request(r)}", {"request": rid}, who=source)
        return r


def systems() -> list[System]:
    if not REVIEWS.exists():
        return []
    return [System(p / "assessment.json") for p in sorted(REVIEWS.iterdir())
            if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "assessment.json").exists()]


def resolve(arg: str | None) -> System:
    """A registry slug, a path to an assessment.json, or a directory containing one (or ai-governance/assessment.json)."""
    if arg and (REVIEWS / arg / "assessment.json").exists():
        return System(REVIEWS / arg / "assessment.json")
    p = Path(arg or ".").resolve()
    if p.is_file():
        return System(p)
    for cand in (p / "assessment.json", p / "ai-governance" / "assessment.json"):
        if cand.is_file():
            return System(cand)
    if not arg:
        ss = systems()
        if len(ss) == 1:
            return ss[0]
        names = ", ".join(s.slug for s in ss) or "(none yet)"
        raise SystemExit(f"aigov: say which system. Registered: {names}")
    raise SystemExit(f"aigov: no system {arg!r}. Registered: {', '.join(s.slug for s in systems()) or '(none yet)'}")


def adopt(s: System, name: str | None = None) -> System:
    """Bring an assessment kept elsewhere (e.g. <target>/ai-governance/) into the registry as a living record."""
    if s.in_registry:
        return s
    data = s.load()
    dest = REVIEWS / slugify(name or data["meta"]["system"])
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(s.apath, dest / "assessment.json")
    for extra in ("inventory.md", "inventory.json"):
        if (s.dir / extra).exists():
            shutil.copyfile(s.dir / extra, dest / extra)
    ns = System(dest / "assessment.json")
    ns.log("adopt", f"Registered from {relpath(s.apath)}")
    return ns


# --------------------------------------------------------------------------- settings

SETTING_KEYS = ("name", "owner", "jurisdictions", "tags", "roles", "scope", "overrides", "lifecycle", "target")


def apply_settings(data: dict, patch: dict, kb) -> list[str]:
    """Apply a settings patch in place; returns human-readable changes."""
    ch: list[str] = []
    meta, prof = data["meta"], data.setdefault("profile", {})
    if "name" in patch and patch["name"] and patch["name"] != meta.get("system"):
        ch.append(f"Renamed to {patch['name']!r}")
        meta["system"] = prof["name"] = patch["name"]
    if "owner" in patch and patch["owner"] != meta.get("owner"):
        ch.append(f"Owner set to {patch['owner']!r}")
        meta["owner"] = patch["owner"]
    if "jurisdictions" in patch:
        new = [j for j in patch["jurisdictions"] if j]
        bad = [j for j in kb.resolve_jurisdictions(new) if j not in kb.regimes]
        if bad:
            raise ValueError(f"unknown jurisdiction(s): {', '.join(bad)}")
        old = kb.resolve_jurisdictions(meta.get("jurisdictions", []))
        res = kb.resolve_jurisdictions(new)
        add, rem = [j for j in res if j not in old], [j for j in old if j not in res]
        if add:
            ch.append("Added " + ", ".join(add))
        if rem:
            ch.append("Removed " + ", ".join(rem))
        meta["jurisdictions"] = new
        prof["jurisdictions_in_scope"] = res
    for key, label in (("tags", "risk tag"), ("roles", "role")):
        if key in patch:
            old, new = set(prof.get(key, [])), list(dict.fromkeys(patch[key]))
            add, rem = [t for t in new if t not in old], [t for t in old if t not in new]
            if add:
                ch.append(f"Added {label}{'s' if len(add) > 1 else ''} " + ", ".join(add))
            if rem:
                ch.append(f"Removed {label}{'s' if len(rem) > 1 else ''} " + ", ".join(sorted(rem)))
            prof[key] = new
    if "scope" in patch:
        sc = {"include": [p for p in patch["scope"].get("include", []) if p.strip()],
              "exclude": [p for p in patch["scope"].get("exclude", []) if p.strip()]}
        if sc != meta.get("scope", {"include": [], "exclude": []}):
            ch.append("Scope: include " + (", ".join(sc["include"]) or "everything") + (f"; exclude {', '.join(sc['exclude'])}" if sc["exclude"] else ""))
        meta["scope"] = sc
    if "target" in patch and patch["target"] and patch["target"] != meta.get("target"):
        tp = Path(patch["target"]).expanduser().resolve()
        if not tp.exists():
            raise ValueError(f"target {patch['target']} does not exist on this machine")
        ch.append(f"Target moved to {relpath(tp)}")
        meta["target"] = relpath(tp)
    if "lifecycle" in patch:
        import lifecycle as lcm
        old = dict(meta.get("lifecycle") or {})
        new = dict(old)
        for k, v in (patch["lifecycle"] or {}).items():
            if k not in ("stage", "launched", "review_every_days", "next_review"):
                raise ValueError(f"unknown lifecycle setting {k}")
            if v in (None, ""):
                new.pop(k, None)
                continue
            if k == "stage" and v not in lcm.STAGES:
                raise ValueError(f"stage must be one of {', '.join(lcm.STAGES)}")
            if k in ("launched", "next_review"):
                if not lcm._date(v):
                    raise ValueError(f"{k} must be a date (YYYY-MM-DD)")
                v = lcm._date(v).isoformat()
            if k == "review_every_days":
                v = int(v)
                if not 7 <= v <= 1825:
                    raise ValueError("review cycle must be between 7 and 1825 days")
            new[k] = v
        if new != old:
            labels = {"stage": "Stage", "launched": "Launched", "review_every_days": "Review every (days)", "next_review": "Next review"}
            ch += [f"{labels[k]}: {old.get(k) or '—'} → {new.get(k) or '—'}" for k in labels if old.get(k) != new.get(k)]
            if new:
                meta["lifecycle"] = new
            else:
                meta.pop("lifecycle", None)
    if "overrides" in patch:
        ov = {o["id"]: o for o in data.get("provision_overrides", [])}
        for o in patch["overrides"]:
            if o.get("remove"):
                if ov.pop(o["id"], None):
                    ch.append(f"Removed override on {o['id']}")
                continue
            if not o.get("rationale"):
                raise ValueError(f"override on {o['id']} needs a rationale")
            if o["id"] not in {p["id"] for p in kb.provisions}:
                raise ValueError(f"unknown provision {o['id']}")
            ov[o["id"]] = {k: v for k, v in o.items() if k in ("id", "applicability", "rationale", "status") and v}
            ch.append(f"Override {o['id']}: {o.get('applicability', 'status ' + str(o.get('status')))}")
        data["provision_overrides"] = list(ov.values())
    return ch


def summarize(d: dict) -> dict:
    ps = [p for p in d["provisions"] if p["applicability"] != "not-applicable"]
    return {"verdict": d["meta"]["verdict"], "applicable": sum(p["applicability"] == "applicable" for p in ps),
            "upcoming": sum(p["applicability"] == "upcoming" for p in ps), "mandatory_gaps": d["counts"]["mandatory_gaps"],
            "regimes": {r["id"]: r["applicable"] + r["upcoming"] for r in d["regimes"]},
            "unassessed_controls": sorted({cid for p in ps for cid, st in p["control_status"].items() if st == "not-assessed"})}


def preview(data: dict, patch: dict, kb) -> dict:
    import copy
    before = summarize(build_review.build_dataset(data, kb))
    nd = copy.deepcopy(data)
    changes = apply_settings(nd, patch, kb)
    after = summarize(build_review.build_dataset(nd, kb))
    return {"changes": changes, "before": before, "after": after,
            "new_unassessed": [c for c in after["unassessed_controls"] if c not in before["unassessed_controls"]]}


# --------------------------------------------------------------------------- structured edits

def parse_evidence(spec: str) -> dict:
    """'kind|ref|quote' (quote optional), e.g. 'code|src/chat/Banner.tsx:12|You are chatting with an AI'. 'T-001' = a test run."""
    if re.fullmatch(r"T-\d{3}", spec.strip()):
        return {"kind": "test", "ref": spec.strip()}
    parts = spec.split("|", 2)
    if len(parts) < 2 or parts[0] not in ("code", "config", "doc", "absence", "interview", "test", "url"):
        raise ValueError(f"evidence {spec!r}: use kind|ref|quote with kind code, config, doc, absence, interview, test or url")
    e = {"kind": parts[0], "ref": parts[1]}
    if len(parts) == 3 and parts[2]:
        e["quote"] = parts[2]
    return e


def mark_control(data: dict, cid: str, status: str | None = None, summary: str | None = None, measures: list[str] | None = None,
                 evidence: list[dict] | None = None, components: list[str] | None = None, replace_evidence: bool = False, kb=None) -> str:
    kb = kb or kbmod.load()
    if cid not in kb.controls:
        raise ValueError(f"unknown control {cid}")
    ctl = next((c for c in data.setdefault("controls", []) if c["id"] == cid), None)
    if not ctl:
        ctl = {"id": cid, "status": "unverified", "evidence": []}
        data["controls"].append(ctl)
    old = ctl.get("status")
    upgrade = status in ("met", "partial") and status != old
    if upgrade and not [e for e in (evidence or []) if e.get("kind") != "absence"]:
        raise ValueError(f"{cid}: moving to '{status}' needs new positive evidence in the same command "
                         "(--evidence code|config|doc|url, or --test T-xxx); evidence of the old state does not count")
    if evidence:
        # when the status improves, evidence of the old state is obsolete (it stays in history.jsonl)
        ctl["evidence"] = evidence if (replace_evidence or upgrade) else ctl.get("evidence", []) + evidence
    if measures:
        ctl["measures"] = list(dict.fromkeys(ctl.get("measures", []) + measures))
    if components:
        comp_ids = {c["id"] for c in data.get("components", [])}
        bad = [c for c in components if c not in comp_ids]
        if bad:
            raise ValueError(f"unknown component(s) {bad}")
        ctl["components"] = list(dict.fromkeys(ctl.get("components", []) + components))
    if summary:
        ctl["summary"] = summary
    if status:
        if status in ("met", "partial"):
            positive = [e for e in ctl.get("evidence", []) if e.get("kind") != "absence"]
            if not positive:
                raise ValueError(f"{cid}: '{status}' needs positive evidence (code/config/doc/test/url), not only an absence search")
        ctl["status"] = status
    if status and status != old:
        return f"{cid}: {old} → {ctl['status']}"
    bits = [f"evidence {', '.join(e['ref'] for e in evidence)}" if evidence else "", "measures" if measures else "", "summary" if summary else "",
            "components" if components else ""]
    return f"{cid}: added " + ", ".join(b for b in bits if b) if any(bits) else f"{cid}: no change"


def decide_article(data: dict, pattern: str, applies: bool, rationale: str, status: str | None = None,
                   evidence: list[dict] | None = None) -> str:
    """Record a reviewer decision on one article of the full legal texts (or a * pattern)."""
    if not rationale or not rationale.strip():
        raise ValueError("a decision needs --rationale (why it does or does not bind this system)")
    if status and not applies:
        raise ValueError("--status only makes sense with --applies yes")
    if status in ("met", "partial") and not [e for e in (evidence or []) if e.get("kind") != "absence"]:
        raise ValueError(f"marking an article '{status}' needs positive evidence (--evidence code|config|doc|url or --test T-xxx)")
    ds = data.setdefault("article_decisions", [])
    old = next((d for d in ds if d["id"] == pattern), None)
    d = {"id": pattern, "applies": applies, "rationale": rationale.strip(), "decided_by": actor(), "date": now()[:10]}
    if status:
        d["status"] = status
    if evidence:
        d["evidence"] = evidence
    if old:
        ds[ds.index(old)] = d
    else:
        ds.append(d)
    verb = "applies" + (f", {status}" if status else "") if applies else "does not apply"
    return f"{pattern}: {verb}" + (" (replaces earlier decision)" if old else "")


def undecide_article(data: dict, pattern: str) -> str:
    ds = data.get("article_decisions", [])
    keep = [d for d in ds if d["id"] != pattern]
    if len(keep) == len(ds):
        raise ValueError(f"no decision recorded for {pattern}")
    data["article_decisions"] = keep
    return f"{pattern}: decision removed"


def mark_finding(data: dict, fid: str, status: str, note: str = "") -> str:
    f = next((f for f in data.get("findings", []) if f["id"] == fid), None)
    if not f:
        raise ValueError(f"unknown finding {fid}")
    old = f.get("status", "open")
    f["status"] = status
    if note:
        f.setdefault("resolution", [])
        f["resolution"].append({"at": now(), "by": actor(), "status": status, "note": note})
    return f"{fid}: {old} → {status}"


# --------------------------------------------------------------------------- gaps and briefs

def gaps(data: dict, kb, law: str | None = None) -> list[dict]:
    """Controls that keep provisions from being green, optionally for one law, most impactful first."""
    d = build_review.build_dataset(data, kb)
    ctl = {c["id"]: c for c in d["controls"]}
    out: dict[str, dict] = {}
    for p in d["provisions"]:
        if p["applicability"] == "not-applicable" or (law and p["regime"] != law):
            continue
        for cid, st in p["control_status"].items():
            if st in ("gap", "partial", "unverified", "not-assessed"):
                g = out.setdefault(cid, {"control": cid, "status": st, "title": kb.controls[cid]["title"],
                                         "severity": (ctl.get(cid) or {}).get("severity"), "provisions": [], "mandatory": 0})
                g["provisions"].append(f"{p['regime']} {p['ref']}")
                g["mandatory"] += 1 if p["mandatory"] else 0
    order = {"gap": 0, "partial": 1, "not-assessed": 2, "unverified": 3}
    return sorted(out.values(), key=lambda g: (order[g["status"]], -g["mandatory"], g["control"]))


def describe_request(r: dict) -> str:
    t = r.get("targets", {})
    bits = []
    if t.get("controls"):
        bits.append(", ".join(t["controls"]))
    if t.get("findings"):
        bits.append(", ".join(t["findings"]))
    if t.get("law"):
        bits.append(f"all gaps for {t['law']}")
    if t.get("provisions"):
        bits.append(", ".join(t["provisions"]))
    if r["kind"] == "update":
        d = r.get("delta") or {}
        n = len(d.get("files") or [])
        what = [f"{n} changed file(s)" if n else "", "law changes" if d.get("provisions") or d.get("articles") or d.get("laws") else "",
                f"{len(d.get('newly_applicable') or [])} newly applicable obligation(s)" if d.get("newly_applicable") else ""]
        return f"re-review of changes since {d.get('since') or 'the last review'}" + (f" ({', '.join(w for w in what if w)})" if any(what) else "") + \
            (f"; {', '.join(bits)}" if bits else "")
    verb = {"recheck": "re-check of", "fix": "re-check of", "assess": "assessment of"}.get(r["kind"], r["kind"])
    return f"{verb} {'; '.join(bits) or 'the system'}"


def _request_controls(data: dict, kb, r: dict) -> list[str]:
    t = r.get("targets", {})
    ids = list(t.get("controls", []))
    for fid in t.get("findings", []):
        f = next((f for f in data.get("findings", []) if f["id"] == fid), None)
        ids += f.get("controls", []) if f else []
    for pid in t.get("provisions", []):
        p = next((p for p in kb.provisions if p["id"] == pid), None)
        ids += p.get("controls", []) if p else []
    if t.get("law"):
        ids += [g["control"] for g in gaps(data, kb, t["law"])]
    return list(dict.fromkeys(i for i in ids if i in kb.controls))


def scope_of(data: dict, r: dict | None = None) -> tuple[list[str], list[str]]:
    sc = data["meta"].get("scope") or {}
    inc = list((r or {}).get("paths") or sc.get("include") or [])
    return inc, list(sc.get("exclude") or [])


def brief(s: System, r: dict) -> str:
    """Self-contained instructions for a coding agent to act on one request, limited to the scoped code."""
    kb = kbmod.load()
    data = s.load()
    d = build_review.build_dataset(data, kb)
    prov = {p["id"]: p for p in d["provisions"]}
    ctl = {c["id"]: c for c in d["controls"]}
    comps = {c["id"]: c for c in data.get("components", [])}
    tests = {t["id"]: t for t in data.get("test_runs", [])}
    cids = _request_controls(data, kb, r)
    inc, exc = scope_of(data, r)
    target = data["meta"].get("target", "")
    sid = s.slug or str(s.apath)
    L = [f"# AI-Gov request {r['id']}: {describe_request(r)}", "",
         f"- System: **{data['meta']['system']}** (`{relpath(s.apath)}`)",
         f"- Target code: `{target or 'not recorded'}`",
         f"- Requested by: {r['source']} at {r['created']}" + (f". Note: \"{r['note']}\"" if r.get("note") else ""), ""]
    L += ["## The target code base is read-only", "",
          "Read the target code, but never create, modify, delete, format or commit files in it, even to fix a finding. "
          "Write only through the `./aigov` commands below, which change this AI-Gov repository. AI-Gov records the target's state "
          "when this request starts and fails the request if the target changed.", ""]
    if r["kind"] == "update":
        import lifecycle as lcm
        L += lcm.delta_brief(s, r)
    L += ["## Scope: look only here", ""]
    L += [f"- include: `{p}`" for p in inc] or ["- include: the whole target (no scope set)"]
    L += [f"- exclude: `{p}`" for p in exc]
    L += ["", "Paths are relative to the target code. Do not read or change code outside this scope. If you need to, stop and say why.", ""]
    tp = Path(target) if target else None
    if tp and not tp.is_absolute():
        tp = ROOT / tp
    if tp and tp.exists() and not (r["kind"] == "update" and not inc):
        rep = ai_inventory.build_report(tp, 3, inc or None, exc or None)
        sig = [(cat, it) for cat in ("safeguard", "red_flag") for it in rep["signals"].get(cat, [])]
        if sig:
            L += ["### Scanner leads inside the scope", ""]
            for cat, it in sig[:14]:
                ex = it["examples"][0] if it["examples"] else None
                L.append(f"- {'safeguard' if cat == 'safeguard' else 'red flag'}: {it['label']}" + (f" (`{ex['file']}:{ex['line']}`)" if ex else ""))
            L.append("")
    L += ["## What to verify", ""]
    for cid in cids:
        c, cat = ctl.get(cid, {}), kb.controls[cid]
        L += [f"### {cid}: {cat['title']} (currently **{c.get('status', 'not assessed')}**)", "",
              f"Requirement: {cat.get('requirement', '').strip()}", ""]
        live = [prov[p] for p in c.get("provisions", cat.get("provisions", [])) if p in prov and prov[p]["applicability"] != "not-applicable"]
        if not live:
            live = [p for p in d["provisions"] if cid in p["controls"] and p["applicability"] != "not-applicable"]
        if live:
            L.append("Blocks these provisions: " + "; ".join(f"{p['regime']} {p['ref']}" + (f" (from {p['applies_from']})" if p["applicability"] == "upcoming" else "") for p in live[:12]) + ("; …" if len(live) > 12 else ""))
        if c.get("summary"):
            L.append(f"Current assessment: {c['summary']}")
        for e in c.get("evidence", [])[:6]:
            L.append(f"- evidence ({e['kind']}): `{e['ref']}`" + (f" \"{e['quote']}\"" if e.get("quote") else ""))
        where = [comps[k].get("location") for k in c.get("components", []) if k in comps and comps[k].get("location")]
        if where:
            L.append("Where it lives: " + ", ".join(f"`{w}`" for w in where))
        if cat.get("evidence"):
            L.append("What proves it: " + "; ".join(cat["evidence"]))
        tr = [t for t in tests.values() if cid in t.get("controls", [])]
        for t in tr:
            cats = [c for c in (t.get("results") or {}).get("categories", []) if cid in c.get("controls", [])]
            detail = "; ".join(f"{c['name']} {c['failed']}/{c['total']} failed" for c in cats) if cats else (t.get("summary") or "no parsed results")
            L.append(f"Test run {t['id']} {t['name']} ({t.get('run_date', '')}): {detail}")
        fs = [f for f in data.get("findings", []) if cid in f.get("controls", [])]
        for f in fs:
            L.append(f"Finding {f['id']} ({f.get('status', 'open')}): {f['title']}. Recommendation: {f.get('recommendation', '')}")
        L.append("")
    L += ["## Steps", ""]
    n = 1
    if r["kind"] == "update":
        L.append(f"{n}. Read the changes listed above (diffs, not whole files), and only what they touch. For new code that adds a "
                 "capability, tool, model or data flow, add or update its component in assessment.json, and record new gaps as findings."); n += 1
    L.append(f"{n}. Inspect the scoped code (read only) and decide each control's status: met, partial, gap or unverified. "
             "`met` needs positive evidence: file:line with a quote, a config value, a document, or a test run (T-xxx)."); n += 1
    L.append(f"{n}. Record it (one command per control; repeat --evidence/--measure as needed):"); n += 1
    L += ["", "```bash"]
    for cid in cids:
        L.append(f"./aigov mark {sid} --control {cid} --status <met|partial|gap|unverified> --summary \"…\" --measure \"…\" --evidence \"code|path/file.ext:LINE|quoted line\"")
    for f in data.get("findings", []):
        if any(c in cids for c in f.get("controls", [])) and f.get("status", "open") == "open":
            L.append(f"./aigov mark {sid} --finding {f['id']} --status fixed --note \"…\"   # only if its controls are now met")
    L += ["```", ""]
    L.append(f"{n}. Rebuild: `./aigov build {sid}`"); n += 1
    L.append(f"{n}. Close the request: `./aigov inbox --done {r['id']} --note \"one-line result\"`"); n += 1
    L += ["", "If a control still falls short, record `gap` or `partial` with the evidence, and put what the product team should change in "
          "the summary. Do not make the change yourself.",
          "", "Change only the controls and findings listed here. Never mark something met without evidence. Not legal advice: "
          "the result is for human review."]
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- the target is read-only

def target_path(data: dict) -> Path | None:
    t = (data.get("meta") or {}).get("target")
    if not t:
        return None
    p = Path(t)
    p = p if p.is_absolute() else ROOT / p
    return p if p.exists() else None


def target_state(data: dict) -> dict | None:
    """A fingerprint of the target code base: git HEAD + working-tree status, or file sizes and mtimes."""
    t = target_path(data)
    if not t:
        return None
    base = t if t.is_dir() else t.parent
    try:
        top = subprocess.run(["git", "-C", str(base), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        if top.returncode == 0 and Path(top.stdout.strip()).resolve() != ROOT.resolve():
            head = subprocess.run(["git", "-C", str(base), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
            st = subprocess.run(["git", "-C", str(base), "status", "--porcelain", "-uall", "--", "."], capture_output=True, text=True, timeout=60).stdout
            return {"kind": "git", "head": head, "files": {line[3:]: line[:2] for line in st.splitlines() if line}}
    except (OSError, subprocess.SubprocessError):
        pass
    files = {}
    if t.is_file():
        files[t.name] = [t.stat().st_size, t.stat().st_mtime_ns]
    else:
        for dirpath, dirnames, filenames in os.walk(t):
            dirnames[:] = [d for d in dirnames if d not in ai_inventory.SKIP_DIRS and d != ".git"]
            for f in filenames:
                p = Path(dirpath) / f
                with contextlib.suppress(OSError):
                    st = p.stat()
                    files[p.relative_to(t).as_posix()] = [st.st_size, st.st_mtime_ns]
                if len(files) > 50000:
                    break
    return {"kind": "files", "files": files}


def state_changes(before: dict | None, after: dict | None) -> list[str]:
    if not before or not after:
        return []
    out = []
    if before.get("head") != after.get("head"):
        out.append(f"git HEAD moved {str(before.get('head'))[:8]} → {str(after.get('head'))[:8]}")
    b, a = before.get("files", {}), after.get("files", {})
    out += sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return out


def begin_request(s: System, r: dict) -> str:
    """Mark a request in progress, fingerprint the target and (re)write its brief. Returns the brief."""
    data = s.load()
    st = target_state(data)
    if st is not None:
        (s.req_dir / f"{r['id']}.target-state").write_text(json.dumps(st), encoding="utf-8")
    r["status"], r["started"] = "in-progress", now()
    s.put_request(r)
    text = brief(s, r)
    (s.req_dir / f"{r['id']}.md").write_text(text, encoding="utf-8")
    return text


def finish_request(s: System, r: dict, ok: bool, note: str = "", who: str | None = None) -> dict:
    """Close a request. It fails if the target code base changed while it was open."""
    sp = s.req_dir / f"{r['id']}.target-state"
    changed = []
    if sp.exists():
        changed = state_changes(json.loads(sp.read_text(encoding="utf-8")), target_state(s.load()))
    if changed:
        ok = False
        r["target_changed"] = changed[:50]
        note = (f"The target code base changed while this request was open ({len(changed)}: {', '.join(changed[:5])}"
                f"{', …' if len(changed) > 5 else ''}). AI-Gov never edits the code under review: revert these changes in the target "
                f"and re-run the request." + (f" Agent's note: {note}" if note else ""))
    r["status"] = "done" if ok else "failed"
    r["result"] = note
    r["finished"] = now()
    s.put_request(r)
    if ok and r["kind"] == "update" and s.in_registry:
        import lifecycle as lcm
        lcm.after_update(s, r)  # the changes it covered are now the reviewed state
    s.log("request", f"{'Completed' if ok else 'Failed'} {r['id']}: {describe_request(r)}" + (f". {note}" if note else ""),
          {"request": r["id"], **({"target_changed": changed[:50]} if changed else {})}, who=who)
    return r


# --------------------------------------------------------------------------- test runs (external red-team / evals)

def attach_test(s: System, data: dict, src: str, name: str, kind: str = "red-team", tool: str | None = None,
                controls: list[str] | None = None, components: list[str] | None = None, run_date: str | None = None,
                summary: str = "", link: bool = False, content: bytes | None = None, filename: str | None = None, kb=None) -> dict:
    """Record a test run whose files live outside the code base. Copies the file into reviews/<slug>/evidence/
    (default) or links to it (path or URL) with a hash, parses results when the format is known, and maps
    result categories to controls."""
    kb = kb or kbmod.load()
    runs = data.setdefault("test_runs", [])
    tid = f"T-{max([int(t['id'][2:]) for t in runs] + [0]) + 1:03d}"
    is_url = bool(re.match(r"^https?://", src or ""))
    parsed, source = None, {}
    if content is not None:  # uploaded through the app
        fn = re.sub(r"[^A-Za-z0-9._-]+", "-", filename or "results")
        ev = s.dir / "evidence"
        ev.mkdir(exist_ok=True)
        dest = ev / f"{tid}-{fn}"
        dest.write_bytes(content)
        parsed = test_import.parse(dest)
        source = {"type": "file", "ref": dest.relative_to(s.dir).as_posix(), "sha256": hashlib.sha256(content).hexdigest(), "original": filename}
    elif is_url:
        source = {"type": "url", "ref": src}
    else:
        p = Path(src).expanduser().resolve()
        if not p.is_file():
            raise ValueError(f"{src}: not a file or URL")
        parsed = test_import.parse(p)
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if link or p.stat().st_size > 25 * 1024 * 1024 or not s.in_registry:
            source = {"type": "path", "ref": relpath(p), "sha256": digest}
        else:
            ev = s.dir / "evidence"
            ev.mkdir(exist_ok=True)
            dest = ev / f"{tid}-{p.name}"
            shutil.copyfile(p, dest)
            source = {"type": "file", "ref": dest.relative_to(s.dir).as_posix(), "sha256": digest, "original": relpath(p)}
    mapped = sorted({c for cat in (parsed or {}).get("categories", []) for c in cat.get("controls", [])})
    if kind in ("red-team", "eval") and parsed:
        mapped = sorted(set(mapped) | {"MON-01"})
    ctrls = list(dict.fromkeys((controls or []) + mapped))
    bad = [c for c in ctrls if c not in kb.controls]
    if bad:
        raise ValueError(f"unknown control(s) {bad}")
    comp_ids = {c["id"] for c in data.get("components", [])}
    if components and any(c not in comp_ids for c in components):
        raise ValueError(f"unknown component(s) {[c for c in components if c not in comp_ids]}")
    run = {"id": tid, "name": name, "kind": kind, "tool": tool or (parsed or {}).get("tool") or "", "run_date": run_date or dt.date.today().isoformat(),
           "source": source, "controls": ctrls, "components": components or [], "summary": summary,
           "attached": now(), "attached_by": actor()}
    if parsed:
        run["results"] = {k: parsed[k] for k in ("total", "passed", "failed", "categories")}
    run["outcome"] = ("fail" if parsed["failed"] else "pass") if parsed else "recorded"
    runs.append(run)
    return run


def test_warnings(data: dict) -> list[str]:
    """Controls marked met while a linked test run failed: a reviewer must reconcile these."""
    out = []
    ctl = {c["id"]: c for c in data.get("controls", [])}
    for t in data.get("test_runs", []):
        if t.get("outcome") != "fail":
            continue
        for cat in (t.get("results") or {}).get("categories", []):
            if not cat["failed"]:
                continue
            for cid in cat.get("controls", []):
                if ctl.get(cid, {}).get("status") == "met":
                    out.append(f"{cid} is marked met but {t['id']} ({t['name']}) failed {cat['failed']}/{cat['total']} in '{cat['name']}'")
    return out


# --------------------------------------------------------------------------- builds, snapshots, registry

def build_working(s: System, quiet: bool = True) -> dict:
    """Build the living assessment into reviews/<slug>/current/ and refresh the registry index."""
    import lifecycle as lcm
    kb = kbmod.load()
    data = s.load()
    errors, _ = build_review.validate(data, kb)
    if errors:
        raise ValueError("; ".join(errors))
    ds = lcm.working_dataset(data, kb)  # as of today: obligations apply when their date comes
    ds["provision_overrides"] = data.get("provision_overrides", [])
    if s.in_registry:  # so the offline registry can show the record's activity too
        ds["activity"] = {"system": s.slug, "requests": s.requests()[:60], "history": s.history(120)}
        try:
            ds["since"] = lcm.since_summary(s, data, ds, kb)
            ds["due"] = lcm.due(s, data, ds, kb=kb)
            ds["counts"]["attention"] = lcm.attention(ds["due"])
            ds["lifecycle"] = ds["since"]["lifecycle"]
        except Exception as e:  # never block a build on the change tracking
            print(f"(change tracking skipped: {e})", file=__import__("sys").stderr)
    out = s.dir / "current" if s.in_registry else s.dir
    name = "review" if s.in_registry else f"review-{ds['meta']['review_date']}"
    paths = build_review.write_outputs(ds, out, name)
    if s.in_registry:
        (out / "review.data.js").write_text(app_render.data_script(f"{s.slug}/current/review", ds), encoding="utf-8")
        build_registry(quiet=True)
    return {"paths": paths, "data": ds}


def publish(s: System, name: str | None = None) -> Path:
    """Freeze the living record as a dated snapshot, and record what it covered (code state and
    knowledge base) as the baseline the next `aigov update` compares against."""
    import lifecycle as lcm
    s = adopt(s, name)
    kb = kbmod.load()
    data = s.load()
    day = dt.date.today().isoformat()
    changes = []
    if data["meta"].get("review_date") != day:
        changes.append(f"review date {data['meta'].get('review_date')} → {day}")
        data["meta"]["review_date"] = day
    code = lcm.code_state(data)
    if code and code.get("kind") == "git" and code.get("head") and not str(data["meta"].get("commit", "")).startswith(code["head"][:7]):
        changes.append(f"reviewed commit {data['meta'].get('commit') or '—'} → {code['head'][:10]}")
        data["meta"]["commit"] = code["head"][:10]
    if changes:
        s.save(data, "settings", "Publishing: " + "; ".join(changes))
    dest = s.dir / day
    n = 2
    while dest.exists():  # snapshots never change: a second publish on the same day gets its own folder
        dest = s.dir / f"{day}-{n}"
        n += 1
    ds = build_review.build_dataset(data, kb)
    build_review.write_outputs(ds, dest, "review")
    (dest / "review.data.js").write_text(app_render.data_script(f"{s.slug}/{dest.name}/review", ds), encoding="utf-8")
    shutil.copyfile(s.apath, dest / "assessment.json")
    base = lcm.write_baseline(s, data, kb, "publish", snapshot=dest.name, code=code)
    (dest / "baseline.json").write_text(json.dumps({k: v for k, v in base.items() if k != "kb"} | {"kb": {k: v for k, v in base["kb"].items() if k != "units"}},
                                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    build_working(s)
    s.log("publish", f"Published snapshot {dest.name} ({VERDICT_LABEL.get(ds['meta']['verdict'])})",
          {"snapshot": dest.name, "kb": base["kb"].get("kb"), "code": (code or {}).get("head") or (code or {}).get("kind")})
    return dest


def explorer_data() -> dict:
    kb = kbmod.load()
    all_tags = json.loads((ROOT / "schemas/system-profile.schema.json").read_text())["properties"]["tags"]["items"]["enum"]
    a = {"schema_version": "1.0",
         "meta": {"system": "Knowledge base", "review_date": dt.date.today().isoformat(), "target": "AI-Gov knowledge base",
                  "review_type": "full", "reviewer": "aigov", "jurisdictions": ["global"],
                  "summary": "Every provision in the knowledge base with every profile tag switched on, so all show as applicable. Nothing is assessed."},
         "profile": {"name": "knowledge base", "review_target_type": "idea", "intended_purpose": "browse", "roles": [],
                     "tags": all_tags, "jurisdictions_in_scope": []}, "controls": []}
    data = build_review.build_dataset(a, kb)
    data["meta"]["verdict"] = "explorer"
    return data


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def find_reviews(base: Path) -> list[dict]:
    """Every built review (*.data.json) under base, as app catalog entries (paths relative to base)."""
    out = []
    reg = base.resolve() == REVIEWS.resolve()
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in ai_inventory.SKIP_DIRS - {"ai-governance"} and not d.startswith((".", "_"))
                       and d not in ("requests", "evidence")]
        for f in filenames:
            if not f.endswith(".data.json"):
                continue
            p = Path(dirpath) / f
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                data["meta"]["system"]
            except Exception:
                continue
            rel = p.relative_to(base).as_posix()
            rid = rel[: -len(".data.json")]
            files = {"json": rel}
            if p.with_name(f[: -len(".data.json")] + ".xlsx").exists():
                files["xlsx"] = rid + ".xlsx"
            e = app_render.catalog_entry(data, rid, files)
            folder = p.parent
            if reg and folder.parent.parent.resolve() == REVIEWS.resolve():
                e["system"] = folder.parent.name
                e["kind"] = "working" if folder.name == "current" else "snapshot"
                if e["kind"] == "working":
                    snaps = sorted([d for d in folder.parent.iterdir() if d.is_dir() and SNAP_RE.match(d.name)], reverse=True)
                    living = folder.parent / "assessment.json"
                    e["unpublished"] = not snaps or _hash(living) != _hash(snaps[0] / "assessment.json")
                    e["pending"] = sum(r["status"] in ("pending", "in-progress") for r in System(living).requests())
            else:
                e["kind"] = "snapshot"
            out.append(e)
    return sorted(out, key=lambda r: (r.get("kind") != "working", r["meta"].get("review_date", ""), r["meta"].get("system", "")), reverse=False)


def build_registry(quiet: bool = False) -> Path:
    """Write reviews/index.html (offline registry app) and reviews/README.md."""
    REVIEWS.mkdir(exist_ok=True)
    entries = []
    for e in find_reviews(REVIEWS):
        e["script"] = e["rid"] + ".data.js"
        if not (REVIEWS / e["script"]).exists():
            data = json.loads((REVIEWS / e["files"]["json"]).read_text(encoding="utf-8"))
            (REVIEWS / e["script"]).write_text(app_render.data_script(e["rid"], data), encoding="utf-8")
        entries.append(e)
    kbdir = REVIEWS / "_kb"
    kbdir.mkdir(exist_ok=True)
    kbdata = explorer_data()
    (kbdir / "kb.data.js").write_text(app_render.data_script("kb", kbdata), encoding="utf-8")
    boot = {"mode": "file", "portfolio": True, "lawbase": app_render.lawbase_for(REVIEWS / "index.html"), "reviews": entries + [app_render.catalog_entry(kbdata, "kb", script="_kb/kb.data.js")]}
    (REVIEWS / "index.html").write_text(app_render.render_app(boot, "AI systems · AI-Gov"), encoding="utf-8")
    _write_readme(entries)
    if not quiet:
        print(f"registry: {REVIEWS / 'index.html'} ({len(entries)} build(s))")
    return REVIEWS / "index.html"


def _write_readme(entries: list[dict]) -> None:
    by_sys: dict[str, list[dict]] = {}
    for e in entries:
        by_sys.setdefault(e.get("system") or e["meta"]["system"], []).append(e)
    lines = ["# AI system reviews", "",
             "Every application and agent reviewed with AI-Gov. Generated by `aigov`; do not edit by hand.", "",
             "Browse them in the app: open [`index.html`](index.html) in a browser (works offline), or run `./aigov serve --open`.", "",
             "| System | State | Verdict | Open findings (blocker / high / medium / low) | Mandatory gaps | Published snapshots |",
             "|---|---|---|---|---|---|"]
    def sortkey(kv):
        return max(x["meta"].get("review_date", "") for x in kv[1])
    for slug, es in sorted(by_sys.items(), key=sortkey, reverse=True):
        work = next((x for x in es if x.get("kind") == "working"), None)
        snaps = sorted([x for x in es if x.get("kind") != "working"], key=lambda x: x["meta"].get("review_date", ""), reverse=True)
        cur = work or snaps[0]
        m, c = cur["meta"], cur.get("counts", {})
        fs = c.get("findings_by_severity", {})
        state = ("working copy, unpublished changes" if work and work.get("unpublished") else "working copy = latest snapshot") if work else "snapshot"
        snap_links = ", ".join(f"[{x['meta'].get('review_date')}]({x['rid'].rsplit('/', 1)[0]}/) {VERDICT_LABEL.get(x['meta'].get('verdict'), '')}" for x in snaps) or "none yet"
        lines.append(f"| [{m['system']}]({slug}/) | {state} | {VERDICT_LABEL.get(m.get('verdict'), m.get('verdict'))} | "
                     f"{fs.get('blocker', 0)} / {fs.get('high', 0)} / {fs.get('medium', 0)} / {fs.get('low', 0)} | {c.get('mandatory_gaps', 0)} | {snap_links} |")
    lines += ["", "Each system folder holds the living `assessment.json`, its change log (`history.jsonl`), requests to the coding agent "
              "(`requests/`), external evidence such as red-team results (`evidence/`), the current build (`current/`) and dated, "
              "published snapshots.", "", "Not legal advice. Reviews support, and do not replace, qualified legal and compliance review.", ""]
    (REVIEWS / "README.md").write_text("\n".join(lines), encoding="utf-8")


# --------------------------------------------------------------------------- git

def git_commit(paths: list[Path], message: str) -> str:
    rel = [str(p.relative_to(ROOT)) for p in paths]
    subprocess.run(["git", "-C", str(ROOT), "add", "--", *rel], check=True, capture_output=True)
    r = subprocess.run(["git", "-C", str(ROOT), "commit", "-m", message, "--", *rel], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr) else ""


def wait_for_pending(timeout: float | None = None, poll: float = 2.0) -> tuple[System, dict] | None:
    t0 = time.time()
    while True:
        for s in systems():
            pend = [r for r in s.requests() if r["status"] == "pending"]
            if pend:
                return s, sorted(pend, key=lambda r: r["created"])[0]
        if timeout is not None and time.time() - t0 > timeout:
            return None
        time.sleep(poll)
