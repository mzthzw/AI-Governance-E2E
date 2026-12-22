---
name: ai-risk-triage
description: Quick AI risk triage of an idea, feature, PR or code base. Classifies it under the EU AI Act and other selected AI laws, runs the prohibited-practice screen, and lists the top obligations and red flags in under a page. Use for early-stage ideas, PR checks, or "is this high-risk?" questions. For a full pre-production review use ai-governance-review.
argument-hint: "[target path | 'idea: …'] [--jurisdictions eu,uk,us | global]"
---

# AI Risk Triage

A fast, one-page version of `ai-governance-review`. Locate the knowledge base root `$KB` exactly as described in the `ai-governance-review` skill (walk up from this skill's real path to the directory containing `jurisdictions/registry.yaml`).

## Steps

1. **Profile (5 minutes' worth).** For code: run `python3 "$KB/scripts/ai_inventory.py" <target> --max-examples 2` and skim the key files. For ideas: use the ★ questions in `$KB/playbooks/intake-questionnaire.md`. Assume and state assumptions rather than asking, unless geography is completely unknown (then default to `global` and say so).
2. **Classify** per in-scope jurisdiction (default `global`): read the relevant sections of the jurisdiction files (classification and prohibited-practice sections only).
3. **Prohibited-practice screen** (`GOV-03`).
4. **Top obligations**: list the 5–10 most significant controls from `$KB/controls/control-catalog.yaml` that apply given the tags, with the legal provisions and dates.
5. **Red flags** from code or description.

## Output (inline, no files unless asked)

```
## AI Risk Triage: <name>
**Classification:** EU AI Act: … | GDPR: … | UK: … | US: … | …
**Prohibited-practice screen:** pass / FAIL (reason)
**Risk level for governance purposes:** Low / Medium / High / Unacceptable
### Top obligations
| Control | Why it applies | Legal basis (date) |
### Red flags
### Assumptions and open questions
### Recommended next step
(e.g. run /ai-governance-review before launch; complete DPIA; bias audit)
_Not legal advice. Knowledge base last verified <date>; <caveats>._
```
