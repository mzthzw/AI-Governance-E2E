# Extending the knowledge base

## Add a jurisdiction

1. **Create the file** under `jurisdictions/<region>/<name>.md` (or add a `## <section-id>` heading to an existing grouped file, as `us/states.md` does). Use this structure:

```markdown
---
id: xx
title: "Country: Law name"   # quote titles containing ': '
instrument: Official citation
last_verified: YYYY-MM-DD
confidence: high | medium | low
primary_sources:
  - https://official-source
verify_notes:
  - Anything uncertain or pending
---

# Title

## 1. Scope and applicability   (who, what, territorial reach, exemptions)
## 2. Classification / risk tiers
## 3. Obligations                (table: obligation | who | practical check | applies from)
## 4. Prohibitions
## 5. Penalties and enforcement
## Checklist
- [ ] XX-01 …   (stable IDs; never renumber, only append)
```

2. **Register it** in `jurisdictions/registry.yaml` with `applies_when` triggers, status and confidence. Add it to the relevant presets (`global` and its region).
3. **Add its provisions**: for each obligation, add an entry to `requirements/provisions.yaml` with an id prefixed by the regime id (e.g. `xx/art-5`), `ref`, `group`, `title`, `obligation`, applicability (`applies_if` any-of tags, `requires` all-of tags, `roles`, `applies_from`) and the `controls` that satisfy it. If no control fits, add a new control to `controls/control-catalog.yaml` (new id, `applies_if` tags, evidence, severity). The dashboard and workbook pick it up automatically.
4. If you need a new **profile tag**, add it to the enum in `schemas/system-profile.schema.json` and, if it is detectable in code, a rule in `scripts/ai_inventory.py`.
5. Run `python3 scripts/validate_kb.py`.
6. Add a `CHANGELOG.md` entry.

The **`ai-law-refresh`** skill automates steps 1–6 when you ask Claude Code: `/ai-law-refresh add:Switzerland`.

## Add a control
Controls must be **testable**: a reviewer should be able to say met, partial or gap from code, docs or configuration. Include an `evidence` list of what proves it and a `severity_if_missing` default.

## Add a scanner rule
Add a `Rule(...)` to `RULES` in `scripts/ai_inventory.py`. Keep patterns specific to avoid noise; domain rules are thresholded. Re-run on `examples/support-agent` and on a real repo to check for false positives.

## Quality bar
- **Primary sources** for every status claim; secondary trackers only as leads.
- **Dates of application**, not just enactment.
- **Honest confidence.** A wrong "high" is worse than a "low".
