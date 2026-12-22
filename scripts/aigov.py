#!/usr/bin/env python3
"""aigov: one entry point for AI governance reviews, for people and coding agents.

Every reviewed system has a living record in this repo, reviews/<system>/, shared by the
CLI, the local app (aigov serve) and the coding agent. Every change is logged.

Review
  aigov start TARGET -j eu,uk [--name N] [--include GLOB] [--exclude GLOB]
                                     scan TARGET (scoped paths only) and create reviews/<system>/
  aigov status [SYSTEM]              what is still to be assessed
  aigov build [SYSTEM]               build the review app (HTML), workbook (XLSX) and dataset
  aigov publish [SYSTEM] [--commit]  freeze a dated snapshot (what was signed off)

Change a review
  aigov set SYSTEM [--add-jurisdiction X] [--remove-jurisdiction X] [--tag X] [--remove-tag X] [--role X]
                   [--include GLOB] [--exclude GLOB] [--clear-scope] [--owner O]
                   [--override PROVISION=not-applicable:"rationale"] [--preview]
  aigov mark SYSTEM --control ID --status met --evidence "code|path:LINE|quote" [--measure M]
  aigov mark SYSTEM --finding F-001 --status fixed --note "..."
  aigov attach SYSTEM FILE|URL --name N [--kind red-team] [--controls AGT-04,...] [--link]
                                     red-team / eval results that live outside the code base

Close gaps with a coding agent
  aigov gaps SYSTEM [--law eu-ai-act]          what keeps the system (or one law) from green
  aigov recheck SYSTEM --control ID | --finding F | --law L | --provision P [--paths GLOB]
                                               create a focused, scoped re-check and print its brief

After the first review (living records)
  aigov due [SYSTEM] [--within 60]             what needs attention: reviews due, incident reports owed,
                                               obligations starting, changed code or law, stale tests
  aigov update SYSTEM [--queue | --take]       what changed since the last review (code, law, dates) and one
                                               scoped re-check that covers only that
  aigov diff SYSTEM [FROM] [TO]                compare snapshots, or the working copy with the last snapshot
  aigov incident SYSTEM [--new ...] [ID --reported RULE[:STAGE] --on DATE] [ID --close --note ...]
                                               log incidents and track the reports each law requires
  aigov set SYSTEM --stage production --launched DATE --review-every 180 [--target PATH]

The code base under review is read-only: AI-Gov only ever writes to this repository.
  aigov inbox [--wait] [--take ID] [--done ID --note "..."] [--fail ID]
                                               requests from the app waiting for the agent

Browse
  aigov serve [--open] [--agent "CMD"] [--commit]   the app on http://127.0.0.1:8765; edits write to the repo
  aigov systems | registry | demo | scan TARGET | jurisdictions | validate

Requires Python 3.9+, PyYAML; openpyxl for XLSX; jsonschema (optional) for validation.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import ai_inventory  # noqa: E402
import build_review  # noqa: E402
import kb as kbmod  # noqa: E402
import system as sysm  # noqa: E402
import questions as qmod  # noqa: E402
import lifecycle as lcm  # noqa: E402

REVIEWS = sysm.REVIEWS
TODO = "TODO"


def _git_commit_id(path: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(path if path.is_dir() else path.parent), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _sid(s: sysm.System) -> str:
    return s.slug or _rel(s.apath)


def _maybe_commit(a, s: sysm.System, msg: str) -> None:
    if getattr(a, "commit", False) and s.in_registry:
        print(sysm.git_commit([s.dir, REVIEWS / "index.html", REVIEWS / "README.md"], msg) or "nothing to commit")


def _rebuild(s: sysm.System) -> None:
    try:
        sysm.build_working(s)
    except ValueError as e:
        print(f"(not rebuilt: {e})", file=sys.stderr)


# --------------------------------------------------------------------------- start

KIND_FOR_RULE = {
    "model_id": "model", "rag_memory": "datastore", "mcp": "config", "tool_definition": "tool",
    "capability": "tool", "generated_media": "api", "agent_framework": "pipeline",
}


def cmd_start(a) -> int:
    target = Path(a.target).resolve()
    if not target.exists():
        sys.exit(f"aigov: target {target} does not exist")
    kb = kbmod.load()
    name = a.name or target.name
    ws = Path(a.out).resolve() if a.out else REVIEWS / sysm.slugify(name)
    if target.is_dir() and (ws == target or target in ws.parents):
        sys.exit("aigov: --out must not be inside the target. AI-Gov never writes into the code base it reviews.")
    ws.mkdir(parents=True, exist_ok=True)
    inc, exc = a.include or [], a.exclude or []

    print(f"Scanning {target}" + (f", include {', '.join(inc)}" if inc else "") + (f", exclude {', '.join(exc)}" if exc else "") + " …")
    rep = ai_inventory.build_report(target, 5, inc or None, exc or None)
    (ws / "inventory.json").write_text(json.dumps(rep, indent=2))
    (ws / "inventory.md").write_text(ai_inventory.to_markdown(rep))

    jur = [j.strip() for j in (a.jurisdictions or "").split(",") if j.strip()]
    bad = [j for j in kb.resolve_jurisdictions(jur) if j not in kb.regimes]
    if bad:
        sys.exit(f"aigov: unknown jurisdiction(s) {bad}. Run `aigov jurisdictions`.")

    apath = ws / "assessment.json"
    if apath.exists() and not a.force:
        print(f"Keeping existing {_rel(apath)} (use --force to recreate).")
    else:
        tags = sorted(rep["inferred_tags"])
        comps, seen = [], set()
        for cat, items in rep["signals"].items():
            kind = KIND_FOR_RULE.get(cat)
            if not kind:
                continue
            for it in items:
                ex = it["examples"][0] if it["examples"] else None
                cid = "C-" + it["rule"].replace(".", "-")
                if cid in seen:
                    continue
                seen.add(cid)
                comps.append({"id": cid, "name": it["label"], "kind": kind,
                              "location": f"{ex['file']}:{ex['line']}" if ex else "",
                              "description": f"{TODO}: candidate from scanner ({it['hits']} hits in {it['files']} files); confirm, rename, split per tool, or delete"})
        controls = [{"id": c["id"], "status": "unverified", "summary": f"{TODO}: assess against requirement",
                     "evidence": []} for c in (rep["applicable_controls"] or [])]
        assessment = {
            "schema_version": "1.0",
            "meta": {"system": name, "review_date": dt.date.today().isoformat(), "target": str(target),
                     "commit": _git_commit_id(target), "review_type": "full", "reviewer": f"{TODO}: agent / person",
                     "jurisdictions": jur, "scope": {"include": inc, "exclude": exc},
                     "summary": f"{TODO}: 3-6 sentence summary"},
            "profile": {"name": name, "review_target_type": "codebase" if target.is_dir() else "design-doc",
                        "intended_purpose": f"{TODO}: what it does, for whom, who is affected", "roles": [],
                        "tags": tags, "jurisdictions_in_scope": kb.resolve_jurisdictions(jur),
                        "deployment_locations": [], "users": [], "affected_persons": [], "data_categories": [],
                        "models": [], "tools": [], "unknowns": []},
            "classification": [], "prohibited_screen": [], "components": comps, "controls": controls,
            "findings": [], "provision_overrides": [], "open_questions": [], "currency": [], "test_runs": [],
        }
        apath.write_text(json.dumps(assessment, indent=2) + "\n")
        sysm.System(apath).log("start", f"Review started for {target}", {"jurisdictions": jur, "scope": {"include": inc, "exclude": exc}})
    s = sysm.System(apath)
    scope = ("include " + ", ".join(inc) if inc else "the whole target") + (f"; exclude {', '.join(exc)}" if exc else "")
    steps = NEXT_STEPS.format(ws=_rel(ws), sid=_sid(s), kb=ROOT, target=target, aigov="./aigov",
                              jur=",".join(jur) or "(not set: ask the user, or use `global`)", scope=scope)
    (ws / "NEXT_STEPS.md").write_text(steps)
    print(steps)
    return 0


NEXT_STEPS = """# AI governance review: next steps

System record:  {ws}/  (id `{sid}`)
Target:         {target}
Scope:          {scope}
Jurisdictions:  {jur}
Knowledge base: {kb}

The scanner output is in `inventory.md` / `inventory.json`. A skeleton assessment is in
`assessment.json`, with profile tags, candidate components and controls pre-filled from the scan.
Resolve every `TODO`. Read only code inside the scope above.

