#!/usr/bin/env python3
"""Tools for the full legal texts in laws/.

  python3 scripts/law_tools.py outline <id> [--units] [--max-depth N]
      The tree of an instrument without its text: node id, type, number, heading, and the
      triage kind each node currently resolves to. Use it to plan triage.yaml.
  python3 scripts/law_tools.py show <id> <node-id>
      The text of one node and everything under it.
  python3 scripts/law_tools.py check [<id> ...]
      Triage coverage and consistency. Exits 1 on errors.
  python3 scripts/law_tools.py stats
      Units and triage coverage per instrument.
  python3 scripts/law_tools.py jsgen [<id> ...]
      Regenerate laws/<id>/text.js (the text the app shows), e.g. after changing the tree.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import kb as kbmod

ROOT = Path(__file__).resolve().parent.parent
VALID_KEYS = {"kind", "applies_if", "requires", "roles", "applies_from", "until", "decide", "controls", "provisions", "note"}


def _laws(ids=None, with_text=False):
    laws = kbmod.load_laws(with_text=with_text)
    if ids:
        known = {l["id"] for l in laws}
        missing = set(ids) - known
        if missing:
            sys.exit(f"not imported: {', '.join(sorted(missing))}")
        laws = [l for l in laws if l["id"] in ids]
    return laws


def find(n, nid):
    if n["id"] == nid:
        return n
    for c in n.get("children", []):
        r = find(c, nid)
        if r:
            return r
    return None


def all_ids(n, out=None):
    out = set() if out is None else out
    out.add(n["id"])
    for c in n.get("children", []):
        all_ids(c, out)
    return out


def cmd_outline(a) -> int:
    inst = _laws([a.id])[0]
    rules = inst["rules"]
    eff_by_id = {n["id"]: eff for n, _p, eff, _o in kbmod.walk_units(inst)}

    def rec(n, depth, inherited):
        own = rules.get(n["id"])
        eff = dict(own) if own and own.get("kind") else {**inherited, **(own or {})}
        if n["type"] != "act":
            is_unit = n["id"] in eff_by_id
            if not a.units or is_unit or n["type"] not in ("paragraph",):
                if a.max_depth is None or depth <= a.max_depth:
                    if not (a.units and n["type"] == "paragraph" and not is_unit):
                        k = eff.get("kind", "—")
                        mark = "*" if own else " "
                        print(f"{'  ' * (depth - 1)}{n['id']:28} {n['type']:9} {mark}{k:14} {(n.get('num') or '')[:14]:14} {(n.get('heading') or '')[:70]}")
        if n["type"] == "paragraph" and a.units:
            return
        for c in n.get("children", []):
            if a.units and n["type"] in kbmod.UNIT_TYPES:
                continue
            rec(c, depth + 1, eff)

    rec(inst["tree"], 0, dict(rules.get("root") or {}))
    return 0


def cmd_show(a) -> int:
    inst = _laws([a.id], with_text=True)[0]
    n = find(inst["tree"], a.node)
    if not n:
        sys.exit(f"no node {a.node!r} in {a.id}")

    def rec(x, d):
        print(f"{'  ' * d}[{x['id']}] {x.get('num', '')} {x.get('heading', '')}".rstrip())
        if x.get("text"):
            for line in x["text"].splitlines():
                print(f"{'  ' * d}  {line}")
        for c in x.get("children", []):
            rec(c, d + 1)
    rec(n, 0)
    return 0


def check(laws, kb=None) -> tuple[list[str], list[str]]:
    kb = kb or kbmod.load()
    schema = json.loads((ROOT / "schemas/system-profile.schema.json").read_text())["properties"]
    tags = set(schema["tags"]["items"]["enum"])
    roles = set(schema["roles"]["items"]["enum"])
    controls = set(kb.controls)
    provs = {p["id"] for p in kb.provisions}
    regimes = {j["id"] for j in kb.registry.get("jurisdictions", [])}
    errors, warnings = [], []
    for inst in laws:
        iid = inst["id"]
        if inst["regime"] not in regimes:
            errors.append(f"{iid}: regime {inst['regime']!r} not in registry")
        if not inst["rules"]:
            errors.append(f"{iid}: no triage.yaml (every article must be triaged)")
            continue
        ids = all_ids(inst["tree"])
        for nid, r in inst["rules"].items():
            where = f"{iid}#{nid}"
            if nid != "root" and nid not in ids:
                errors.append(f"{where}: rule for a node that does not exist")
            if not isinstance(r, dict):
                errors.append(f"{where}: rule must be a mapping")
                continue
            for k in set(r) - VALID_KEYS:
                errors.append(f"{where}: unknown field {k!r}")
            if "kind" in r and r["kind"] not in kbmod.TRIAGE_KINDS:
                errors.append(f"{where}: unknown kind {r['kind']!r}")
            for t in list(r.get("applies_if", [])) + list(r.get("requires", [])):
                if t not in tags:
                    errors.append(f"{where}: tag {t!r} not in system-profile schema")
            for ro in r.get("roles", []):
                if ro not in roles:
                    errors.append(f"{where}: role {ro!r} not in system-profile schema")
            for c in r.get("controls", []):
                if c not in controls:
                    errors.append(f"{where}: unknown control {c!r}")
            for p in r.get("provisions", []):
                if p not in provs:
                    errors.append(f"{where}: unknown provision {p!r}")
            for dk in ("applies_from", "until"):
                if dk in r:
                    try:
                        kbmod.as_date(r[dk])
                    except ValueError:
                        errors.append(f"{where}: {dk} is not an ISO date")
            if r.get("decide") not in (None, "reviewer"):
                errors.append(f"{where}: decide must be 'reviewer'")
        untriaged = []
        for n, _p, eff, _own in kbmod.walk_units(inst):
            k = eff.get("kind")
            if not k:
                untriaged.append(n["id"])
            elif k in kbmod.ASSESSED_KINDS and not eff.get("controls") and not eff.get("provisions") and eff.get("decide") != "reviewer":
                warnings.append(f"{iid}#{n['id']}: {k} with no controls, provisions or reviewer decision; it can only be marked by a reviewer")
        if untriaged:
            errors.append(f"{iid}: {len(untriaged)} unit(s) without a triage kind: {', '.join(untriaged[:12])}{' …' if len(untriaged) > 12 else ''}")
    return errors, warnings


def cmd_check(a) -> int:
    errors, warnings = check(_laws(a.ids))
    for w in warnings if a.verbose else []:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def cmd_stats(a) -> int:
    tot = Counter()
    for inst in _laws():
        c = Counter()
        for _n, _p, eff, _o in kbmod.walk_units(inst):
            k = eff.get("kind")
            c["units"] += 1
            c["triaged"] += 1 if k else 0
            c["assessed"] += 1 if k in kbmod.ASSESSED_KINDS else 0
            c["reviewer"] += 1 if k in kbmod.ASSESSED_KINDS and eff.get("decide") == "reviewer" else 0
        tot.update(c)
        print(f"  {inst['id']:24} {c['units']:5} units  {c['triaged']:5} triaged  {c['assessed']:5} assessed  {c['reviewer']:5} need reviewer")
    print(f"  {'TOTAL':24} {tot['units']:5} units  {tot['triaged']:5} triaged  {tot['assessed']:5} assessed  {tot['reviewer']:5} need reviewer")
    return 0


def cmd_jsgen(a) -> int:
    for inst in _laws(a.ids, with_text=True):
        print(kbmod.write_text_js(inst).relative_to(ROOT))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("outline"); o.add_argument("id"); o.add_argument("--units", action="store_true"); o.add_argument("--max-depth", type=int)
    s = sub.add_parser("show"); s.add_argument("id"); s.add_argument("node")
    c = sub.add_parser("check"); c.add_argument("ids", nargs="*"); c.add_argument("-v", "--verbose", action="store_true")
    sub.add_parser("stats")
    j = sub.add_parser("jsgen", help="write laws/<id>/text.js for the app"); j.add_argument("ids", nargs="*")
    a = ap.parse_args(argv)
    return {"outline": cmd_outline, "show": cmd_show, "check": cmd_check, "stats": cmd_stats, "jsgen": cmd_jsgen}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
