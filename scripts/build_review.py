#!/usr/bin/env python3
"""Build the human-review outputs for an AI governance assessment.

Takes the reviewer's assessment JSON (schemas/assessment.schema.json), merges it with
the knowledge base (provisions register, control catalog, registry), and produces:

  * <out>/<name>.html : self-contained, offline traceability dashboard
                        (open it directly, or browse with `aigov serve`)
  * <out>/<name>.xlsx : workbook for auditors (legislative matrix, coverage matrix,
                        controls, findings, evidence register, components...)
  * <out>/<name>.data.json : the merged traceability dataset (for other tools)

Usage:
  python3 scripts/build_review.py ASSESSMENT.json [--out DIR] [--name NAME] [--no-xlsx]

Requires PyYAML; openpyxl for XLSX; jsonschema (optional) for schema validation.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb as kbmod  # noqa: E402
import app_render  # noqa: E402

ROOT = kbmod.ROOT
SEV_RANK = {s: i for i, s in enumerate(kbmod.SEVERITIES)}


# --------------------------------------------------------------------------- validation

def validate(assessment: dict, kb: kbmod.KB) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        import jsonschema
        from referencing import Registry, Resource

        schemas = {}
        for name in ("assessment.schema.json", "system-profile.schema.json"):
            s = json.loads((ROOT / "schemas" / name).read_text())
            schemas[s["$id"]] = Resource.from_contents(s)
        registry = Registry().with_resources(schemas.items())
        main = json.loads((ROOT / "schemas/assessment.schema.json").read_text())
        v = jsonschema.Draft202012Validator(main, registry=registry)
        for e in sorted(v.iter_errors(assessment), key=lambda e: list(e.path)):
            loc = "/".join(str(p) for p in e.path) or "(root)"
            errors.append(f"schema: {loc}: {e.message}")
    except ImportError:
        warnings.append("jsonschema not installed; skipped schema validation")

    controls = kb.controls
    prov_ids = {p["id"] for p in kb.provisions}
    comp_ids = {c["id"] for c in assessment.get("components", [])}
    find_ids = {f["id"] for f in assessment.get("findings", [])}
    regimes = kb.regimes
    for j in kb.resolve_jurisdictions(assessment.get("meta", {}).get("jurisdictions", [])):
        if j not in regimes:
            errors.append(f"meta.jurisdictions: unknown id or preset {j!r}")
    for comp in assessment.get("components", []):
        for ref in comp.get("connects_to", []):
            if ref not in comp_ids:
                errors.append(f"components[{comp['id']}].connects_to: unknown component {ref!r}")
    for c in assessment.get("controls", []):
        if c["id"] not in controls:
            errors.append(f"controls: unknown control {c['id']!r}")
        for ref in c.get("components", []):
            if ref not in comp_ids:
                errors.append(f"controls[{c['id']}]: unknown component {ref!r}")
        for ref in c.get("findings", []):
            if ref not in find_ids:
                errors.append(f"controls[{c['id']}]: unknown finding {ref!r}")
    for f in assessment.get("findings", []):
        for ref in f.get("controls", []):
            if ref not in controls:
                errors.append(f"findings[{f['id']}]: unknown control {ref!r}")
        for ref in f.get("provisions", []):
            if ref not in prov_ids:
                errors.append(f"findings[{f['id']}]: unknown provision {ref!r}")
        for ref in f.get("components", []):
            if ref not in comp_ids:
                errors.append(f"findings[{f['id']}]: unknown component {ref!r}")
    test_ids = {t["id"] for t in assessment.get("test_runs", [])}
    for t in assessment.get("test_runs", []):
        for ref in t.get("controls", []):
            if ref not in controls:
                errors.append(f"test_runs[{t['id']}]: unknown control {ref!r}")
        for ref in t.get("components", []):
            if ref not in comp_ids:
                errors.append(f"test_runs[{t['id']}]: unknown component {ref!r}")
    for c in assessment.get("controls", []):
        for e in c.get("evidence", []):
            if e.get("kind") == "test" and re.fullmatch(r"T-\d{3}", e.get("ref", "")) and e["ref"] not in test_ids:
                errors.append(f"controls[{c['id']}].evidence: unknown test run {e['ref']!r}")
    if assessment.get("article_decisions"):
        import fnmatch
        ids = {f"{inst['id']}#{n['id']}" for inst in kbmod.load_laws(with_text=False) for n, *_ in kbmod.walk_units(inst)}
        for d in assessment["article_decisions"]:
            pat = d["id"]
            if not (pat in ids or (any(ch in pat for ch in "*?[") and any(fnmatch.fnmatchcase(i, pat) for i in ids))):
                errors.append(f"article_decisions: {pat!r} matches no article of the full legal texts")
    for o in assessment.get("provision_overrides", []):
        if o["id"] not in prov_ids:
            errors.append(f"provision_overrides: unknown provision {o['id']!r}")
    for c in assessment.get("classification", []):
        for ref in c.get("provisions", []):
            if ref not in prov_ids:
                errors.append(f"classification[{c['jurisdiction']}]: unknown provision {ref!r}")
    return errors, warnings


# --------------------------------------------------------------------------- merge

# --------------------------------------------------------------------------- full legal texts

def _decision_for(item_id: str, decisions: list[dict]) -> dict | None:
    """Exact id first, then the most specific matching pattern (fnmatch, e.g. uk-cca-1974-text#*)."""
    import fnmatch
    exact = [d for d in decisions if d["id"] == item_id]
    if exact:
        return exact[-1]
    pats = [d for d in decisions if any(ch in d["id"] for ch in "*?[") and fnmatch.fnmatchcase(item_id, d["id"])]
    return max(pats, key=lambda d: len(d["id"])) if pats else None


def article_items(a: dict, laws: list[dict], in_scope: list[str], tags: set, roles: set, review_date, ctl_status: dict,
                  prov_status: dict) -> tuple[list[dict], list[dict]]:
    """Every assessable unit of every in-scope full-text instrument, with its state for this system."""
    decisions = a.get("article_decisions", [])
    items, instruments = [], []
    for inst in laws:
        if inst["regime"] not in in_scope:
            continue
        sm = inst["source_meta"]
        counts = Counter()
        for n, path, eff, _own in kbmod.walk_units(inst):
            kind = eff.get("kind") or "untriaged"
            iid = f"{inst['id']}#{n['id']}"
            ref, title = kbmod.node_ref(n, path)
            it = {"id": iid, "inst": inst["id"], "node": n["id"], "regime": inst["regime"], "ref": ref,
                  "title": title, "path": [kbmod.node_label(x) for x in path if x["type"] not in ("act",) and x["type"] not in kbmod.UNIT_TYPES],
                  "kind": kind}
            for k in ("controls", "provisions", "note"):
                if eff.get(k):
                    it[k] = eff[k]
            af = kbmod.as_date(eff.get("applies_from")) if eff.get("applies_from") else None
            if af:
                it["applies_from"] = af.isoformat()
            if eff.get("decide") == "reviewer":
                it["decide"] = True
            d = _decision_for(iid, decisions)
            if d:
                it["decision"] = {k: d[k] for k in ("applies", "status", "rationale", "decided_by", "date", "evidence") if k in d}
            state, reason, status = _item_state(kind, eff, tags, roles, review_date, af, d)
            if state in ("applies", "upcoming"):
                if d and d.get("status"):
                    status = d["status"]
                elif eff.get("controls"):
                    st = [ctl_status.get(c, "not-assessed") for c in eff["controls"]]
                    st = [x for x in st if x != "not-applicable"]
                    status = kbmod.worst_status(st) if st else "n/a"
                elif eff.get("provisions"):
                    status = kbmod.worst_status([prov_status.get(x, "not-assessed") for x in eff["provisions"]])
                else:
                    status = "unverified"
            it.update({"state": state, "reason": reason, "status": status})
            counts[state] += 1
            items.append(it)
        instruments.append({"id": inst["id"], "regime": inst["regime"], "title": inst["title"], "form": inst.get("form"),
                            "version": sm.get("version"), "url": sm.get("url"), "licence": sm.get("licence"),
                            "retrieved": sm.get("retrieved"), "unapplied_effects": sm.get("unapplied_effects"),
                            "counts": dict(counts)})
    return items, instruments


def _item_state(kind, eff, tags, roles, review_date, af, d):
    if kind == "untriaged":
        if d is not None:
            return ("applies" if d.get("applies") else "not-applicable"), "Reviewer: " + d.get("rationale", ""), (d.get("status") or "unverified") if d.get("applies") else "n/a"
        return "needs-decision", "Not yet triaged in the knowledge base: a reviewer must decide whether it binds this system", "n/a"
    if kind in kbmod.REFERENCE_KINDS:
        return "reference", f"Not an obligation on organisations ({kind})", "n/a"
    ai = [t for t in eff.get("applies_if", []) if t != "always"]
    if ai and not (set(ai) & tags):
        return "not-applicable", "None of the triggering profile tags present: " + ", ".join(ai), "n/a"
    missing = [t for t in eff.get("requires", []) if t not in tags]
    if missing:
        return "not-applicable", "Requires profile tag(s): " + ", ".join(missing), "n/a"
    until = kbmod.as_date(eff.get("until")) if eff.get("until") else None
    if until and until < review_date:
        return "not-applicable", f"Stopped applying on {until.isoformat()}", "n/a"
    pr = eff.get("roles", [])
    if pr and roles and not (set(pr) & roles):
        return "not-applicable", "Binds role(s) " + ", ".join(pr) + "; organisation role(s): " + ", ".join(sorted(roles)), "n/a"
    if d is not None:
        if not d.get("applies"):
            return "not-applicable", "Reviewer: " + d.get("rationale", ""), "n/a"
        why = "Reviewer confirmed it applies: " + d.get("rationale", "")
    elif eff.get("decide") == "reviewer" or (pr and not roles):
        need = "confirm organisation role (" + ", ".join(pr) + ")" if pr and not roles else "a reviewer must decide from the facts"
        return "needs-decision", f"Conditions met by the profile; {need}" + (f". {eff['note']}" if eff.get("note") else ""), "n/a"
    else:
        trig = sorted((set(ai) | set(eff.get("requires", []))) & tags)
        why = "Triggered by: " + ", ".join(trig) if trig else "Applies to all systems in scope"
    if af and af > review_date:
        return "upcoming", f"{why}. Applies from {af.isoformat()}", "not-assessed"
    return "applies", why, "not-assessed"


# Per-jurisdiction legal answer, worst first. Never "compliant": the best result is
# "no legal blockers found", which still needs legal sign-off.
LEGAL_ORDER = ["unlawful", "unconfirmed", "action-due", "no-blockers"]
LEGAL_TO_VERDICT = {"unlawful": "blocked", "unconfirmed": "not-ready",
                    "action-due": "ready-with-conditions", "no-blockers": "ready"}
LEGAL_LABEL = {"unlawful": "Cannot lawfully operate", "unconfirmed": "Lawfulness not established",
               "action-due": "Lawful now, action due", "no-blockers": "No legal blockers found"}
COUNTRY_NAME = {"eu": "European Union"}


def worst_legal(vs: list[str]) -> str:
    return min(vs, key=LEGAL_ORDER.index) if vs else "no-blockers"


def legal_verdicts(in_scope, regimes, provisions, screen, review_date, items=None) -> list[dict]:
    """One answer per jurisdiction (the EU's instruments are grouped as one), from
    binding, mandatory provisions and the prohibited-practice screen only."""
    groups: dict[str, list[str]] = {}
    for rid in in_scope:
        r = regimes.get(rid, {})
        if r.get("type") != "jurisdiction":
            continue
        key = "eu" if r.get("region") == "eu" else rid
        groups.setdefault(key, []).append(rid)
    out = []
    for key, rids in groups.items():
        reasons, blocking, gaps, unconfirmed, due = [], [], [], [], []
        a_gap, a_unconf, a_due, a_dec = [], [], [], []
        verdict = "no-blockers"
        mine = [i for i in (items or []) if i["regime"] in rids]
        covered = {pid for i in mine for pid in i.get("provisions", [])}
        for s in screen:
            if s.get("jurisdiction") not in rids:
                continue
            if s.get("result") == "fail":
                verdict = "unlawful"
                reasons.append(f"Prohibited or unlawful practice ({rid_name(regimes, s['jurisdiction'])}): {s.get('rationale', '')}".strip())
                blocking += s.get("provisions", [])
            elif s.get("result") == "uncertain":
                verdict = worst_legal([verdict, "unconfirmed"])
                reasons.append(f"Prohibited-practice screen uncertain ({rid_name(regimes, s['jurisdiction'])}): {s.get('rationale', '')}".strip())
        if not any(s.get("jurisdiction") in rids for s in screen):
            verdict = worst_legal([verdict, "unconfirmed"])
            reasons.append("Prohibited-practice screen not done for this jurisdiction.")
        for i in mine:
            if i["kind"] not in kbmod.ASSESSED_KINDS and i["kind"] != "untriaged":
                continue
            if i["state"] == "needs-decision":
                a_dec.append(i["id"])
            elif i["state"] == "applies" and i["status"] == "gap":
                a_gap.append(i["id"])
            elif i["state"] == "applies" and i["status"] not in ("met", "n/a"):
                a_unconf.append(i["id"])
            elif i["state"] == "upcoming" and i["status"] not in ("met", "n/a"):
                a_due.append({"provision": i["id"], "applies_from": i.get("applies_from")})
        if a_gap:
            verdict = "unlawful"
            blocking += a_gap
            reasons.append(f"{len(a_gap)} article(s) of the full legal text that apply now are not met.")
        if a_unconf or a_dec:
            verdict = worst_legal([verdict, "unconfirmed"])
            unconfirmed += a_unconf + a_dec
            if a_unconf:
                reasons.append(f"{len(a_unconf)} article(s) that apply now are only partly met, not assessed or not verified.")
            if a_dec:
                reasons.append(f"{len(a_dec)} article(s) need a reviewer decision on whether they apply (aigov decide).")
        if a_due:
            verdict = worst_legal([verdict, "action-due"])
            due += a_due
            reasons.append(f"{len(a_due)} article(s) not in force yet are not met; the first applies from {min(x['applies_from'] for x in a_due)}.")
        for p in provisions:
            if p["regime"] not in rids or not p["mandatory"] or p["status"] in ("met", "n/a", "not-applicable"):
                continue
            if p["id"] in covered:
                continue  # represented by the article(s) of the full text above
            if p["applicability"] in ("applicable", "uncertain"):
                if p["status"] == "gap" and p["applicability"] == "applicable":
                    verdict = "unlawful"
                    blocking.append(p["id"])
                    gaps.append(p["id"])
                else:
                    verdict = worst_legal([verdict, "unconfirmed"])
                    unconfirmed.append(p["id"])
            elif p["applicability"] == "upcoming":
                verdict = worst_legal([verdict, "action-due"])
                due.append({"provision": p["id"], "applies_from": p["applies_from"]})
        p_unconf = [x for x in unconfirmed if x not in a_unconf and x not in a_dec]
        p_due = [x for x in due if x not in a_due]
        if gaps:
            reasons.append(f"{len(gaps)} summarised legal obligation(s) in force now are not met.")
        if p_unconf:
            reasons.append(f"{len(p_unconf)} summarised legal obligation(s) in force now are only partly met or not yet verified.")
        if p_due:
            reasons.append(f"{len(p_due)} summarised obligation(s) not in force yet are not met; the first applies from {min(d['applies_from'] for d in p_due)}.")
        if verdict == "no-blockers":
            reasons.append("Every binding obligation that applies now was assessed as met. Needs legal sign-off.")
        if not mine:
            reasons.append("No full legal text in the knowledge base for this jurisdiction; assessed against summarised obligations only.")
        r0 = regimes.get(rids[0], {})
        out.append({
            "id": key, "name": COUNTRY_NAME.get(key) or str(r0.get("name", key)).split(" (")[0],
            "laws": rids, "verdict": verdict, "label": LEGAL_LABEL[verdict], "reasons": reasons,
            "blocking": sorted(set(blocking)), "unconfirmed": sorted(set(unconfirmed)),
            "due": sorted(due, key=lambda d: (d["applies_from"] or "", d["provision"])),
            "articles": {"gap": len(a_gap), "unconfirmed": len(a_unconf), "needs_decision": len(a_dec), "due": len(a_due),
                         "applies": sum(1 for i in mine if i["state"] == "applies" and i["kind"] in kbmod.ASSESSED_KINDS),
                         "total": len(mine)},
        })
    out.sort(key=lambda j: (LEGAL_ORDER.index(j["verdict"]), j["name"]))
    return out


def print_legal(meta: dict) -> None:
    """Print the per-jurisdiction legal answer (used by build_review and aigov)."""
    rows = meta.get("legal", [])
    if not rows:
        return
    print("\nCan it lawfully operate? (analysis for legal sign-off, not legal advice)")
    for j in rows:
        print(f"  {j['name'][:34]:34} {j['label'].upper()}")
        for r in j["reasons"]:
            print(f"      - {r[:160]}")


def rid_name(regimes, rid):
    return str(regimes.get(rid, {}).get("name", rid)).split(" (")[0]


def build_dataset(a: dict, kb: kbmod.KB, laws: list[dict] | None = None) -> dict:
    meta = dict(a["meta"])
    # a living record is evaluated as of today (meta.as_of); a snapshot as of its review date
    review_date = kbmod.as_date(meta.get("as_of") or meta["review_date"])
    profile = a.get("profile", {})
    tags = set(profile.get("tags", []))
    roles = set(profile.get("roles", []))
    regimes = kb.regimes
    # Only binding law decides the verdict. Frameworks (NIST, ISO, OWASP, Microsoft RAI)
    # are opt-in: they are included only when listed by id in meta.jurisdictions.
    in_scope = kb.resolve_jurisdictions(meta.get("jurisdictions", []))
    meta["jurisdictions_resolved"] = in_scope
    meta.setdefault("disclaimer", "Automated pre-production governance assessment to support, not replace, review by qualified legal, privacy and compliance professionals. Not legal advice.")

    catalog = kb.controls
    assessed = {c["id"]: c for c in a.get("controls", [])}
    overrides = {o["id"]: o for o in a.get("provision_overrides", [])}
    findings = a.get("findings", [])
    findings_by_control: dict[str, list[str]] = defaultdict(list)
    for f in findings:
        for cid in f.get("controls", []):
            findings_by_control[cid].append(f["id"])

    # ---- provisions
    provisions = []
    for p in kb.provisions:
        if p["regime"] not in in_scope:
            continue
        state, reason = kbmod.applicability(p, tags, roles, review_date)
        o = overrides.get(p["id"])
        overridden = False
        if o and o.get("applicability"):
            state, reason, overridden = o["applicability"], o["rationale"], True
        elif o:
            reason = f"{reason}. Reviewer note: {o['rationale']}"
        ctl_status = {cid: assessed.get(cid, {}).get("status", "not-assessed") for cid in p["controls"]}
        if state == "not-applicable":
            status = "n/a"
        else:
            status = kbmod.worst_status([s for s in ctl_status.values() if s != "not-applicable"])
            if all(s == "not-applicable" for s in ctl_status.values()) and ctl_status:
                status = "n/a"
        if o and o.get("status"):
            status = o["status"]
        fids = sorted({fid for cid in p["controls"] for fid in findings_by_control.get(cid, [])})
        provisions.append({
            "id": p["id"], "regime": p["regime"], "regime_type": p["regime_type"],
            "instrument": p["instrument"], "ref": p["ref"], "group": p.get("group", ""),
            "title": p["title"], "obligation": p.get("obligation", ""),
            "mandatory": bool(p["mandatory"]), "verify": bool(p["verify"]),
            "applies_from": p["applies_from"].isoformat() if p["applies_from"] else None,
            "applies_if": p["applies_if"], "requires": p["requires"], "roles": p["roles"],
            "applicability": state, "applicability_reason": reason, "overridden": overridden,
            "controls": p["controls"], "control_status": ctl_status, "status": status,
            "findings": fids,
        })
    prov_by_id = {p["id"]: p for p in provisions}

    # ---- controls
    controls = []
    for cid, c in catalog.items():
        ac = assessed.get(cid)
        linked = [p for p in provisions if cid in p["controls"]]
        app_linked = [p for p in linked if p["applicability"] in ("applicable", "upcoming", "uncertain")]
        if ac is None and not app_linked:
            continue  # not relevant to this system
        status = ac["status"] if ac else "not-assessed"
        controls.append({
            "id": cid, "title": c["title"], "category": c["category"],
            "requirement": c["requirement"], "expected_evidence": c.get("evidence", []),
            "default_severity": c.get("severity_if_missing"),
            "status": status, "severity": (ac or {}).get("severity") or (c.get("severity_if_missing") if status in ("gap", "partial") else None),
            "summary": (ac or {}).get("summary", ""), "measures": (ac or {}).get("measures", []),
            "evidence": (ac or {}).get("evidence", []), "components": (ac or {}).get("components", []),
            "findings": sorted(set((ac or {}).get("findings", [])) | set(findings_by_control.get(cid, []))),
            "provisions": [p["id"] for p in app_linked],
            "provisions_mandatory": [p["id"] for p in app_linked if p["mandatory"]],
            "regimes": sorted({p["regime"] for p in app_linked}),
            "tests": [t["id"] for t in a.get("test_runs", []) if cid in t.get("controls", [])],
        })

    # ---- findings: derive provisions where not given
    out_findings = []
    for f in findings:
        g = dict(f)
        g.setdefault("status", "open")
        if not g.get("provisions"):
            g["provisions"] = sorted({pid for cid in f.get("controls", []) for pid in
                                      next((c["provisions"] for c in controls if c["id"] == cid), [])})
        g["regimes"] = sorted({prov_by_id[pid]["regime"] for pid in g["provisions"] if pid in prov_by_id})
        out_findings.append(g)
    out_findings.sort(key=lambda f: (SEV_RANK.get(f["severity"], 9), f["id"]))

    # ---- components: back-links
    comps = []
    for c in a.get("components", []):
        cc = dict(c)
        cc["controls"] = [x["id"] for x in controls if c["id"] in x["components"]]
        cc["findings"] = [f["id"] for f in out_findings if c["id"] in f.get("components", [])]
        comps.append(cc)

    # ---- regimes summary
    regime_rows = []
    for rid in in_scope:
        r = regimes.get(rid, {"id": rid, "name": rid})
        ps = [p for p in provisions if p["regime"] == rid]
        cnt = Counter(p["status"] for p in ps if p["applicability"] != "not-applicable")
        regime_rows.append({
            "id": rid, "name": r.get("name", rid), "type": r.get("type"), "region": r.get("region"),
            "status": r.get("status"), "kind": r.get("kind"),
            "last_verified": str(r.get("last_verified", "")) or None, "confidence": r.get("confidence"),
            "file": r.get("file"),
            "provisions_total": len(ps),
            "applicable": sum(1 for p in ps if p["applicability"] == "applicable"),
            "upcoming": sum(1 for p in ps if p["applicability"] == "upcoming"),
            "not_applicable": sum(1 for p in ps if p["applicability"] == "not-applicable"),
            "status_counts": dict(cnt),
        })

    # ---- currency
    cur_in = {c["id"]: c for c in a.get("currency", [])}
    currency = []
    for r in regime_rows:
        if r["type"] != "jurisdiction":
            continue
        lv = kbmod.as_date(r["last_verified"]) if r["last_verified"] else None
        c = cur_in.get(r["id"], {})
        currency.append({"id": r["id"], "name": r["name"], "last_verified": r["last_verified"],
                         "age_days": (review_date - lv).days if lv else None,
                         "confidence": r["confidence"],
                         "live_check_performed": c.get("live_check_performed", False),
                         "notes": c.get("notes", "")})

    # ---- full legal texts: every article of every in-scope instrument
    ctl_status = {c["id"]: c["status"] for c in controls}
    for cid, ac in assessed.items():
        ctl_status.setdefault(cid, ac.get("status", "not-assessed"))
    items, instruments = article_items(a, laws if laws is not None else kbmod.load_laws(with_text=False), in_scope, tags, roles,
                                       review_date, ctl_status, {p["id"]: p["status"] for p in provisions})

    # ---- legal verdict: can the system lawfully operate in each jurisdiction?
    legal = legal_verdicts(in_scope, regimes, provisions, a.get("prohibited_screen", []), review_date, items)
    meta["legal"] = legal
    meta["verdict"] = LEGAL_TO_VERDICT[worst_legal([j["verdict"] for j in legal])] if legal else "ready"
    meta["generated_at"] = dt.datetime.now().isoformat(timespec="seconds")

    counts = {
        "findings_by_severity": dict(Counter(f["severity"] for f in out_findings if f.get("status") == "open")),
        "controls_by_status": dict(Counter(c["status"] for c in controls)),
        "provisions_by_status": dict(Counter(p["status"] for p in provisions if p["applicability"] in ("applicable", "upcoming", "uncertain"))),
        "provisions_by_applicability": dict(Counter(p["applicability"] for p in provisions)),
        "mandatory_gaps": sum(1 for p in provisions if p["mandatory"] and p["applicability"] in ("applicable", "upcoming") and p["status"] in ("gap", "partial")),
        "articles_by_state": dict(Counter(i["state"] for i in items)),
        "articles_needing_decision": sum(1 for i in items if i["state"] == "needs-decision"),
    }

    out = {
        "meta": meta, "profile": profile, "counts": counts,
        "classification": a.get("classification", []),
        "prohibited_screen": a.get("prohibited_screen", []),
        "regimes": regime_rows, "provisions": provisions, "controls": controls,
        "findings": out_findings, "components": comps,
        "open_questions": a.get("open_questions", []), "currency": currency,
        "test_runs": a.get("test_runs", []),
        "control_categories": sorted({c["category"] for c in controls}),
        "instruments": instruments, "articles": items,
        "questions": _questions(a, kb, items), "answers": a.get("answers", []),
    }
    out["incidents"] = _incidents(a, out)
    return out


def _incidents(a: dict, d: dict) -> list[dict]:
    """Incidents with the reports each law requires and their deadlines (scripts/lifecycle.py)."""
    if not a.get("incidents"):
        return []
    try:
        import lifecycle
        return lifecycle.incident_views(a["incidents"], d)
    except Exception as e:  # the review still builds if the reporting rules are broken
        print(f"incidents: {e}", file=sys.stderr)
        return a["incidents"]


def _questions(a: dict, kb, items: list[dict]) -> list[dict]:
    """What a person still has to answer (scripts/questions.py); shown on the app's Questions page."""
    try:
        import questions as qmod
        return qmod.collect(a, kb, items)
    except Exception as e:  # the review still builds if the question bank is broken
        print(f"questions: {e}", file=sys.stderr)
        return []


# --------------------------------------------------------------------------- HTML

def write_html(data: dict, path: Path, files: dict | None = None) -> None:
    """Standalone review app: one offline HTML file with the dataset embedded."""
    boot = {"mode": "file", "portfolio": False, "lawbase": app_render.lawbase_for(path),
            "reviews": [app_render.catalog_entry(data, "review", files or {}, embed=True)]}
    path.write_text(app_render.render_app(boot, f"{data['meta']['system']} · AI governance review"), encoding="utf-8")


# --------------------------------------------------------------------------- XLSX

STATUS_FILL = {"gap": "F8D7DA", "partial": "FFE8B3", "unverified": "E2E3E5", "met": "D4EDDA",
               "not-assessed": "F1F1F1", "n/a": "FAFAFA", "not-applicable": "FAFAFA"}
SEV_FILL = {"blocker": "7A1020", "high": "D9534F", "medium": "F0AD4E", "low": "9EC5E8", "info": "E2E3E5"}
APPL_FILL = {"applicable": "D6E9F8", "upcoming": "EFE3FA", "not-applicable": "FAFAFA", "uncertain": "FFF3CD"}


def write_xlsx(d: dict, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    hdr_font = Font(bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="2F3B52")
    thin = Side(style="thin", color="D0D4DA")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    def fill(hex_):
        return PatternFill("solid", fgColor=hex_)

    def sheet(title, headers, rows, widths, color_cols=None, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(headers)
        for i, _ in enumerate(headers, 1):
            c = ws.cell(row=1, column=i)
            c.font, c.fill, c.alignment, c.border = hdr_font, hdr_fill, Alignment(wrap_text=True, vertical="center"), border
        for r in rows:
            ws.append(["; ".join(map(str, v)) if isinstance(v, list) else v for v in r])
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment, c.border = wrap, border
        for col, (name, mapping) in (color_cols or {}).items():
            for row in ws.iter_rows(min_row=2, min_col=col, max_col=col):
                for c in row:
                    if c.value in mapping:
                        c.fill = fill(mapping[c.value])
                        if mapping is SEV_FILL and c.value in ("blocker", "high"):
                            c.font = Font(color="FFFFFF", bold=True)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "B2" if len(headers) > 4 else "A2"
        if rows:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
        return ws

    m = d["meta"]
    # Summary
    ws = wb.active
    ws.title = "Summary"
    lines = [
        ("AI Governance Review", m["system"]), ("Review date", m["review_date"]), ("Target", m.get("target", "")),
        ("Commit", m.get("commit", "")), ("Verdict", m["verdict"].upper().replace("-", " ")),
        *[(f"Legal: {j['name']}", f"{j['label'].upper()}. " + " ".join(j["reasons"])) for j in m.get("legal", [])],
        ("Laws in scope", ", ".join(m["jurisdictions_resolved"])), ("Summary", m.get("summary", "")),
        ("Open findings by severity", ", ".join(f"{k}: {v}" for k, v in sorted(d["counts"]["findings_by_severity"].items(), key=lambda kv: SEV_RANK.get(kv[0], 9)))),
        ("Controls by status", ", ".join(f"{k}: {v}" for k, v in d["counts"]["controls_by_status"].items())),
        ("Mandatory provisions with gaps", d["counts"]["mandatory_gaps"]),
        ("Disclaimer", m["disclaimer"]),
    ]
    for k, v in lines:
        ws.append([k, v])
    ws.append([])
    ws.append(["Classification", "Result", "Rationale"])
    for c in d["classification"]:
        ws.append([c["jurisdiction"], c["result"], c.get("rationale", "")])
    ws.append([])
    ws.append(["Prohibited-practice screen", "Result", "Rationale"])
    for c in d["prohibited_screen"]:
        ws.append([c["jurisdiction"], c["result"], c.get("rationale", "")])
    ws.append([])
    ws.append(["Knowledge currency", "Last verified", "Confidence", "Live check", "Notes"])
    for c in d["currency"]:
        ws.append([c["name"], c["last_verified"], c["confidence"], "yes" if c["live_check_performed"] else "no", c["notes"]])
    for row in ws.iter_rows():
        for c in row:
            c.alignment = wrap
        if row[0].value in ("Classification", "Prohibited-practice screen", "Knowledge currency"):
            for c in row:
                c.font, c.fill = hdr_font, hdr_fill
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 60
    ws.column_dimensions["C"].width = 70
    ws.column_dimensions["D"].width = 12
    ws.column_dimensions["E"].width = 50

    ctl_by = {c["id"]: c for c in d["controls"]}
    regime_name = {r["id"]: r["name"] for r in d["regimes"]}

    # Legislative matrix
    rows = []
    for p in d["provisions"]:
        ev = []
        for cid in p["controls"]:
            for e in ctl_by.get(cid, {}).get("evidence", []):
                ev.append(f"[{cid}] {e['kind']}: {e['ref']}")
        rows.append([p["id"], regime_name.get(p["regime"], p["regime"]), p["instrument"], p["group"], p["ref"], p["title"],
                     p["obligation"], "Mandatory" if p["mandatory"] else "Good practice", p["applicability"],
                     p["applies_from"] or "in force", p["applicability_reason"],
                     [f"{cid} ({p['control_status'][cid]})" for cid in p["controls"]], p["status"],
                     p["findings"], ev, "VERIFY" if p["verify"] else ""])
    sheet("Legislative matrix",
          ["Provision ID", "Regime", "Instrument", "Group", "Ref", "Title", "Obligation", "Type", "Applicability",
           "Applies from", "Applicability reason", "Implementing controls (status)", "Compliance status",
           "Findings", "Evidence", "Verify"],
          rows, [22, 22, 26, 20, 16, 30, 50, 13, 14, 12, 36, 34, 14, 12, 50, 8],
          {9: ("a", APPL_FILL), 13: ("s", STATUS_FILL)})

    # Coverage matrix
    regs = [r["id"] for r in d["regimes"]]
    headers = ["Control", "Title", "Status"] + [regime_name.get(r, r) for r in regs]
    rows = []
    for c in d["controls"]:
        row = [c["id"], c["title"], c["status"]]
        for r in regs:
            refs = [p["ref"] for p in d["provisions"] if p["regime"] == r and c["id"] in p["controls"]
                    and p["applicability"] in ("applicable", "upcoming", "uncertain")]
            row.append("; ".join(refs))
        rows.append(row)
    ws = sheet("Coverage matrix", headers, rows, [10, 34, 12] + [18] * len(regs), {3: ("s", STATUS_FILL)})
    for row in ws.iter_rows(min_row=2):
        st = row[2].value
        for c in row[3:]:
            if c.value:
                c.fill = fill(STATUS_FILL.get(st, "FFFFFF"))
    ws.freeze_panes = "D2"

    # Controls
    rows = [[c["id"], c["title"], c["category"], c["status"], c["severity"] or "", c["summary"], c["measures"],
             [f"{e['kind']}: {e['ref']}" + (f" ({e['note']})" if e.get("note") else "") for e in c["evidence"]],
             c["components"], c["provisions"], c["findings"], c["requirement"]] for c in d["controls"]]
    sheet("Controls (technical)", ["Control", "Title", "Category", "Status", "Severity", "Assessment summary",
                                   "Measures in place", "Evidence", "Components", "Applicable provisions",
                                   "Findings", "Control requirement"],
          rows, [10, 30, 14, 12, 10, 50, 36, 50, 22, 40, 12, 50], {4: ("s", STATUS_FILL), 5: ("v", SEV_FILL)})

    # Findings
    rows = [[f["id"], f["severity"], f.get("status", "open"), f["title"], f["controls"], f["provisions"],
             [f"{e['kind']}: {e['ref']}" for e in f.get("evidence", [])], f.get("impact", ""),
             f.get("recommendation", ""), f.get("owner", ""), f.get("effort", ""), f.get("due", "")] for f in d["findings"]]
    sheet("Findings", ["ID", "Severity", "Status", "Title", "Controls", "Legal / framework basis", "Evidence",
                       "Impact", "Recommendation", "Owner", "Effort", "Due"],
          rows, [8, 10, 10, 40, 14, 40, 40, 40, 50, 12, 8, 14], {2: ("v", SEV_FILL)})

    # Evidence register
    rows = []
    for c in d["controls"]:
        for e in c["evidence"]:
            rows.append([c["id"], c["status"], e["kind"], e["ref"], e.get("note", ""), e.get("quote", "")])
    for f in d["findings"]:
        for e in f.get("evidence", []):
            rows.append([f["id"], f["severity"], e["kind"], e["ref"], e.get("note", ""), e.get("quote", "")])
    sheet("Evidence register", ["Control / finding", "Status / severity", "Kind", "Reference", "Note", "Quote"],
          rows, [16, 14, 10, 40, 60, 50], {2: ("s", {**STATUS_FILL, **SEV_FILL})})

    # Components
    rows = [[c["id"], c["name"], c["kind"], c.get("tier", ""), c.get("location", ""), c.get("description", ""),
             c["controls"], c["findings"]] for c in d["components"]]
    sheet("Components", ["ID", "Name", "Kind", "Tier", "Location", "Description", "Controls", "Findings"],
          rows, [22, 22, 12, 6, 24, 50, 30, 16])

    # Open questions
    rows = [[q.get("id", ""), q.get("question", ""), q.get("impact", ""), q.get("affects", [])] for q in d["open_questions"]]
    sheet("Open questions", ["ID", "Question", "Impact on analysis", "Affects"], rows, [8, 60, 60, 40])

    wb.save(path)


# --------------------------------------------------------------------------- main

def write_outputs(data: dict, out: Path, name: str, xlsx: bool = True) -> dict:
    """Write <name>.data.json, <name>.html (standalone app) and <name>.xlsx into out. Returns the paths."""
    out.mkdir(parents=True, exist_ok=True)
    paths = {"json": out / f"{name}.data.json", "html": out / f"{name}.html"}
    paths["json"].write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    files = {"json": paths["json"].name}
    if xlsx:
        try:
            write_xlsx(data, out / f"{name}.xlsx")
            paths["xlsx"] = out / f"{name}.xlsx"
            files["xlsx"] = paths["xlsx"].name
        except ImportError:
            print("WARN  openpyxl not installed; skipped XLSX (pip install openpyxl)", file=sys.stderr)
    write_html(data, paths["html"], files)
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("assessment")
    ap.add_argument("--out", help="output directory (default: alongside the assessment)")
    ap.add_argument("--name", help="base filename (default: review-<date>)")
    ap.add_argument("--no-xlsx", action="store_true")
    ap.add_argument("--strict", action="store_true", help="fail on validation warnings")
    args = ap.parse_args(argv)

    apath = Path(args.assessment).resolve()
    assessment = json.loads(apath.read_text(encoding="utf-8"))
    kb = kbmod.load()
    errors, warnings = validate(assessment, kb)
    for w in warnings:
        print(f"WARN  {w}", file=sys.stderr)
    for e in errors:
        print(f"ERROR {e}", file=sys.stderr)
    if errors or (args.strict and warnings):
        print(f"\n{len(errors)} validation error(s); fix the assessment and re-run.", file=sys.stderr)
        return 1

    data = build_dataset(assessment, kb)
    out = Path(args.out).resolve() if args.out else apath.parent
    name = args.name or f"review-{data['meta']['review_date']}"
    paths = write_outputs(data, out, name, xlsx=not args.no_xlsx)
    print(f"review app: {paths['html']}")
    if "xlsx" in paths:
        print(f"workbook:   {paths['xlsx']}")
    print(f"data:       {paths['json']}")
    c = data["counts"]
    print_legal(data["meta"])
    print(f"\nverdict: {data['meta']['verdict'].upper()} | findings: {c['findings_by_severity']} | "
          f"mandatory provisions with gaps: {c['mandatory_gaps']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