**The target is read-only.** Never create, modify, delete or commit files in it. Everything you write goes
into this record ({ws}/) through `./aigov` or by editing `assessment.json` here.

Run the commands from the knowledge-base root ({kb}).

## For the coding agent: follow playbooks/review-workflow.md
1. **Profile.** Read the target code and docs. Confirm or correct `profile.tags`. Tags decide which
   provisions apply, so be accurate: add `high-risk` if classified high-risk, and domain tags
   like `employment` or `credit`. Set roles, purpose, users, affected persons and deployment locations.
   Change jurisdictions or scope with `{aigov} set {sid} ...` (`{aigov} jurisdictions` lists the ids).
2. **Components.** Replace the scanner candidates with real components, each with a file:line location:
   one per tool (with side-effect tier 0-3), plus models, prompts, datastores, logging sinks and so on.
   Add `connects_to` (the component ids each one calls or sends data to) so the system map is exact.
3. **Classify and screen.** Fill `classification` and `prohibited_screen` for each jurisdiction.
4. **Controls.** Give every control a status (gap, partial, unverified, met or not-applicable) with a
   `summary`, `measures` (what is in place), `evidence` (file:line and quote, or "absence" with the
   search scope) and linked `components`. `{aigov} mark {sid} --control ...` does this safely.
5. **External tests.** Attach red-team and eval results that live outside the code base:
   `{aigov} attach {sid} path/to/results --name "..." --kind red-team` (categories are mapped to controls).
6. **Findings.** One per gap (F-001...), with severity, controls, evidence, recommendation and owner.
7. **Overrides, questions, currency.** Use `provision_overrides` where computed applicability is
   wrong, with a rationale. Record open questions and whether you live-checked the law.
