"""Shared loader for the AI-Gov knowledge base.

Loads the registry, control catalog and provisions register, and computes
provision applicability for a given system profile. Used by build_review.py
and validate_kb.py. Requires PyYAML.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

STATUS_ORDER = ["gap", "partial", "unverified", "met"]  # worst first
CONTROL_STATUSES = {"gap", "partial", "unverified", "met", "not-applicable", "not-assessed"}
SEVERITIES = ["blocker", "high", "medium", "low", "info"]


def as_date(v) -> dt.date | None:
    if v is None or v == "":
        return None
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v))


@dataclass
class KB:
    registry: dict
    catalog: dict
    provisions: list[dict]

    @property
    def regimes(self) -> dict[str, dict]:
        out = {}
        for j in self.registry.get("jurisdictions", []):
            out[j["id"]] = {**j, "type": "jurisdiction"}
        for f in self.registry.get("frameworks", []):
            out[f["id"]] = {**f, "type": "framework", "status": "voluntary", "region": "framework"}
        return out

    @property
    def controls(self) -> dict[str, dict]:
        return {c["id"]: c for c in self.catalog.get("controls", [])}

    def resolve_jurisdictions(self, ids: list[str]) -> list[str]:
        presets = self.registry.get("presets", {})
        out: list[str] = []
        for i in ids:
            for x in presets.get(i, [i]):
                if x not in out:
                    out.append(x)
        return out


def load(root: Path = ROOT) -> KB:
    registry = yaml.safe_load((root / "jurisdictions/registry.yaml").read_text())
    catalog = yaml.safe_load((root / "controls/control-catalog.yaml").read_text())
    raw = yaml.safe_load((root / "requirements/provisions.yaml").read_text())
    provisions: list[dict] = []
    for section, is_framework in (("jurisdictions", False), ("frameworks", True)):
        for regime_id, block in (raw.get(section) or {}).items():
            for p in block.get("provisions", []):
                q = dict(p)
                q["regime"] = regime_id
                q["regime_type"] = "framework" if is_framework else "jurisdiction"
                q.setdefault("instrument", block.get("instrument", regime_id))
                q.setdefault("mandatory", not is_framework)
                q.setdefault("applies_if", [])
                q.setdefault("requires", [])
                q.setdefault("roles", [])
                q.setdefault("controls", [])
                q.setdefault("verify", False)
                q["applies_from"] = as_date(q.get("applies_from"))
                provisions.append(q)
    return KB(registry, catalog, provisions)


def applicability(p: dict, tags: set[str], roles: set[str], review_date: dt.date) -> tuple[str, str]:
    """Return (state, reason). state in applicable | upcoming | not-applicable."""
    ai = [t for t in p.get("applies_if", []) if t != "always"]
    if ai and not (set(ai) & tags):
        return "not-applicable", "None of the triggering profile tags present: " + ", ".join(ai)
    req = p.get("requires", [])
    missing = [t for t in req if t not in tags]
    if missing:
        return "not-applicable", "Requires profile tag(s): " + ", ".join(missing)
    pr = p.get("roles", [])
    if pr and roles and not (set(pr) & roles):
        return "not-applicable", "Binds role(s) " + ", ".join(pr) + "; organisation role(s): " + ", ".join(sorted(roles))
    af = p.get("applies_from")
    if af and af > review_date:
        return "upcoming", f"Applies from {af.isoformat()}"
    reason = "Triggered by: " + ", ".join(sorted(set(ai) & tags)) if ai else "Applies to all in-scope systems"
    if pr and not roles:
        reason += f" (role-dependent: {', '.join(pr)}; confirm organisation role)"
    return "applicable", reason


def worst_status(statuses: list[str]) -> str:
    relevant = [s for s in statuses if s in STATUS_ORDER]
    if not relevant:
        return "not-assessed"
    return min(relevant, key=STATUS_ORDER.index)


# --------------------------------------------------------------------------- full legal texts (laws/)

ASSESSED_KINDS = {"obligation", "prohibition", "classification", "right"}
REFERENCE_KINDS = {"definitions", "scope", "authorities", "enforcement", "amending", "final", "reference"}
TRIAGE_KINDS = ASSESSED_KINDS | REFERENCE_KINDS
UNIT_TYPES = {"article", "section", "annex"}


def load_laws(root: Path = ROOT, with_text: bool = True) -> list[dict]:
    """Instruments in laws/manifest.yaml (and laws/manifest.d/*.yaml) that have been imported, with tree and triage."""
    import json
    man = root / "laws" / "manifest.yaml"
    if not man.exists():
        return []
    entries = []
    for f in [man] + sorted((root / "laws" / "manifest.d").glob("*.yaml")):
        entries += (yaml.safe_load(f.read_text()) or {}).get("instruments") or []
    out = []
    for m in entries:
        d = root / "laws" / m["id"]
        if not (d / "tree.json").exists():
            continue
        t = json.loads((d / "tree.json").read_text(encoding="utf-8"))
        tri = yaml.safe_load((d / "triage.yaml").read_text()) if (d / "triage.yaml").exists() else {}
        if not with_text:
            strip_text(t["tree"])
        out.append({**m, "source_meta": t["source"], "tree": t["tree"], "rules": (tri or {}).get("rules") or {}})
    return out


def _snip(text: str, n: int = 90) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


def _first_text(n: dict) -> str:
    if n.get("text"):
        return n["text"]
    for c in n.get("children", []):
        t = _first_text(c)
        if t:
            return t
    return ""


def strip_text(n: dict) -> None:
    """Drop node text, keeping a short snippet where a node has no heading (e.g. US code sections)."""
    if not n.get("heading"):
        t = _first_text(n)
        if t:
            n["snip"] = _snip(t)
    n.pop("text", None)
    for c in n.get("children", []):
        strip_text(c)


def walk_units(inst: dict):
    """Yield (node, path, effective_rule, own_rule) for every item a review must account for:
    each article / section / annex / top-level schedule paragraph, plus any deeper node that
    has its own triage rule. path is the list of ancestor nodes (root first)."""
    rules = inst["rules"]

    def rec(n, path, eff, in_unit):
        own = rules.get(n["id"])
        if own is not None:
            # A rule with a kind replaces the inherited rule; one without a kind refines it.
            eff = dict(own) if own.get("kind") else {**eff, **own}
        is_unit = (n["type"] in UNIT_TYPES and not in_unit) or (n["type"] == "paragraph" and not in_unit)
        if is_unit or (in_unit and own is not None):
            yield n, path, eff, own
        for c in n.get("children", []):
            yield from rec(c, path + [n], eff, in_unit or is_unit)

    yield from rec(inst["tree"], [], dict(rules.get("root") or {}), False)


def node_label(n: dict) -> str:
    return " ".join(x for x in (n.get("num") or n["id"], n.get("heading") or "") if x)


def unit_texts(inst: dict) -> dict[str, list]:
    """node id -> [[num, text], ...] for every unit (the unit's own text, then each child paragraph)."""
    out = {}

    def flat(n, acc):
        if n.get("text") or n.get("num"):
            acc.append([n.get("num", "") if n["type"] == "paragraph" else "", n.get("text", "")])
        for c in n.get("children", []):
            flat(c, acc)

    for n, _p, _e, _o in walk_units(inst):
        if n["id"] in out:
            continue
        acc = [["", n.get("text", "")]] if n.get("text") else []
        for c in n.get("children", []):
            flat(c, acc)
        out[n["id"]] = acc
    return out


def write_text_js(inst: dict, root: Path = ROOT) -> Path:
    """laws/<id>/text.js: the unit texts as a script, so the app can load them offline (file://)."""
    import json
    p = root / "laws" / inst["id"] / "text.js"
    body = json.dumps(unit_texts(inst), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    p.write_text(f"(window.AIGOV_LAW=window.AIGOV_LAW||{{}})[{json.dumps(inst['id'])}]={body};\n", encoding="utf-8")
    return p


def node_ref(n: dict, path: list[dict]) -> tuple[str, str]:
    """Citation and heading for a unit, e.g. ("Article 50(1)", "Transparency obligations ...") or ("Schedule 1 para. 3", "...")."""
    num = n.get("num") or n["id"]
    own = n.get("heading") or n.get("snip") or _snip(_first_text(n))
    if n["type"] != "paragraph":
        return num, own
    unit = next((x for x in reversed(path) if x["type"] in UNIT_TYPES), None)
    if unit:
        pn = (n.get("num") or "").strip()
        pn = pn if pn.startswith("(") else f"({pn})"
        return f"{unit.get('num') or unit['id']}{pn}", unit.get("heading") or own
    sch = next((x for x in reversed(path) if x["type"] in ("schedule", "annex")), None)
    head = n.get("heading") or next((x.get("heading") for x in reversed(path) if x["type"] == "heading" and x.get("heading")), "") or own
    return (f"{sch.get('num') or sch['id']} {num}" if sch else num).replace("SCHEDULE", "Schedule"), head
