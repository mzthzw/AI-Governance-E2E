"""Questions that close a review's gaps: what AI-Gov needs a person to tell it.

The coding agent reads the code; some facts are not in the code (who owns the system, whether employees
are told, whether training happened, whether an exemption applies). This module lists those questions for
one system record and applies the answers. `aigov ask` (terminal) and the Questions page in the app
(through `aigov serve`) both use it, and every answer is logged to history.jsonl like any other change.

Question groups, in the order they are asked:
  owner     the accountable owner is not recorded
  open      reviewer open questions (open_questions) without an answer
  unknown   facts the reviewer listed as unknown (profile.unknowns)
  tag       profile facts that decide which laws apply (playbooks/questions.yaml)
  control   controls the agent could not verify from the code (status unverified)
  article   articles of the full legal text that need a reviewer decision
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import yaml

import kb as kbmod

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "playbooks" / "questions.yaml"
GROUPS = ["owner", "open", "unknown", "tag", "control", "article"]
GROUP_LABEL = {"owner": "Ownership", "open": "Open questions", "unknown": "Unknown facts", "tag": "Risk profile",
               "control": "Controls to confirm", "article": "Article decisions"}
CONTROL_CHOICES = [("met", "In place"), ("partial", "Partly in place"), ("gap", "Not in place"), ("not-applicable", "Not applicable")]

_bank_cache: list | None = None


def bank() -> list[dict]:
    global _bank_cache
    if _bank_cache is None:
        _bank_cache = (yaml.safe_load(BANK.read_text(encoding="utf-8")) or {}).get("tag_questions", []) if BANK.exists() else []
    return _bank_cache


def profile_tags() -> set[str]:
    import json
    sch = json.loads((ROOT / "schemas" / "system-profile.schema.json").read_text(encoding="utf-8"))
    return set(sch["properties"]["tags"]["items"].get("enum", []))


def _prov_ids(kb) -> set[str]:
    return {p["id"] for p in kb.provisions}


def _today() -> str:
    return dt.date.today().isoformat()


def answered_ids(data: dict) -> set[str]:
    return {a["id"] for a in data.get("answers", [])}


def _when(cond: dict | None, tags: set, jurs: list[str]) -> bool:
    if not cond:
        return True
    if cond.get("tags_any") and not tags & set(cond["tags_any"]):
        return False
    if cond.get("tags_all") and not set(cond["tags_all"]) <= tags:
        return False
    if cond.get("jurisdictions_any") and not any(j.startswith(p) for j in jurs for p in cond["jurisdictions_any"]):
        return False
    return True


def _decided(item_id: str, decisions: list[dict]) -> bool:
    import build_review
    return build_review._decision_for(item_id, decisions) is not None


def collect(data: dict, kb=None, articles: list[dict] | None = None) -> list[dict]:
    """Every unanswered question for this record, most important first.

    `articles` is the article list of a built dataset (review.data.json); without it article questions are skipped.
    """
    kb = kb or kbmod.load()
    out: list[dict] = []
    prov_ids, all_tags, controls = _prov_ids(kb), profile_tags(), kb.controls
    done = answered_ids(data)
    meta, prof = data.get("meta", {}), data.get("profile", {})
    tags = set(prof.get("tags", []))
    jurs = prof.get("jurisdictions_in_scope") or kb.resolve_jurisdictions(meta.get("jurisdictions", []))

    if not (meta.get("owner") or "").strip() and "owner" not in done:
        out.append({"id": "owner", "group": "owner", "prompt": "Who is accountable for this AI system (team or person)?",
                    "why": "Every in-scope law expects a named owner; it is shown on the review and in the registry.",
                    "choices": [], "text": "required", "text_label": "Owner"})

    for q in data.get("open_questions", []):
        if q.get("answer") or f"open:{q.get('id')}" in done:
            continue
        aff = q.get("affects", [])
        decidable = [x for x in aff if "#" in x or x in prov_ids]
        out.append({"id": f"open:{q['id']}", "group": "open", "prompt": q.get("question", ""), "why": q.get("impact", ""),
                    "affects": aff, "ref": q["id"],
                    "choices": ([{"value": "applies", "label": "So it applies"}, {"value": "not-applicable", "label": "So it does not apply"}]
                                if decidable else []) + [{"value": "record", "label": "Just record the answer"}],
                    "text": "required", "text_label": "Answer"})

    for i, u in enumerate(prof.get("unknowns", [])):
        qid = f"unknown:{_key(u)}"
        if qid in done:
            continue
        out.append({"id": qid, "group": "unknown", "prompt": f"{u}?" if not u.rstrip().endswith("?") else u,
                    "why": "Listed as unknown in the profile; the answer is recorded with the review.",
                    "choices": [], "text": "required", "text_label": "Answer", "ref": u})

    for t in bank():
        if t["tag"] in tags or t["id"] in done or t["tag"] not in all_tags or not _when(t.get("when"), tags, jurs):
            continue
        out.append({"id": t["id"], "group": "tag", "prompt": t["ask"], "why": t.get("why", ""), "tag": t["tag"],
                    "choices": [{"value": "yes", "label": "Yes"}, {"value": "no", "label": "No"}],
                    "text": "optional", "text_label": "Note (optional)"})

    for c in data.get("controls", []):
        if c.get("status") != "unverified" or f"control:{c['id']}" in done:
            continue
        k = controls.get(c["id"], {})
        out.append({"id": f"control:{c['id']}", "group": "control", "ref": c["id"],
                    "prompt": f"{k.get('title', c['id'])}: is this in place?",
                    "why": (c.get("summary") or "") + (" " if c.get("summary") else "") + "The agent could not verify it from the code.",
                    "choices": [{"value": v, "label": lbl} for v, lbl in CONTROL_CHOICES],
                    "text": "required", "text_label": "What is in place, and where is it recorded?"})

    decisions = data.get("article_decisions", [])
    for a in articles or []:
        if a.get("state") != "needs-decision" or _decided(a["id"], decisions):
            continue
        out.append({"id": f"article:{a['id']}", "group": "article", "ref": a["id"], "inst": a.get("inst"), "regime": a.get("regime"),
                    "prompt": f"Does {a.get('ref', a['id'])} ({a.get('title', '')}) bind this system?".replace(" ()", ""),
                    "why": a.get("reason", ""),
                    "choices": [{"value": "yes", "label": "Applies"}, {"value": "no", "label": "Does not apply"}],
                    "text": "required", "text_label": "Why (recorded as the rationale)"})
    for q in out:
        q["group_label"] = GROUP_LABEL[q["group"]]
    return out


def _key(text: str) -> str:
    import hashlib
    return hashlib.sha1(text.strip().lower().encode()).hexdigest()[:8]


def find(questions: list[dict], qid: str) -> dict | None:
    return next((q for q in questions if q["id"] == qid), None)


def apply(data: dict, kb, q: dict, choice: str | None, text: str, who: str) -> dict:
    """Apply one answer to the record in place. Returns {message, changes, settings}."""
    import system as sysm
    text = (text or "").strip()
    choice = (choice or "").strip() or None
    values = [c["value"] for c in q.get("choices", [])]
    if values and choice not in values:
        raise ValueError(f"{q['id']}: choose one of {', '.join(values)}")
    if q.get("text") == "required" and not text:
        raise ValueError(f"{q['id']}: an answer is required")
    stamp = f"{who}, {_today()}"
    changes: list[str] = []
    settings = False
    g = q["group"]

    if g == "owner":
        changes += sysm.apply_settings(data, {"owner": text}, kb)
        settings = True
    elif g == "open":
        oq = next(o for o in data.get("open_questions", []) if o["id"] == q["ref"])
        oq.update({"answer": text, "answered_by": who, "answered_at": _today()})
        changes.append(f"{q['ref']} answered: {text}")
        if choice in ("applies", "not-applicable"):
            rationale = f"{q['ref']}: {text} ({stamp})"
            ovs, prov_ids = [], _prov_ids(kb)
            for x in q.get("affects", []):
                if "#" in x:
                    prev = next((d for d in data.get("article_decisions", []) if d["id"] == x and d.get("applies")), {})
                    keep = choice == "applies"  # keep an earlier applies decision's status and evidence
                    changes.append(sysm.decide_article(data, x, keep, rationale, prev.get("status") if keep else None,
                                                       prev.get("evidence") if keep else None))
                elif x in prov_ids:
                    ovs.append({"id": x, "applicability": "applicable" if choice == "applies" else "not-applicable", "rationale": rationale})
            if ovs:
                changes += sysm.apply_settings(data, {"overrides": ovs}, kb)
                settings = True
    elif g == "unknown":
        prof = data["profile"]
        prof["unknowns"] = [u for u in prof.get("unknowns", []) if u != q["ref"]]
        changes.append(f"Unknown resolved: {q['ref']}: {text}")
    elif g == "tag":
        if choice == "yes":
            changes += sysm.apply_settings(data, {"tags": data["profile"].get("tags", []) + [q["tag"]]}, kb)
            settings = True
        else:
            changes.append(f"Not {q['tag']}" + (f": {text}" if text else ""))
    elif g == "control":
        ev = [{"kind": "interview", "ref": f"Answer from {stamp}", "quote": text}]
        ctl = next(c for c in data["controls"] if c["id"] == q["ref"])
        summary = (ctl.get("summary") or "").strip()
        summary = (summary + " " if summary else "") + f"Confirmed by {who} ({_today()}): {text}"
        if choice == "not-applicable":
            ctl["status"] = "not-applicable"
            ctl["summary"] = summary
            ctl["evidence"] = ctl.get("evidence", []) + ev
            changes.append(f"{q['ref']}: unverified → not-applicable")
        else:
            changes.append(sysm.mark_control(data, q["ref"], choice, summary, evidence=ev, kb=kb))
    elif g == "article":
        changes.append(sysm.decide_article(data, q["ref"], choice == "yes", f"{text} ({stamp})"))
    data.setdefault("answers", []).append({"id": q["id"], "question": q["prompt"], **({"choice": choice} if choice else {}),
                                           **({"answer": text} if text else {}), "by": who, "at": sysm.now()})
    return {"message": "; ".join(c for c in changes if c) or f"{q['id']} answered", "changes": changes, "settings": settings}


def articles_for(s) -> list[dict]:
    """Article states from the system's latest build (fast); build it when there is none."""
    import json
    p = s.dir / "current" / "review.data.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("articles", [])
        except ValueError:
            pass
    import build_review
    data = s.load()
    kb = kbmod.load()
    errors, _ = build_review.validate(data, kb)
    return [] if errors else build_review.build_dataset(data, kb).get("articles", [])


