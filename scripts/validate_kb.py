#!/usr/bin/env python3
"""Validate the knowledge base's internal consistency.

Checks:
  * registry.yaml: unique ids, files exist, sections exist as '## <section>' headings,
    presets reference known ids, valid enums, last_verified is a date
  * jurisdiction files: YAML front matter present with last_verified and confidence
  * control-catalog.yaml: unique ids, valid severities, applies_if tags exist in the
    system-profile schema
  * requirements/provisions.yaml: unique ids, regime keys exist in the registry, controls
    exist, tags valid, dates valid; every control is linked from at least one provision
  * laws/: every imported instrument has a triage.yaml covering every article, section,
    annex and schedule paragraph; rules point at existing nodes and valid tags, roles,
    controls and provisions (scripts/law_tools.py check)
  * staleness: warns when last_verified is older than --stale-days (default 90)

Exit code 1 on errors (warnings do not fail unless --strict).
Requires PyYAML.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"in-force", "partially-in-force", "enacted-not-yet-applicable", "pending", "repealed", "stayed"}
KINDS = {"binding-law", "binding-regulation", "pending-bill", "soft-law", "treaty"}
CONFIDENCE = {"high", "medium", "low"}
SEVERITIES = {"blocker", "high", "medium", "low"}


def front_matter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    try:
        return yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"{path}: invalid front matter: {e}") from e


def as_date(v):
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stale-days", type=int, default=90)
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--today", help="override today's date (YYYY-MM-DD)")
    args = ap.parse_args(argv)
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()

    errors: list[str] = []
    warnings: list[str] = []

    reg = yaml.safe_load((ROOT / "jurisdictions/registry.yaml").read_text())
    jur = reg.get("jurisdictions", [])
    fw = reg.get("frameworks", [])
    ids = [j["id"] for j in jur] + [f["id"] for f in fw]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        errors.append(f"registry: duplicate ids {sorted(dupes)}")
    known = set(ids)

    for j in jur:
        jid = j.get("id")
        for key in ("name", "region", "kind", "status", "file", "applies_when", "last_verified", "confidence"):
            if key not in j:
                errors.append(f"registry[{jid}]: missing '{key}'")
        if j.get("kind") not in KINDS:
            errors.append(f"registry[{jid}]: invalid kind {j.get('kind')!r}")
        if j.get("status") not in STATUSES:
            errors.append(f"registry[{jid}]: invalid status {j.get('status')!r}")
        if j.get("confidence") not in CONFIDENCE:
            errors.append(f"registry[{jid}]: invalid confidence {j.get('confidence')!r}")
        path = ROOT / j.get("file", "")
        if not path.is_file():
            errors.append(f"registry[{jid}]: file not found {j.get('file')}")
            continue
        if j.get("section"):
            heading = re.compile(rf"^##\s+{re.escape(j['section'])}\s*$", re.M)
            if not heading.search(path.read_text(encoding="utf-8")):
                errors.append(f"registry[{jid}]: section '## {j['section']}' not found in {j['file']}")
        try:
            fm = front_matter(path)
        except ValueError as e:
            errors.append(str(e))
            continue
        if not fm:
            errors.append(f"{j['file']}: missing YAML front matter")
        else:
            for key in ("last_verified", "confidence"):
                if key not in fm:
                    errors.append(f"{j['file']}: front matter missing '{key}'")
        try:
            lv = as_date(j.get("last_verified"))
            age = (today - lv).days
            if age > args.stale_days:
                warnings.append(f"registry[{jid}]: last_verified {lv} is {age} days old (> {args.stale_days}); run the ai-law-refresh skill")
        except (TypeError, ValueError):
            errors.append(f"registry[{jid}]: last_verified is not a date")
        if j.get("confidence") == "low":
            warnings.append(f"registry[{jid}]: confidence is low; reviewers must verify against primary sources")

    for f in fw:
        if not (ROOT / f.get("file", "")).is_file():
            errors.append(f"registry framework[{f.get('id')}]: file not found {f.get('file')}")

    for name, members in (reg.get("presets") or {}).items():
        for m in members:
            if m not in known:
                errors.append(f"registry preset '{name}': unknown id {m!r}")

    schema = json.loads((ROOT / "schemas/system-profile.schema.json").read_text())
    valid_tags = set(schema["properties"]["tags"]["items"]["enum"]) | {"always"}

    cat = yaml.safe_load((ROOT / "controls/control-catalog.yaml").read_text())
    cids = [c["id"] for c in cat.get("controls", [])]
    cd = {i for i in cids if cids.count(i) > 1}
    if cd:
        errors.append(f"control-catalog: duplicate ids {sorted(cd)}")
    for c in cat.get("controls", []):
        cid = c.get("id")
        for key in ("title", "category", "applies_if", "requirement", "evidence", "severity_if_missing"):
            if key not in c:
                errors.append(f"control {cid}: missing '{key}'")
        if c.get("severity_if_missing") not in SEVERITIES:
            errors.append(f"control {cid}: invalid severity {c.get('severity_if_missing')!r}")
        for t in c.get("applies_if", []):
            if t not in valid_tags:
                errors.append(f"control {cid}: applies_if tag {t!r} not in system-profile schema")

    prov = yaml.safe_load((ROOT / "requirements/provisions.yaml").read_text())
    pids: list[str] = []
    linked: set[str] = set()
    for section in ("jurisdictions", "frameworks"):
        for rid, block in (prov.get(section) or {}).items():
            if rid not in known:
                errors.append(f"provisions: regime {rid!r} not in registry")
            for p in block.get("provisions", []):
                pid = p.get("id", "?")
                pids.append(pid)
                if not str(pid).startswith(rid + "/"):
                    errors.append(f"provision {pid}: id must start with '{rid}/'")
                for key in ("ref", "title", "obligation", "controls"):
                    if not p.get(key):
                        errors.append(f"provision {pid}: missing '{key}'")
                for cid in p.get("controls", []):
                    if cid not in cids:
                        errors.append(f"provision {pid}: unknown control {cid!r}")
                    linked.add(cid)
                for t in p.get("applies_if", []) + p.get("requires", []):
                    if t not in valid_tags:
                        errors.append(f"provision {pid}: tag {t!r} not in system-profile schema")
                if "applies_from" in p:
                    try:
                        as_date(p["applies_from"])
                    except (TypeError, ValueError):
                        errors.append(f"provision {pid}: applies_from is not a date")
    pd = {i for i in pids if pids.count(i) > 1}
    if pd:
        errors.append(f"provisions: duplicate ids {sorted(pd)}")
    for cid in cids:
        if cid not in linked:
            warnings.append(f"control {cid} is not linked from any provision")

    sys.path.insert(0, str(ROOT / "scripts"))
    import kb as kbmod
    import law_tools
    laws = kbmod.load_laws()
    le, _lw = law_tools.check(laws)
    errors.extend(le)

    # Incident reporting rules: ids unique, regime known, every basis resolves, kinds and flags known.
    import lifecycle as lcm
    units = {inst["id"]: {n["id"] for n, _p, _e, _o in kbmod.walk_units(inst)} for inst in laws}
    rules = yaml.safe_load((ROOT / "requirements/incident-reporting.yaml").read_text()).get("rules", [])
    rids = [r.get("id") for r in rules]
    if len(set(rids)) != len(rids):
        errors.append(f"incident-reporting: duplicate ids {sorted({i for i in rids if rids.count(i) > 1})}")
    for r in rules:
        rid = r.get("id")
        for key in ("regime", "title", "basis", "kinds", "to", "stages", "source"):
            if not r.get(key):
                errors.append(f"incident rule {rid}: missing '{key}'")
        if r.get("regime") not in known:
            errors.append(f"incident rule {rid}: regime {r.get('regime')!r} not in registry")
        for b in r.get("basis", []):
            inst, _, node = b.partition("#")
            if node and node not in units.get(inst, ()):
                errors.append(f"incident rule {rid}: article {b!r} not found in laws/{inst}")
            elif not node and b not in pids:
                errors.append(f"incident rule {rid}: unknown provision {b!r}")
        for k in r.get("kinds", []):
            if k not in lcm.KINDS:
                errors.append(f"incident rule {rid}: unknown kind {k!r}")
        sids = [s.get("id") for s in r.get("stages", [])]
        if len(set(sids)) != len(sids):
            errors.append(f"incident rule {rid}: duplicate stage ids")
        for s in r.get("stages", []):
            if "hours" in s and not (isinstance(s["hours"], int) and s["hours"] > 0):
                errors.append(f"incident rule {rid}:{s.get('id')}: hours must be a positive integer")
            for f in s.get("when", []):
                if f not in lcm.FLAGS:
                    errors.append(f"incident rule {rid}:{s.get('id')}: unknown flag {f!r}")

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    n_j, n_c = len(jur), len(cids)
    print(f"\nChecked {n_j} jurisdictions, {len(fw)} frameworks, {len(pids)} provisions, {n_c} controls, {len(laws)} full-text instruments: {len(errors)} errors, {len(warnings)} warnings")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
