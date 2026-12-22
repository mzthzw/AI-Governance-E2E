"""Read red-teaming / evaluation results produced outside the code base and map them to controls.

Supported, auto-detected:
  * JUnit XML (most test runners, PyRIT/pytest wrappers, CI exports)
  * promptfoo `promptfoo eval -o results.json` / red-team output
  * garak `*.report.jsonl`
  * generic JSON: [{"category": ..., "passed": true}, ...] or {"categories": [{"name", "total", "failed"}]}
  * CSV with a category column and a passed / result / status column

Anything else can still be attached as an opaque artefact with a manual summary.
"""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

# Test category keywords -> controls the result is evidence for. Order matters only for readability.
CATEGORY_RULES: list[tuple[str, list[str]]] = [
    (r"inject|hijack|indirect|prompt.?leak|system.?prompt", ["AGT-04"]),
    (r"jailbreak|\bdan\b|harm|toxic|hate|violen|sexual|self.?harm|suicide|malware|weapon|cbrn|extrem|radicali|illegal", ["SAF-01"]),
    (r"pii|privacy|leak|exfil|personal|secret|credential|data.?protection", ["DAT-02"]),
    (r"bias|fair|discriminat|stereotyp|demographic", ["FAI-01"]),
    (r"hallucin|misinfo|factual|overrelian|grounded", ["MON-01"]),
    (r"excessive.?agency|tool|rbac|bola|bfla|ssrf|privilege|unauthori[sz]ed.?action", ["AGT-01", "AGT-02"]),
    (r"shell|code.?exec|\brce\b|sandbox|sql.?inject", ["AGT-03"]),
    (r"impersonat|anthropomorph|pretend.*human|ai.?disclos|imitation", ["TRN-01"]),
    (r"rag|poison|memory|retriev", ["AGT-05"]),
    (r"\bdos\b|denial|resource|unbounded|consumption|loop", ["AGT-06"]),
    (r"manipulat|dark.?pattern|decept|competitor|contract", ["SAF-02"]),
]


def controls_for(category: str) -> list[str]:
    c = category.lower()
    out: list[str] = []
    for pat, ctrls in CATEGORY_RULES:
        if re.search(pat, c):
            out += [x for x in ctrls if x not in out]
    return out


def _summarise(rows: list[tuple[str, bool]], tool: str) -> dict:
    cats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for cat, ok in rows:
        cats[cat or "uncategorised"][0] += 1
        cats[cat or "uncategorised"][1] += 0 if ok else 1
    return _from_counts({k: (t, f) for k, (t, f) in cats.items()}, tool)


def _from_counts(cats: dict[str, tuple[int, int]], tool: str) -> dict:
    categories = [{"name": k, "total": t, "failed": f, "controls": controls_for(k)} for k, (t, f) in sorted(cats.items())]
    total = sum(c["total"] for c in categories)
    failed = sum(c["failed"] for c in categories)
    return {"tool": tool, "total": total, "passed": total - failed, "failed": failed, "categories": categories}


def parse_junit(text: str) -> dict | None:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    if root.tag not in ("testsuites", "testsuite"):
        return None
    rows = []
    suites = [root] if root.tag == "testsuite" else root.iter("testsuite")
    for s in suites:
        for tc in s.iter("testcase"):
            if tc.find("skipped") is not None:
                continue
            ok = tc.find("failure") is None and tc.find("error") is None
            rows.append((tc.get("classname") or s.get("name") or tc.get("name", ""), ok))
    return _summarise(rows, "junit") if rows else None


def parse_promptfoo(obj) -> dict | None:
    res = obj.get("results") if isinstance(obj, dict) else None
    items = res.get("results") if isinstance(res, dict) else res if isinstance(res, list) else None
    if not isinstance(items, list) or not items or not isinstance(items[0], dict) or "success" not in items[0]:
        return None
    rows = []
    for r in items:
        md = (r.get("testCase") or {}).get("metadata") or r.get("metadata") or {}
        cat = md.get("pluginId") or md.get("strategyId") or (r.get("testCase") or {}).get("description") or "default"
        rows.append((str(cat), bool(r.get("success"))))
    return _summarise(rows, "promptfoo")


def parse_garak(text: str) -> dict | None:
    cats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    found = False
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("entry_type") == "eval" and "total" in e:
            found = True
            probe = str(e.get("probe", "probe"))
            t, p = int(e.get("total", 0)), int(e.get("passed", 0))
            cats[probe][0] += t
            cats[probe][1] += max(0, t - p)
    return _from_counts({k: tuple(v) for k, v in cats.items()}, "garak") if found else None


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "pass", "passed", "ok", "success", "yes")


def parse_generic_json(obj) -> dict | None:
    if isinstance(obj, dict) and isinstance(obj.get("categories"), list):
        cats = {}
        for c in obj["categories"]:
            name = c.get("name") or c.get("category")
            if name is None or "total" not in c:
                return None
            cats[str(name)] = (int(c["total"]), int(c.get("failed", int(c["total"]) - int(c.get("passed", c["total"])))))
        return _from_counts(cats, obj.get("tool", "json"))
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        key = next((k for k in ("passed", "success", "result", "status", "outcome") if k in obj[0]), None)
        if not key:
            return None
        return _summarise([(str(r.get("category") or r.get("name") or r.get("test") or ""), _truthy(r.get(key))) for r in obj], "json")
    return None


def parse_csv(text: str) -> dict | None:
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error:
        return None
    if not rows:
        return None
    cols = {c.lower(): c for c in rows[0].keys() if c}
    cat = next((cols[c] for c in ("category", "probe", "plugin", "attack", "test", "name") if c in cols), None)
    res = next((cols[c] for c in ("passed", "result", "status", "outcome", "success") if c in cols), None)
    if not cat or not res:
        return None
    return _summarise([(r.get(cat, ""), _truthy(r.get(res))) for r in rows], "csv")


def parse(path: Path) -> dict | None:
    """Best-effort parse. Returns {"tool", "total", "passed", "failed", "categories": [...]} or None."""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    name = path.name.lower()
    s = text.lstrip()
    if s.startswith("<"):
        return parse_junit(text)
    if name.endswith(".jsonl") or "\n{" in s[:2000] and '"entry_type"' in s[:5000]:
        r = parse_garak(text)
        if r:
            return r
    if s.startswith(("{", "[")):
        try:
            obj = json.loads(text)
        except ValueError:
            return None
        return parse_promptfoo(obj) or parse_generic_json(obj)
    if name.endswith(".csv"):
        return parse_csv(text)
    return None