def answer(s, qid: str, choice: str | None, text: str, who: str, queue: bool = True, expect_etag: str | None = None,
           articles: list[dict] | None = None, kb=None) -> dict:
    """Validate, apply and save one answer to a living record (logged as action 'answer').

    A 'yes' to a risk-profile question can make more controls relevant: like `aigov set`, they are queued for the
    coding agent as an 'assess' request (unless queue is False). Returns {message, request, etag}.
    """
    import build_review
    import system as sysm
    kb = kb or kbmod.load()
    data = s.load()
    q = find(collect(data, kb, articles if articles is not None else (articles_for(s) if qid.startswith("article:") else [])), qid)
    if not q:
        raise ValueError(f"no open question {qid} (already answered, or the record changed)")
    new_unassessed: list[str] = []
    if q["group"] == "tag" and choice == "yes":
        pv = sysm.preview(data, {"tags": data["profile"].get("tags", []) + [q["tag"]]}, kb)
        new_unassessed = pv["new_unassessed"]
    res = apply(data, kb, q, choice, text, who)
    errors, _ = build_review.validate(data, kb)
    if errors:
        raise ValueError("this answer would make the assessment invalid: " + "; ".join(errors))
    summary = res["message"] if q.get("ref") and str(q["ref"]) in res["message"] else f"{q['id']}: {res['message']}"
    s.save(data, "answer", summary, {"question": q["id"], "choice": choice, "answer": text},
           expect_etag=expect_etag, who=who)
    req = None
    if new_unassessed and queue and s.in_registry:
        req = s.add_request("assess", {"controls": new_unassessed}, note=f"Newly relevant after answering {q['id']}: {res['message']}", source=who)
    return {"message": res["message"], "request": req, "etag": s.etag(), "question": q}