8. Run `{aigov} status {sid}` until it reports no TODOs, then `{aigov} build {sid}`.
9. Freeze what was reviewed: `{aigov} publish {sid}` (add `--commit` to commit it).
10. Open the app with `{aigov} serve --open` (http://127.0.0.1:8765). Tell the user the verdict, top findings and URL.
11. **Questions for the team.** `{aigov} ask {sid} --list` shows what only people can answer (owner, open
    questions, unknowns, risk profile, controls to confirm, article decisions). Put them to the user, or tell
    them to run `{aigov} ask {sid}` or use the app's Questions page. Never answer them yourself.
"""


# --------------------------------------------------------------------------- status

def _todos(obj, path="") -> list[str]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += _todos(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += _todos(v, f"{path}[{i}]")
    elif isinstance(obj, str) and TODO in obj:
        out.append(path)
    return out


def cmd_status(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    errors, warnings = build_review.validate(data, kb)
    todos = _todos(data)
    ctl = data.get("controls", [])
    unassessed = [c["id"] for c in ctl if TODO in c.get("summary", "") or (c.get("status") != "not-applicable" and not c.get("evidence"))]
    ds = build_review.build_dataset(data, kb) if not errors else None
    sc = data["meta"].get("scope") or {}
    print(f"System: {data['meta']['system']}  ({_rel(s.apath)})")
    print(f"  jurisdictions: {', '.join(data['meta'].get('jurisdictions') or []) or 'NOT SET'}")
    print(f"  scope:         {'include ' + ', '.join(sc['include']) if sc.get('include') else 'whole target'}"
          + (f"; exclude {', '.join(sc['exclude'])}" if sc.get("exclude") else ""))
    print(f"  profile tags:  {', '.join(data['profile'].get('tags', []))}")
    missing = []
    if ds:
        c = ds["counts"]["provisions_by_applicability"]
        print(f"  provisions:    {c.get('applicable', 0)} applicable, {c.get('upcoming', 0)} upcoming, {c.get('not-applicable', 0)} screened out")
        missing = sorted({cid for p in ds["provisions"] if p["applicability"] != "not-applicable"
                          for cid, st in p["control_status"].items() if st == "not-assessed"})
        if missing:
            print(f"  NOT ASSESSED (linked to applicable provisions): {', '.join(missing)}")
    nd = []
    if ds:
        ac = ds["counts"].get("articles_by_state", {})
        if ac:
            print(f"  law articles:  {ac.get('applies', 0)} apply, {ac.get('upcoming', 0)} upcoming, {ac.get('needs-decision', 0)} need a decision, "
                  f"{ac.get('not-applicable', 0)} not applicable, {ac.get('reference', 0)} reference")
            nd = [i["id"] for i in ds["articles"] if i["state"] == "needs-decision"]
            if nd:
                print(f"  NEEDS DECISION: {', '.join(nd[:10])}{' …' if len(nd) > 10 else ''}  (aigov articles {_sid(s)} --state needs-decision)")
    print(f"  controls:      {len(ctl)} listed, {len(unassessed)} without evidence or still TODO"
          + (f": {', '.join(unassessed[:20])}" + (" …" if len(unassessed) > 20 else "") if unassessed else ""))
    fs = data.get("findings", [])
    print(f"  findings:      {len(fs)} ({sum(1 for f in fs if f.get('status', 'open') == 'open')} open)")
    print(f"  test runs:     {len(data.get('test_runs', []))}")
    print(f"  TODO markers:  {len(todos)}" + (f" (first: {', '.join(todos[:6])})" if todos else ""))
    if s.in_registry:
        pend = [r for r in s.requests() if r["status"] in ("pending", "in-progress")]
        if pend:
            print(f"  requests:      {len(pend)} waiting for the agent (aigov inbox)")
    if s.in_registry:
        lc = lcm.lifecycle(s, data)
        incs = [i for i in data.get("incidents", []) if i.get("status", "open") != "closed"]
        print(f"  lifecycle:     {lc['stage']}" + (f", last published {lc['last_review']}, next review {lc['next_review']}" if lc["last_review"] else ", not published yet")
              + (f"; {len(incs)} open incident(s)" if incs else "") + (f"   (aigov due {_sid(s)})" if lc["last_review"] else ""))
    for w in sysm.test_warnings(data):
        print(f"  CHECK {w}")
    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  ERROR {e}")
    if ds:
        print(f"  verdict now:   {sysm.VERDICT_LABEL.get(ds['meta']['verdict'])}")
    ready = not errors and not todos and not unassessed and not missing and not nd
    if missing:
        print(f"\nQueue the missing controls for the agent: aigov recheck {_sid(s)} --control {','.join(missing[:8])} --queue-only")
    print("\nREADY to build." if ready else "\nNOT READY: resolve the items above, then `aigov build`.")
    return 0 if ready else 1


# --------------------------------------------------------------------------- build / publish

def cmd_build(a) -> int:
    s = sysm.resolve(a.system)
    if not s.in_registry or a.out:
        out = Path(a.out).resolve() if a.out else s.dir
        tgt = sysm.target_path(s.load())
        if tgt and tgt.is_dir() and (out == tgt.resolve() or tgt.resolve() in out.parents):
            sys.exit(f"aigov: not writing into the reviewed code base ({tgt}). Register the review with `aigov publish` "
                     "and build it in reviews/, or pass --out outside the target.")
        return build_review.main([str(s.apath), "--out", str(out)] + (["--no-xlsx"] if a.no_xlsx else []))
    try:
        r = sysm.build_working(s)
    except ValueError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    c, p = r["data"]["counts"], r["paths"]
    print(f"review app: {_rel(p['html'])}")
    if "xlsx" in p:
        print(f"workbook:   {_rel(p['xlsx'])}")
    print(f"data:       {_rel(p['json'])}")
    build_review.print_legal(r["data"]["meta"])
    print(f"\nverdict: {sysm.VERDICT_LABEL.get(r['data']['meta']['verdict'])} | open findings: {c['findings_by_severity']} | "
          f"mandatory provisions with gaps: {c['mandatory_gaps']}")
    print(f"Browse: aigov serve --open   ·   freeze a signed-off snapshot: aigov publish {s.slug}")
    return 0


def cmd_publish(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    errors, warnings = build_review.validate(data, kb)
    for w in warnings:
        print(f"WARN  {w}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"ERROR {e}", file=sys.stderr)
        return 1
    todos = _todos(data)
    if todos and not a.force:
        print(f"Not published: {len(todos)} TODO(s) left (run `aigov status`). Use --force to publish a draft.", file=sys.stderr)
        return 1
    if s.in_registry and lcm.load_baseline(s):
        ch = lcm.code_changes(data, lcm.load_baseline(s).get("code"))
        if ch.get("available") and ch["files"] and not a.force:
            print(f"Not published: {len(ch['files'])} file(s) in scope changed since the last review "
                  f"({', '.join(f['path'] for f in ch['files'][:4])}{' …' if len(ch['files']) > 4 else ''}).\n"
                  f"A snapshot says what was reviewed, so re-review them first: aigov update {_sid(s)} --queue "
                  "(then let the agent finish it). Use --force to publish anyway.", file=sys.stderr)
            return 1
    dest = sysm.publish(s, a.name)
    v = json.loads((dest / "review.data.json").read_text())["meta"]["verdict"]
    print(f"published: {_rel(dest)}/  ({sysm.VERDICT_LABEL.get(v)})\nregistry:  reviews/index.html  ·  browse with: aigov serve --open")
    if a.commit:
        print(sysm.git_commit([dest.parent, REVIEWS / "index.html", REVIEWS / "README.md", REVIEWS / "_kb"],
                              f"Review {data['meta']['system']}: snapshot {dest.name} ({sysm.VERDICT_LABEL.get(v)})"))
    return 0


# --------------------------------------------------------------------------- change a review

def _plusminus(current: list[str], specs: list[str]) -> list[str]:
    out = list(current)
    for spec in specs:
        for t in spec.split(","):
            t = t.strip()
            if t.startswith("-"):
                out = [x for x in out if x != t[1:]]
            elif t:
                t = t.lstrip("+")
                if t not in out:
                    out.append(t)
    return out


def settings_patch(a, data: dict, kb) -> dict:
    patch: dict = {}
    if a.owner is not None:
        patch["owner"] = a.owner
    if a.name:
        patch["name"] = a.name
    if a.jurisdictions is not None or a.add_jurisdiction or a.remove_jurisdiction:
        cur = [j.strip() for j in a.jurisdictions.split(",") if j.strip()] if a.jurisdictions is not None else list(data["meta"].get("jurisdictions", []))
        for j in (x.strip() for v in a.add_jurisdiction for x in v.split(",")):
            if not set(kb.resolve_jurisdictions([j])) <= set(kb.resolve_jurisdictions(cur)):
                cur.append(j)
        for j in (x.strip() for v in a.remove_jurisdiction for x in v.split(",")):
            if j in cur:  # keep presets such as "eu" intact where possible
                cur.remove(j)
            else:
                rm = set(kb.resolve_jurisdictions([j]))
                cur = [x for x in kb.resolve_jurisdictions(cur) if x not in rm]
        patch["jurisdictions"] = cur
    if a.tag or a.remove_tag:
        patch["tags"] = _plusminus(data["profile"].get("tags", []), a.tag + ["-" + t for x in a.remove_tag for t in x.split(",")])
    if a.role or a.remove_role:
        patch["roles"] = _plusminus(data["profile"].get("roles", []), a.role + ["-" + t for x in a.remove_role for t in x.split(",")])
    if a.include or a.exclude or a.clear_scope:
        sc = {"include": [], "exclude": []} if a.clear_scope else dict(data["meta"].get("scope") or {"include": [], "exclude": []})
        patch["scope"] = {"include": list(dict.fromkeys(sc.get("include", []) + a.include)),
                          "exclude": list(dict.fromkeys(sc.get("exclude", []) + a.exclude))}
    lc = {k: v for k, v in (("stage", a.stage), ("launched", a.launched), ("review_every_days", a.review_every),
                            ("next_review", a.next_review)) if v is not None}
    if lc:
        patch["lifecycle"] = lc
    if a.target:
        patch["target"] = a.target
    if a.override or a.remove_override:
        ovs = []
        for o in a.override:
            pid, _, rest = o.partition("=")
            appl, _, why = rest.partition(":")
            ovs.append({"id": pid.strip(), "applicability": appl.strip(), "rationale": why.strip().strip('"')})
        ovs += [{"id": pid, "remove": True} for pid in a.remove_override]
        patch["overrides"] = ovs
    return patch


def cmd_set(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    patch = settings_patch(a, data, kb)
    if not patch:
        sys.exit("aigov set: nothing to change (see aigov set -h)")
    try:
        pv = sysm.preview(data, patch, kb)
    except ValueError as e:
        sys.exit(f"aigov set: {e}")
    b, af = pv["before"], pv["after"]
    for c in pv["changes"] or ["no change"]:
        print(f"  • {c}")
    print(f"  obligations in scope: {b['applicable'] + b['upcoming']} → {af['applicable'] + af['upcoming']}   "
          f"mandatory gaps: {b['mandatory_gaps']} → {af['mandatory_gaps']}   "
          f"verdict: {sysm.VERDICT_LABEL[b['verdict']]} → {sysm.VERDICT_LABEL[af['verdict']]}")
    if pv["new_unassessed"]:
        print(f"  newly relevant controls, not yet assessed: {', '.join(pv['new_unassessed'])}")
    if a.preview or not pv["changes"]:
        print("(nothing written)")
        return 0
    changes = sysm.apply_settings(data, patch, kb)
    s.save(data, "settings", "; ".join(changes), {"patch": patch})
    if pv["new_unassessed"] and s.in_registry and not a.no_request:
        r = s.add_request("assess", {"controls": pv["new_unassessed"]}, note="Newly relevant after: " + "; ".join(changes), source=sysm.actor())
        print(f"  queued {r['id']} so the agent assesses them (aigov inbox)")
    _rebuild(s)
    _maybe_commit(a, s, f"Review {data['meta']['system']}: " + "; ".join(changes))
    return 0


def cmd_mark(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    msgs = []
    before = {c["id"]: c for c in json.loads(json.dumps(data.get("controls", []))) if a.control and c["id"] in a.control.split(",")}
    try:
        if a.control:
            ev = [sysm.parse_evidence(e) for e in a.evidence] + [{"kind": "test", "ref": t} for t in a.test]
            for cid in a.control.split(","):
                msgs.append(sysm.mark_control(data, cid.strip(), a.status, a.summary, a.measure, ev, a.component, a.replace_evidence, kb))
        if a.finding:
            if a.status not in ("open", "accepted-risk", "fixed"):
                sys.exit("aigov mark --finding needs --status open|accepted-risk|fixed")
            for fid in a.finding.split(","):
                msgs.append(sysm.mark_finding(data, fid.strip(), a.status, a.note or ""))
    except ValueError as e:
        sys.exit(f"aigov mark: {e}")
    if not msgs:
        sys.exit("aigov mark: give --control or --finding")
    errors, _ = build_review.validate(data, kb)
    if errors:
        sys.exit("aigov mark: this would make the assessment invalid: " + "; ".join(errors))
    s.save(data, "mark", "; ".join(msgs), {"controls": a.control, "findings": a.finding, "status": a.status, "note": a.note, "before": before})
    for m in msgs:
        print(f"  {m}")
    for w in sysm.test_warnings(data):
        print(f"  CHECK {w}")
    _rebuild(s)
    _maybe_commit(a, s, f"Review {data['meta']['system']}: " + "; ".join(msgs))
    return 0


def cmd_articles(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    errors, _ = build_review.validate(data, kb)
    if errors:
        sys.exit("aigov articles: fix the assessment first: " + "; ".join(errors[:5]))
    d = build_review.build_dataset(data, kb)
    rows = [i for i in d["articles"] if (not a.state or i["state"] == a.state) and (not a.law or i["regime"] == a.law or i["inst"] == a.law)
            and (not a.status or i["status"] == a.status) and (a.all or a.state or i["state"] not in ("reference", "not-applicable"))]
    by = {}
    for i in rows:
        by.setdefault(i["inst"], []).append(i)
    for inst, items in by.items():
        print(f"\n{inst}  ({len(items)})")
        for i in items[: a.limit or None]:
            st = i["state"] + ("" if i["status"] in ("n/a",) else f" / {i['status']}")
            print(f"  {i['id']:42} {st:28} {(i['ref'] + ' ' + i['title'])[:60]}")
            if a.reasons:
                print(f"      {i['reason'][:200]}")
    c = d["counts"]["articles_by_state"]
    print(f"\n{sum(c.values())} articles: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))
    if c.get("needs-decision"):
        print(f"Decide each with: aigov decide {_sid(s)} --article ID --applies yes|no --rationale \"...\" "
              "(read it with: python3 scripts/law_tools.py show INSTRUMENT NODE)")
    return 0


def cmd_decide(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    kb = kbmod.load()
    try:
        if a.clear:
            msgs = [sysm.undecide_article(data, x.strip()) for x in a.article]
        else:
            if a.applies not in ("yes", "no"):
                sys.exit("aigov decide: give --applies yes|no (or --clear)")
            ev = [sysm.parse_evidence(e) for e in a.evidence] + [{"kind": "test", "ref": t} for t in a.test]
            msgs = [sysm.decide_article(data, x.strip(), a.applies == "yes", a.rationale or "", a.status, ev) for x in a.article]
    except ValueError as e:
        sys.exit(f"aigov decide: {e}")
    errors, _ = build_review.validate(data, kb)
    if errors:
        sys.exit("aigov decide: this would make the assessment invalid: " + "; ".join(errors))
    s.save(data, "decide", "; ".join(msgs), {"articles": a.article, "applies": a.applies, "status": a.status, "rationale": a.rationale})
    for m in msgs:
        print(f"  {m}")
    _rebuild(s)
    _maybe_commit(a, s, f"Review {data['meta']['system']}: " + "; ".join(msgs))
    return 0


def _ask_filter(qs: list[dict], a) -> list[dict]:
    only = [g.strip() for g in (a.only or "").split(",") if g.strip()]
    bad = [g for g in only if g not in qmod.GROUPS]
    if bad:
        sys.exit(f"aigov ask: unknown group(s) {', '.join(bad)}; use {', '.join(qmod.GROUPS)}")
    return [q for q in qs if (not only or q["group"] in only)
            and (not a.law or q["group"] != "article" or a.law in (q.get("inst"), q.get("regime")))]


def _print_question(q: dict, n: int | None = None, total: int | None = None) -> None:
    head = f"[{n}/{total}] " if n else ""
    print(f"\n{head}{q['group_label']} · {q['id']}")
    print(f"  {q['prompt']}")
    if q.get("why"):
        print(f"  \033[2m{q['why'][:400]}\033[0m" if sys.stdout.isatty() else f"  ({q['why'][:400]})")


def cmd_ask(a) -> int:
    s = sysm.resolve(a.system)
    kb = kbmod.load()
    who = sysm.actor() if sysm.actor() != "cli" else "cli"
    arts = qmod.articles_for(s)
    if a.id:
        try:
            r = qmod.answer(s, a.id, a.choice, a.answer or "", who, queue=not a.no_request, articles=arts, kb=kb)
        except ValueError as e:
            sys.exit(f"aigov ask: {e}")
        print(f"  {r['message']}")
        if r["request"]:
            print(f"  queued {r['request']['id']} so the agent assesses newly relevant controls (aigov inbox)")
        _rebuild(s)
        _maybe_commit(a, s, f"Review {s.load()['meta']['system']}: answered {a.id}")
        return 0
    qs = _ask_filter(qmod.collect(s.load(), kb, arts), a)
    if a.list or a.json or not sys.stdin.isatty():
        if a.json:
            print(json.dumps(qs[: a.limit or None], indent=2, ensure_ascii=False))
            return 0
        by: dict = {}
        for q in qs:
            by.setdefault(q["group_label"], []).append(q)
        for g, items in by.items():
            print(f"\n{g}  ({len(items)})")
            for q in items[: a.limit or None]:
                ch = "/".join(c["value"] for c in q["choices"])
                print(f"  {q['id']:44} {q['prompt'][:90]}" + (f"  [{ch}]" if ch else ""))
        print(f"\n{len(qs)} open question(s). Answer them interactively with: aigov ask {s.slug or s.apath}"
              f"\nor one at a time: aigov ask {s.slug or s.apath} --id ID [--choice VALUE] --answer \"...\"")
        return 0
    if not qs:
        print("No open questions: nothing for a person to answer right now.")
        return 0
    print(f"{len(qs)} question(s) for {s.slug}. Enter a number to choose, then the answer.\n"
          "  s = skip   S = skip the rest of this group   N = answer No to the rest of this group   q = quit")
    skipped: set[str] = set()
    skip_groups: set[str] = set()
    answered = 0
    no_rest: str | None = None
    while True:
        qs = [q for q in _ask_filter(qmod.collect(s.load(), kb, arts), a) if q["id"] not in skipped and q["group"] not in skip_groups]
        if a.limit and answered >= a.limit or not qs:
            break
        q = qs[0]
        choice, text = None, ""
        if no_rest == q["group"] and any(c["value"] == "no" for c in q["choices"]) and q["text"] != "required":
            choice = "no"
            print(f"  {q['id']}: no")
        else:
            no_rest = None
            _print_question(q, answered + len(skipped) + 1, answered + len(skipped) + len(qs))
            for i, c in enumerate(q["choices"], 1):
                print(f"    {i}) {c['label']}")
            while True:
                try:
                    raw = input("  > " if q["choices"] else f"  {q['text_label']}: ").strip()
                except EOFError:
                    raw = "q"
                if raw in ("q", "s", "S") or (raw == "N" and any(c["value"] == "no" for c in q["choices"])):
                    break
                if q["choices"]:
                    vals = [c["value"] for c in q["choices"]]
                    if raw.isdigit() and 1 <= int(raw) <= len(vals):
                        choice = vals[int(raw) - 1]
                        break
                    if raw in vals:
                        choice = raw
                        break
                    print(f"    choose 1-{len(vals)}, or s, S, q")
                    continue
                if raw:
                    text = raw
                    break
            if raw == "q":
                break
            if raw == "s":
                skipped.add(q["id"])
                continue
            if raw == "S":
                skip_groups.add(q["group"])
                continue
            if raw == "N":
                if q["text"] == "required":
                    print("    these need a reason each; answer them one by one")
                    continue
                choice, no_rest = "no", q["group"]
            if q["choices"] and q["text"] != "none" and not text and no_rest is None:
                try:
                    text = input(f"  {q['text_label']}: ").strip()
                except EOFError:
                    break
                if q["text"] == "required" and not text:
                    print("    an answer is needed: skipped")
                    skipped.add(q["id"])
                    continue
        try:
            r = qmod.answer(s, q["id"], choice, text, who, queue=not a.no_request, articles=arts, kb=kb)
        except (ValueError, sysm.Conflict) as e:
            print(f"    not saved: {e}")
            skipped.add(q["id"])
            continue
        answered += 1
        print(f"    saved: {r['message']}")
        if r["request"]:
            print(f"    queued {r['request']['id']}: the agent will assess {', '.join(r['request']['targets']['controls'])}")
    if answered:
        print(f"\n{answered} answer(s) saved to {_rel(s.apath)} and logged. Rebuilding…")
        _rebuild(s)
        left = len(_ask_filter(qmod.collect(s.load(), kb, qmod.articles_for(s)), a))
        print(f"{left} question(s) still open." + (" Run aigov ask again to continue." if left else ""))
        _maybe_commit(a, s, f"Review {s.load()['meta']['system']}: {answered} answer(s)")
    return 0


def cmd_attach(a) -> int:
    s = sysm.resolve(a.system)
    data = s.load()
    try:
        run = sysm.attach_test(s, data, a.source, a.name, a.kind, a.tool, [c for c in (a.controls or "").split(",") if c],
                               [c for c in (a.components or "").split(",") if c], a.date, a.summary or "", a.link)
    except ValueError as e:
        sys.exit(f"aigov attach: {e}")
    res = run.get("results")
    desc = f"{run['id']} {run['name']}: " + (f"{res['failed']} of {res['total']} failed" if res else "attached (results not parsed, add --summary)")
    s.save(data, "attach", desc, {"test_run": run["id"], "source": run["source"]})
    print(f"  {desc}\n  source:   {run['source']['type']} {run['source']['ref']}\n  controls: {', '.join(run['controls']) or '(none mapped: add --controls)'}")
    for c in (res or {}).get("categories", []):
        print(f"    {c['name'][:48]:48} {c['failed']:>4}/{c['total']:<4} failed  → {', '.join(c['controls']) or '-'}")
    for w in sysm.test_warnings(data):
        print(f"  CHECK {w}")
    print(f"  Use it as evidence: aigov mark {_sid(s)} --control <ID> --test {run['id']} --status …")
    _rebuild(s)
    _maybe_commit(a, s, f"Review {data['meta']['system']}: attach {desc}")
    return 0


# --------------------------------------------------------------------------- agent loop

def cmd_gaps(a) -> int:
    s = sysm.resolve(a.system)
    kb = kbmod.load()
    gs = sysm.gaps(s.load(), kb, a.law)
    scope = f" for {a.law}" if a.law else ""
    if not gs:
        print(f"Nothing open{scope}: every applicable provision's controls are met.")
        return 0
    print(f"{len(gs)} control(s) keep provisions{scope} from green:\n")
    for g in gs:
        print(f"  {g['control']:8} {g['status']:13} {g['title'][:58]:58} {g['mandatory']:>3} mandatory · {len(g['provisions'])} provisions")
    first = ",".join(g["control"] for g in gs[:5])
    print(f"\nHand them to the coding agent:  aigov recheck {_sid(s)} " + (f"--law {a.law}" if a.law else f"--control {first}"))
    return 0


def cmd_recheck(a) -> int:
    s = sysm.resolve(a.system)
    if not s.in_registry:
        s = sysm.adopt(s)
    targets = {"controls": [c for c in (a.control or "").split(",") if c], "findings": [f for f in (a.finding or "").split(",") if f],
               "law": a.law, "provisions": [p for p in (a.provision or "").split(",") if p]}
    if not any(targets.values()):
        sys.exit("aigov recheck: give --control, --finding, --law or --provision")
    r = s.add_request("recheck", targets, a.paths, a.note or "", source=sysm.actor())
    if a.queue_only:
        print(f"queued {r['id']}: {sysm.describe_request(r)}")
        return 0
    print(sysm.begin_request(s, r))
    return 0


def _find_request(rid: str):
    for s in sysm.systems():
        r = s.request(rid)
        if r:
            return s, r
    sys.exit(f"aigov inbox: no request {rid}")


def _take(s: sysm.System, r: dict) -> int:
    print(sysm.begin_request(s, r))
    return 0


def cmd_inbox(a) -> int:
    if a.done or a.fail:
        s, r = _find_request(a.done or a.fail)
        r = sysm.finish_request(s, r, bool(a.done), a.note or "")
        _rebuild(s)
        print(f"{r['id']}: {r['status']}" + (f"\n{r['result']}" if r.get("target_changed") else ""))
        if r.get("target_changed"):
            return 1
        _maybe_commit(a, s, f"Review {s.load()['meta']['system']}: {r['status']} {r['id']}")
        return 0
    if a.take:
        return _take(*_find_request(a.take))
    if a.wait:
        print("Waiting for requests from the app (Ctrl+C to stop) …", flush=True)
        got = sysm.wait_for_pending(a.timeout)
        if not got:
            print("No requests.")
            return 1
        return _take(*got)
    rows = [(s, r) for s in sysm.systems() for r in s.requests() if a.all or r["status"] in ("pending", "in-progress")]
    if not rows:
        print("Inbox empty." + ("" if a.all else " (--all shows finished requests)"))
        return 0
    for s, r in sorted(rows, key=lambda x: x[1]["created"]):
        print(f"  {r['id']}  {r['status']:11}  {s.slug:30}  {sysm.describe_request(r)}" + (f"  ({r['note']})" if r.get("note") else ""))
    print("\nTake one: aigov inbox --take <ID>   ·   wait for the next: aigov inbox --wait")
    return 0


def cmd_systems(a) -> int:
    ss = sysm.systems()
    if not ss:
        print("No systems yet. Start one: aigov start path/to/app -j eu,uk")
        return 0
    for s in ss:
        d = s.load()
        pend = sum(r["status"] in ("pending", "in-progress") for r in s.requests())
        snaps = [p.name for p in s.dir.iterdir() if p.is_dir() and sysm.SNAP_RE.match(p.name)]
        built = s.dir / "current" / "review.data.json"
        v = json.loads(built.read_text())["meta"]["verdict"] if built.exists() else None
        print(f"  {s.slug:38} {sysm.VERDICT_LABEL.get(v, 'not built'):22} {','.join(d['meta'].get('jurisdictions', [])):18}"
              f" snapshots: {len(snaps)}" + (f"  requests: {pend}" if pend else ""))
    return 0


# --------------------------------------------------------------------------- after the first review

LEVEL_MARK = {"overdue": "OVERDUE", "soon": "due", "info": "note"}


def cmd_due(a) -> int:
    kb = kbmod.load()
    ss = [sysm.resolve(a.system)] if a.system else sysm.systems()
    items = []
    for s in ss:
        try:
            items += lcm.due(s, within=a.within, code=not a.no_code, kb=kb)
        except Exception as e:  # one broken record must not hide the others
            items.append({"system": s.slug, "name": s.slug, "level": "info", "kind": "error", "title": f"could not check: {e}", "date": None, "detail": "", "command": f"aigov status {s.slug}"})
    if a.json:
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 1 if a.strict and any(i["level"] == "overdue" for i in items) else 0
    if not items:
        print(f"Nothing due in the next {a.within} days" + (f" for {ss[0].slug}." if a.system else " across the registry."))
        return 0
    by: dict = {}
    for i in items:
        by.setdefault(i["system"], []).append(i)
    for sid, its in by.items():
        print(f"\n{its[0]['name']}  ({sid})")
        for i in its:
            print(f"  {LEVEL_MARK[i['level']]:8} {(i['date'] or '')[:16]:16} {i['title']}")
            if i["detail"] and a.verbose:
                print(f"  {'':25}{i['detail'][:160]}")
            if i["command"]:
                print(f"  {'':25}→ {i['command']}")
    o = sum(i["level"] == "overdue" for i in items)
    print(f"\n{o} overdue, {sum(i['level'] == 'soon' for i in items)} due within {a.within} days. "
          "Start with: aigov update <system> (re-reviews only what changed).")
    return 1 if a.strict and o else 0


def _short(ref) -> str:
    """Git hashes at one length; folder labels unchanged."""
    ref = str(ref or "?")
    return ref[:7] if re.fullmatch(r"[0-9a-f]{8,40}", ref) else ref


def _print_plan(p: dict, sid: str, verbose: bool) -> None:
    b = p.get("baseline")
    print(f"Since the last review: {p['since'] or 'never reviewed'}"
          + (f" (snapshot {b['snapshot']}, baseline from {b['reason']} by {b['by']})" if b and b.get("snapshot") else
             " (no baseline yet: the first `aigov publish` records one)" if not b else f" (baseline from {b['reason']})"))
    lc = p["lifecycle"]
    print(f"Lifecycle: {lc['stage']}" + (f", live since {lc['launched']}" if lc.get("launched") else "")
          + (f"; next review {lc['next_review']} ({'OVERDUE' if lc['state'] == 'overdue' else str(lc['days_left']) + ' days'})" if lc.get("next_review") else ""))
    c = p["code"]
    print("\nCode")
    if not c.get("available"):
        print(f"  not compared: {c.get('reason')}")
    elif not c["files"]:
        print(f"  no changes in scope ({_short(c['base'])} → {_short(c['head'])})")
    else:
        if c.get("note"):
            print(f"  {c['note']}")
        print(f"  {len(c['files'])} file(s) changed in scope ({_short(c['base'])} → {_short(c['head'])})")
        for f in c["files"][: None if verbose else 15]:
            print(f"    {f['change']:9} {f['path']}" + (f"  (was {f['from']})" if f.get("from") else ""))
        if len(c["files"]) > 15 and not verbose:
            print(f"    … {len(c['files']) - 15} more (--verbose)")
        if c.get("controls"):
            print("  rests on: " + ", ".join(f"{x['id']} ({x['status']})" for x in c["controls"]))
        if c.get("findings"):
            print("  findings: " + ", ".join(f"{x['id']} ({x['status']})" for x in c["findings"]))
        if c.get("same_file"):
            print("  same files, cited lines unchanged: " + ", ".join(x["id"] for x in c["same_file"]))
        if c.get("unmapped"):
            print(f"  new code: {len(c['unmapped'])} file(s) no component or evidence points at: {', '.join(c['unmapped'][:6])}"
                  + (" …" if len(c["unmapped"]) > 6 else ""))
        for u in c.get("uncovered") or []:
            print(f"  new code: {u['path']} lines " + ", ".join(f"{h[2]}-{h[2] + max(h[3], 1) - 1}" if len(h) > 2 else str(h[0]) for h in u["hunks"][:6]))
        for cid, refs in (c.get("evidence_deleted") or {}).items():
            print(f"  EVIDENCE GONE {cid}: {', '.join(refs)}")
        sc = c.get("scan") or {}
        for t, why in (sc.get("new_tags") or {}).items():
            print(f"  NEW TAG?  {t}: {why}")
        for f in sc.get("red_flags") or []:
            print(f"  RED FLAG  {f['label']}" + (f" ({f['where']})" if f.get("where") else ""))
        for f in sc.get("signals") or []:
            if f["category"] in ("ai_sdk", "model_id", "agent_framework", "tool_definition", "mcp", "rag_memory", "capability", "generated_media", "special_data"):
                print(f"  FOUND     {f['label']}" + (f" ({f['where']})" if f.get("where") else ""))
    lw = p["law"]
    print("\nLaw and knowledge base")
    if not lw.get("available"):
        print(f"  not compared: {lw.get('reason')}")
    elif not lw["digest_changed"]:
        print(f"  unchanged since {lw['since'].get('commit') or 'the baseline'}")
    else:
        print(f"  knowledge base {lw['since'].get('commit') or '?'} ({lw['since'].get('date') or ''}) → {lw['now'].get('commit') or '?'} ({lw['now'].get('date') or ''})"
              + (" + uncommitted edits" if lw["now"].get("uncommitted_changes") else ""))
        for x in lw["provisions"]:
            ap = x["applicability"]
            print(f"    {x['change']:8} {x['regime']} {x['ref']} {x['title'][:50]}" + (f"  [{', '.join(x['fields'])}]" if x["fields"] else "")
                  + (f"  {ap[0]} → {ap[1]}" if ap[0] != ap[1] else ""))
        for x in lw["articles"][: None if verbose else 20]:
            print(f"    text     {x['id']}  {x['title'][:50]} ({x['state']})")
        for x in lw["laws"]:
            if x.get("units") is None:
                print(f"    text     {x['id']} {x['change']} (article-level comparison not available)")
        for x in lw["regimes"]:
            print(f"    regime   {x['id']}: {'; '.join(x['changes'])}")
        for x in lw["controls"]:
            print(f"    control  {x['id']} requirement changed")
        for x in lw["incident_rules"]:
            print(f"    reporting rule {x} changed")
        if not (lw["provisions"] or lw["articles"] or lw["laws"] or lw["regimes"] or lw["controls"] or lw["incident_rules"]):
            print("  changes elsewhere in the knowledge base do not affect this system")
    if p["newly_applicable"]:
        print("\nObligations that started to apply since then")
        for n in p["newly_applicable"]:
            print(f"    {n['applies_from']}  {n['regime']} {n['ref']} {n['title'][:50]} ({n['status']})")
    if p["recheck"] or p["decide"]:
        print("\nRe-check plan")
        for r in p["recheck"]:
            print(f"    {r['id']:8} {r['status']:13} {r['title'][:46]:46} {'; '.join(r['why'])[:70]}")
        for d in p["decide"]:
            print(f"    decide   {d['id']} (text or triage changed)")
        if p["paths"]:
            print(f"  reading only: {', '.join(p['paths'][:8])}" + (" …" if len(p["paths"]) > 8 else ""))


def cmd_update(a) -> int:
    s = sysm.resolve(a.system)
    if not s.in_registry:
        s = sysm.adopt(s)
    kb = kbmod.load()
    p = lcm.plan(s, kb, scan=not a.no_scan)
    if a.json:
        print(json.dumps(p, indent=2, ensure_ascii=False, default=str))
        return 0
    _print_plan(p, _sid(s), a.verbose)
    if not p["compared"]:
        print(f"\nNo baseline yet, so there is nothing to compare against. Run `aigov publish {_sid(s)}` "
              "(again, if it was published before change tracking): it records what was reviewed, and later updates start from there.")
        return 0
    if p["nothing"]:
        print("\nNothing changed since the last review." + ("" if p["lifecycle"]["state"] != "overdue" else
              f" The periodic review is due: confirm the facts with `aigov ask {_sid(s)}`, then `aigov publish {_sid(s)}`."))
        return 0
    if not (a.queue or a.take):
        print(f"\nQueue it for the coding agent:  aigov update {_sid(s)} --queue   (or --take to start now)")
        return 0
    r = lcm.queue_update(s, p, sysm.actor(), a.note or "", a.paths or None)
    if a.take:
        print(sysm.begin_request(s, r))
    else:
        print(f"\nqueued {r['id']}: {sysm.describe_request(r)}\nThe agent picks it up with: aigov inbox --wait")
    return 0


def cmd_diff(a) -> int:
    s = sysm.resolve(a.system)
    try:
        la, da = lcm.load_build(s, a.frm or "latest")
        lb, db = lcm.load_build(s, a.to)
    except ValueError as e:
        sys.exit(f"aigov diff: {e}")
    d = lcm.diff(da, db)
    if a.json:
        print(json.dumps(d, indent=2, ensure_ascii=False))
        return 0
    V = sysm.VERDICT_LABEL
    print(f"{la} → {lb}")
    print(f"  verdict: {V.get(d['from']['verdict'])}" + (f" → {V.get(d['to']['verdict'])}" if d["from"]["verdict"] != d["to"]["verdict"] else " (unchanged)"))
    for j in d["legal"]:
        print(f"    {j['name']}: {j['from'] or '—'} → {j['to'] or '—'}")
    mg = d["mandatory_gaps"]
    print(f"  mandatory provisions with gaps: {mg[0]}" + (f" → {mg[1]}" if mg[0] != mg[1] else ""))
    for k, lbl in (("added", "+"), ("removed", "-")):
        if d["jurisdictions"][k]:
            print(f"  jurisdictions {lbl} {', '.join(d['jurisdictions'][k])}")
        if d["tags"][k]:
            print(f"  profile tags {lbl} {', '.join(d['tags'][k])}")
    f = d["findings"]
    for x in f["added"]:
        print(f"  finding  + {x['id']} [{x['severity']}] {x['title']}")
    for x in f["removed"]:
        print(f"  finding  - {x['id']} {x['title']}")
    for x in f["status"]:
        print(f"  finding    {x['id']} {x['from']} → {x['to']}  {x['title'][:60]}")
    for x in d["controls"]:
        print(f"  control    {x['id']:8} {x['from']} → {x['to']}  {x['title'][:56]}")
    for x in d["provisions"][: None if a.verbose else 25]:
        print(f"  provision  {x['regime']} {x['ref']}: {'/'.join(x['from'])} → {'/'.join(x['to'])}")
    if len(d["provisions"]) > 25 and not a.verbose:
        print(f"  … {len(d['provisions']) - 25} more provisions (--verbose)")
    for k, (x, y) in d["articles"].items():
        print(f"  law articles {k}: {x} → {y}")
    for t in d["tests"]:
        print(f"  test run + {t}")
    for i in d["incidents"]:
        print(f"  incident + {i}")
    if d["empty"]:
        print("  no differences")
    return 0


INC_MARK = {"overdue": "OVERDUE", "due": "due", "reported": "reported", "not-required": "not required", "no-clock": "no clock",
            "not-in-force": "not in force", "closed": "closed"}


def _print_incident(inc: dict) -> None:
    print(f"\n{inc['id']}  {inc['title']}  [{inc['severity']}, {inc['status']}]")
    print(f"  kinds: {', '.join(inc['kinds'])}" + (f"   flags: {', '.join(inc['flags'])}" if inc.get("flags") else "")
          + f"   aware: {inc['aware']}" + (f"   occurred: {inc['occurred']}" if inc.get("occurred") else ""))
    if not inc["obligations"]:
        print("  no reporting rule in the knowledge base binds this system for these kinds (check sector rules and contracts)")
    for o in inc["obligations"]:
        due = (o["due"] or "").replace("T", " ")
        print(f"  {INC_MARK.get(o['status'], o['status']):12} {due:16} {o['rule']}:{o['stage']:16} {o['stage_title']} → {o['to'][:60]}"
              + ("  (verify)" if o["verify"] else "") + ("  (applies: to confirm)" if o["applies"] == "to-confirm" else ""))
        if o.get("record") and (o["record"].get("ref") or o["record"].get("note")):
            print(f"  {'':29}{o['record'].get('ref') or ''} {o['record'].get('note') or ''}".rstrip())


def cmd_incident(a) -> int:
    s = sysm.resolve(a.system)
    kb = kbmod.load()
    data = s.load()
    split = lambda v: [x.strip() for x in (v or "").split(",") if x.strip()]
    try:
        if a.new:
            inc = lcm.new_incident(data, a.title or "", split(a.kind), a.aware or "", a.occurred, a.severity, a.description or "",
                                   split(a.flag), split(a.controls), split(a.components), kb)
            msg = f"Logged {inc['id']}: {inc['title']}"
        elif a.id and (a.reported or a.not_required):
            msg = lcm.record_report(data, a.id, a.reported or a.not_required, "reported" if a.reported else "not-required",
                                    a.on, a.ref or "", a.note or "")
        elif a.id and (a.close or a.reopen):
            msg = lcm.close_incident(data, a.id, a.note or "", lcm.working_dataset(data, kb), a.force, reopen=a.reopen)
        elif a.id and a.note:
            inc = lcm._incident(data, a.id)
            inc.setdefault("notes", []).append({"at": sysm.now(), "by": sysm.actor(), "note": a.note})
            msg = f"{a.id}: note added"
        else:
            msg = None
    except ValueError as e:
        sys.exit(f"aigov incident: {e}")
    if msg:
        s.save(data, "incident", msg, {"incident": a.id or data["incidents"][-1]["id"]})
        print(f"  {msg}")
        _rebuild(s)
        _maybe_commit(a, s, f"Review {data['meta']['system']}: {msg}")
    ds = lcm.working_dataset(s.load(), kb)
    views = [i for i in ds.get("incidents", []) if not a.id or i["id"] == (a.id or "")] if not a.new else ds["incidents"][-1:]
    if not views:
        print("No incidents logged." + ("" if a.id else f"\nLog one: aigov incident {_sid(s)} --new --title \"...\" --kind personal-data-breach --aware 2026-12-04T09:30"))
        return 0
    for inc in views:
        if a.all or a.id or a.new or inc["status"] != "closed":
            _print_incident(inc)
    if a.new:
        v = views[0]
        if v["obligations"]:
            print(f"\nRecord each report when sent: aigov incident {_sid(s)} {v['id']} --reported RULE:STAGE --on DATE --ref \"authority reference\"")
            print(f"or why none is needed:        aigov incident {_sid(s)} {v['id']} --not-required RULE:STAGE --note \"...\"")
        ctl = v.get("controls") or ["INC-01", "MON-01"]
        print(f"Check the controls that should have prevented or caught it: aigov recheck {_sid(s)} --control {','.join(ctl)}")
    return 0


# --------------------------------------------------------------------------- misc

def cmd_scan(a) -> int:
    return ai_inventory.main([a.target] + (["--format", a.format] if a.format else [])
                             + sum((["--include", g] for g in a.include), []) + sum((["--exclude", g] for g in a.exclude), []))


def cmd_jurisdictions(a) -> int:
    kb = kbmod.load()
    print("Presets:")
    for k, v in kb.registry.get("presets", {}).items():
        if not v:
            continue
        print(f"  {k:10} {', '.join(v)}")
    print("\nJurisdictions:")
    for j in kb.registry["jurisdictions"]:
        print(f"  {j['id']:15} {j['status']:27} conf={j['confidence']:6} {j['name'][:90]}")
    print("\nFrameworks (not law; ignored unless you list them by id in -j, and never affect the legal verdict):")
    for f in kb.registry["frameworks"]:
        print(f"  {f['id']:15} {f['name']}")
    return 0


def cmd_validate(a) -> int:
    import validate_kb
    return validate_kb.main([])


def cmd_registry(a) -> int:
    for s in sysm.systems():
        _rebuild(s)
    sysm.build_registry()
    return 0


def cmd_serve(a) -> int:
    import server
    return server.serve(a)


def cmd_demo(a) -> int:
    slug = "acme-lending-support-agent-example"
    if not (REVIEWS / slug / "assessment.json").exists():
        sysm.publish(sysm.System(ROOT / "examples" / "support-agent" / "assessment.json"))
    else:
        sysm.build_working(sysm.System(REVIEWS / slug / "assessment.json"))
    a.dir = None
    import server
    return server.serve(a)


# --------------------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aigov", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("start", help="scan a target and create its system record")
    s.add_argument("target")
    s.add_argument("-j", "--jurisdictions", help="comma-separated ids or presets, e.g. eu,uk or global")
    s.add_argument("--name", help="system name")
    s.add_argument("--include", action="append", default=[], help="review only paths matching this glob (repeatable)")
    s.add_argument("--exclude", action="append", default=[], help="skip paths matching this glob (repeatable)")
    s.add_argument("--out", help="record directory (default reviews/<system>)")
    s.add_argument("--force", action="store_true", help="overwrite an existing assessment.json")

    for name, hlp in (("status", "what is still to be assessed"), ("build", "build the review app and workbook"),
                      ("publish", "freeze a dated, signed-off snapshot"), ("gaps", "what keeps the system (or one law) from green")):
        s = sp.add_parser(name, help=hlp)
        s.add_argument("system", nargs="?", help="system id (folder under reviews/) or path to an assessment")
        if name == "build":
            s.add_argument("--out")
            s.add_argument("--no-xlsx", action="store_true")
        if name == "publish":
            s.add_argument("--name", help="registry folder name (default: slug of meta.system)")
            s.add_argument("--commit", action="store_true", help="git commit the snapshot")
            s.add_argument("--force", action="store_true", help="publish even if TODOs remain (a draft)")
        if name == "gaps":
            s.add_argument("--law", help="regime id, e.g. eu-ai-act")

    s = sp.add_parser("set", help="change review settings: jurisdictions, tags, roles, scope, overrides")
    s.add_argument("system")
    s.add_argument("--jurisdictions", help="replace the whole list, e.g. eu,uk")
    s.add_argument("--add-jurisdiction", action="append", default=[])
    s.add_argument("--remove-jurisdiction", action="append", default=[])
    s.add_argument("--tag", action="append", default=[], help="add risk tag(s), comma-separated (or --tag=-x to remove)")
    s.add_argument("--remove-tag", action="append", default=[])
    s.add_argument("--role", action="append", default=[], help="add role(s), e.g. provider,deployer")
    s.add_argument("--remove-role", action="append", default=[])
    s.add_argument("--include", action="append", default=[], help="add an include glob to the scope")
    s.add_argument("--exclude", action="append", default=[], help="add an exclude glob to the scope")
    s.add_argument("--clear-scope", action="store_true")
    s.add_argument("--owner")
    s.add_argument("--name")
    s.add_argument("--override", action="append", default=[], help='PROVISION=not-applicable:"rationale"')
    s.add_argument("--remove-override", action="append", default=[])
    s.add_argument("--stage", help="lifecycle stage: pre-production, pilot, production or retired")
    s.add_argument("--launched", help="date the system went live (YYYY-MM-DD)")
    s.add_argument("--review-every", help="days between periodic reviews (default 365)")
    s.add_argument("--next-review", help="date of the next review, overriding the cycle ('' clears it)")
    s.add_argument("--target", help="where the reviewed code lives on this machine (when it moved)")
    s.add_argument("--preview", action="store_true", help="show the impact without writing")
    s.add_argument("--no-request", action="store_true", help="do not queue newly relevant controls for the agent")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("mark", help="record a control or finding outcome, with evidence")
    s.add_argument("system")
    s.add_argument("--control", help="control id(s), comma-separated")
    s.add_argument("--finding", help="finding id(s), comma-separated")
    s.add_argument("--status", help="control: gap|partial|unverified|met|not-applicable · finding: open|accepted-risk|fixed")
    s.add_argument("--summary")
    s.add_argument("--measure", action="append", default=[], help="a measure now in place (repeatable)")
    s.add_argument("--evidence", action="append", default=[], help='"kind|ref|quote", e.g. "code|src/chat.tsx:12|You are chatting with an AI"')
    s.add_argument("--test", action="append", default=[], help="a test run id as evidence, e.g. T-001")
    s.add_argument("--component", action="append", default=[])
    s.add_argument("--replace-evidence", action="store_true", help="replace the evidence instead of adding to it")
    s.add_argument("--note", help="finding note: why fixed, or who accepted the risk")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("articles", help="every article of the full legal texts in scope, with its state for this system")
    s.add_argument("system")
    s.add_argument("--state", choices=["applies", "upcoming", "needs-decision", "not-applicable", "reference"])
    s.add_argument("--status", choices=["gap", "partial", "unverified", "not-assessed", "met"])
    s.add_argument("--law", help="regime id (eu-ai-act) or instrument id (eu-ai-act-text)")
    s.add_argument("--all", action="store_true", help="include not-applicable and reference articles")
    s.add_argument("--reasons", action="store_true")
    s.add_argument("--limit", type=int)

    s = sp.add_parser("decide", help="record whether an article of the full legal text binds this system")
    s.add_argument("system")
    s.add_argument("--article", action="append", required=True, help="INSTRUMENT#NODE, e.g. eu-ai-act-text#art-6, or a pattern with * (repeatable)")
    s.add_argument("--applies", choices=["yes", "no"])
    s.add_argument("--status", choices=["gap", "partial", "unverified", "met"], help="override the status from the mapped controls")
    s.add_argument("--rationale", help="why it does or does not bind this system")
    s.add_argument("--evidence", action="append", default=[], help='"kind|ref|quote"')
    s.add_argument("--test", action="append", default=[])
    s.add_argument("--clear", action="store_true", help="remove the decision")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("ask", help="questions a person must answer to close the review's gaps (owner, open questions, unknowns, risk profile, unverified controls, article decisions)")
    s.add_argument("system")
    s.add_argument("--only", help="groups to ask, comma-separated: " + ", ".join(qmod.GROUPS))
    s.add_argument("--law", help="article questions for one regime or instrument only (e.g. uk, eu-gdpr-text)")
    s.add_argument("--list", action="store_true", help="list the questions without asking")
    s.add_argument("--json", action="store_true", help="list the questions as JSON")
    s.add_argument("--limit", type=int, help="ask (or list) at most this many")
    s.add_argument("--id", help="answer one question without prompts, e.g. tag:children or control:GOV-06")
    s.add_argument("--choice", help="the choice for --id (e.g. yes, no, met, applies)")
    s.add_argument("--answer", help="the answer or rationale for --id")
    s.add_argument("--no-request", action="store_true", help="do not queue newly relevant controls for the agent")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("attach", help="attach red-team or eval results from outside the code base")
    s.add_argument("system")
    s.add_argument("source", help="results file (JUnit XML, promptfoo JSON, garak JSONL, JSON, CSV or any other file) or a URL")
    s.add_argument("--name", required=True)
    s.add_argument("--kind", default="red-team", choices=["red-team", "eval", "bias-audit", "pentest", "accessibility", "other"])
    s.add_argument("--tool")
    s.add_argument("--controls", help="extra controls this run is evidence for (comma-separated)")
    s.add_argument("--components", help="components that were tested (comma-separated)")
    s.add_argument("--date", help="run date (default today)")
    s.add_argument("--summary")
    s.add_argument("--link", action="store_true", help="reference the file where it is (path and hash) instead of copying it in")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("recheck", help="create a focused, scoped task for the coding agent and print its brief")
    s.add_argument("system")
    s.add_argument("--control")
    s.add_argument("--finding")
    s.add_argument("--law")
    s.add_argument("--provision")
    s.add_argument("--paths", action="append", default=[], help="limit to these paths or globs (overrides the system scope)")
    s.add_argument("--note")
    s.add_argument("--queue-only", action="store_true", help="queue it for later instead of taking it now")

    s = sp.add_parser("inbox", help="requests from the app or CLI waiting for the coding agent")
    s.add_argument("--wait", action="store_true", help="block until a request arrives, then print its brief")
    s.add_argument("--timeout", type=float)
    s.add_argument("--take")
    s.add_argument("--done")
    s.add_argument("--fail")
    s.add_argument("--note")
    s.add_argument("--all", action="store_true")
    s.add_argument("--commit", action="store_true")

    s = sp.add_parser("due", help="what needs attention: reviews due, incident reports, obligations starting, changed code or law")
    s.add_argument("system", nargs="?")
    s.add_argument("--within", type=int, default=60, help="look this many days ahead (default 60)")
    s.add_argument("--no-code", action="store_true", help="do not compare the code (faster)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--strict", action="store_true", help="exit 1 when anything is overdue (for CI)")
    s.add_argument("-v", "--verbose", action="store_true")

    s = sp.add_parser("update", help="what changed since the last review, and one scoped re-check for the coding agent")
    s.add_argument("system")
    s.add_argument("--queue", action="store_true", help="queue the re-check for the coding agent")
    s.add_argument("--take", action="store_true", help="queue it and print the brief now")
    s.add_argument("--paths", action="append", default=[], help="limit the re-check to these paths (default: the changed files)")
    s.add_argument("--note")
    s.add_argument("--no-scan", action="store_true", help="skip scanning the changed files")
    s.add_argument("--json", action="store_true")
    s.add_argument("-v", "--verbose", action="store_true")

    s = sp.add_parser("diff", help="compare two builds: snapshots, or the working copy with the last snapshot")
    s.add_argument("system")
    s.add_argument("frm", nargs="?", metavar="FROM", help="snapshot folder, 'latest' (default) or 'previous'")
    s.add_argument("to", nargs="?", metavar="TO", help="snapshot folder or 'current' (default)")
    s.add_argument("--json", action="store_true")
    s.add_argument("-v", "--verbose", action="store_true")

    s = sp.add_parser("incident", help="log an incident and track the reports each law requires")
    s.add_argument("system")
    s.add_argument("id", nargs="?", help="incident id, e.g. I-001")
    s.add_argument("--new", action="store_true", help="log a new incident")
    s.add_argument("--title")
    s.add_argument("--kind", help="comma-separated: " + ", ".join(lcm.KINDS))
    s.add_argument("--aware", help="when your organisation became aware (ISO date-time): reporting clocks start here")
    s.add_argument("--occurred")
    s.add_argument("--severity", default="medium", choices=lcm.INC_SEVERITIES)
    s.add_argument("--flag", help="comma-separated: " + ", ".join(lcm.FLAGS))
    s.add_argument("--description")
    s.add_argument("--controls", help="controls that failed or are involved (comma-separated)")
    s.add_argument("--components", help="components involved (comma-separated)")
    s.add_argument("--reported", metavar="RULE[:STAGE]", help="record a report as sent")
    s.add_argument("--not-required", metavar="RULE[:STAGE]", help="record that a report is not required (needs --note)")
    s.add_argument("--on", help="when the report was sent")
    s.add_argument("--ref", help="the authority's reference")
    s.add_argument("--close", action="store_true")
    s.add_argument("--reopen", action="store_true")
    s.add_argument("--force", action="store_true", help="close although reports are not recorded")
    s.add_argument("--note")
    s.add_argument("--all", action="store_true", help="include closed incidents")
    s.add_argument("--commit", action="store_true")

    sp.add_parser("systems", help="list systems in the registry")
    sp.add_parser("registry", help="rebuild every system's current build, reviews/index.html and README")
    for name in ("serve", "demo"):
        s = sp.add_parser(name, help="the app on localhost" if name == "serve" else "open the app on the bundled example")
        if name == "serve":
            s.add_argument("dir", nargs="?", help="serve built reviews found under DIR, read-only, instead of the registry")
        s.add_argument("--port", type=int, default=8765)
        s.add_argument("--open", action="store_true", help="open a browser")
        s.add_argument("--agent", help='command that runs your coding agent on a request, e.g. "claude -p" (the brief is appended)')
        s.add_argument("--commit", action="store_true", help="git commit every change made in the app")
    s = sp.add_parser("scan", help="run the AI inventory scanner")
    s.add_argument("target")
    s.add_argument("--format", choices=["markdown", "json"])
    s.add_argument("--include", action="append", default=[])
    s.add_argument("--exclude", action="append", default=[])
    sp.add_parser("jurisdictions", help="list jurisdictions and presets")
    sp.add_parser("validate", help="validate the knowledge base")
    a = ap.parse_args(argv)
    cmds = {"start": cmd_start, "status": cmd_status, "build": cmd_build, "publish": cmd_publish, "set": cmd_set,
            "mark": cmd_mark, "attach": cmd_attach, "articles": cmd_articles, "decide": cmd_decide, "ask": cmd_ask, "gaps": cmd_gaps, "recheck": cmd_recheck, "inbox": cmd_inbox,
            "systems": cmd_systems, "registry": cmd_registry, "serve": cmd_serve, "demo": cmd_demo, "scan": cmd_scan,
            "jurisdictions": cmd_jurisdictions, "validate": cmd_validate, "due": cmd_due, "update": cmd_update, "diff": cmd_diff,
            "incident": cmd_incident}
    return cmds[a.cmd](a)


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # `aigov articles | head` exits quietly
    sys.exit(main())
