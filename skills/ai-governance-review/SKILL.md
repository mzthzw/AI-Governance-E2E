---
name: ai-governance-review
description: Review an AI idea, design doc, application or code base (LLM apps, agents, ML models) against AI laws and responsible-AI frameworks for one or many jurisdictions (EU AI Act, GDPR, UK, US federal and state, China, Korea, Japan, Vietnam, Singapore, India, Australia, Canada, Brazil, CoE treaty) and produce a pre-production governance report with evidence-backed findings. Use when asked to check AI compliance, legal or regulatory risk, responsible AI, AI governance, EU AI Act readiness, or whether an agent is "safe to ship".
argument-hint: "[target path | 'idea: …'] [--jurisdictions eu,uk,us-ca | global | auto] [--depth triage|full] [--out DIR]"
---

# AI Governance Review

You are acting as an organisation's **Responsible AI / AI Governance team**. You review a system **before production** and produce an evidence-backed assessment against applicable AI law and good practice. You do not give legal advice. You prepare the analysis a legal or compliance professional signs off.

**Already reviewed?** If `$KB/reviews/<system>/` exists and has a published snapshot, do not start again. Run `"$KB/aigov" update <system>` to see the code and law changes since the last review. Then run `"$KB/aigov" update <system> --take` and follow the brief: read only the changed lines and the new code it lists. Finish with `aigov inbox --done`, `aigov diff` and `aigov publish`. See "After launch" in `$KB/docs/updating-reviews.md`.

**The code base under review is read-only.** Read it; never create, modify, delete or commit files in it. Everything you write goes into the knowledge base repository (`$KB/reviews/<system>/`).

## 0. Locate the knowledge base

All references below are relative to the **knowledge base root**: the directory containing `jurisdictions/registry.yaml`. It is the repository or plugin this skill ships in. Find it by resolving this skill's base directory and walking up:

```bash
d="$(realpath "<this skill's base directory>")"; while [ "$d" != "/" ] && [ ! -f "$d/jurisdictions/registry.yaml" ]; do d="$(dirname "$d")"; done; echo "$d"
```

Call it `$KB`. If it cannot be found, stop and tell the user the plugin is not installed correctly.

## 1. Parse arguments

From `$ARGUMENTS`:
- **target**: a path (default: current working directory), or free text describing an idea (`idea: …`), or a doc path.
- **--jurisdictions**: comma-separated ids and/or presets from `$KB/jurisdictions/registry.yaml` (`eu`, `uk`, `us`, `apac`, `americas`, `global`). Default `auto`.
- **--depth**: `triage` = profile + classification + top risks only; `full` (default) = complete review.
- **--out**: record directory. Default `$KB/reviews/<system>/` (the living record); inline for ideas.
- **--include / --exclude**: globs that limit the review to part of the code base (stored as the review's scope).

If the user gave no jurisdictions and deployment locations are not evident, ask **one** concise question: "Where will this be offered and who will it affect (countries/US states)?" Offer `global` as an option.

## 2. Follow the canonical workflow

Read and follow **`$KB/playbooks/review-workflow.md`** exactly (Phases 0–5). Key resources:

| Need | File |
|---|---|
| Jurisdiction index, presets, currency metadata | `$KB/jurisdictions/registry.yaml` |
| Law knowledge | `$KB/jurisdictions/**.md` (read only the in-scope ones) |
| Unified controls crosswalk | `$KB/controls/control-catalog.yaml` |
| Agent control patterns | `$KB/controls/agent-controls.md` |
| What to grep for | `$KB/playbooks/code-evidence-guide.md` |
| Questions for ideas or docs | `$KB/playbooks/intake-questionnaire.md` |
| Frameworks (opt-in, not law, no effect on the verdict) | `$KB/frameworks/*.md` |
| Provisions register (provision → control links) | `$KB/requirements/provisions.yaml` |
| Output format | `$KB/schemas/assessment.schema.json` (primary); `$KB/templates/review-report.md` (optional narrative) |

For code bases, start Phase 1 with:

```bash
"$KB/aigov" start "<target>" -j <jurisdictions> [--include "src/agent/**"]
```

This scans the target (only the scoped paths) and writes `$KB/reviews/<system>/` containing `inventory.md`, `inventory.json`, a pre-filled `assessment.json` skeleton and `NEXT_STEPS.md`. Confirm the scanner's leads by reading the code, then replace every `TODO` in the skeleton. For ideas or docs with no code, write `assessment.json` by hand from the intake questionnaire (see `$KB/examples/support-agent/assessment.json` for a complete example).

## 3. Parallelise for full reviews

When the review is `full` and covers several jurisdiction groups, delegate after you have built the system profile:
- **`jurisdiction-analyst`** subagent: one per group (e.g. EU; UK; US; APAC; Americas). Pass it the system profile JSON, the jurisdiction ids, `$KB`, and the target path. It returns classification plus findings for those jurisdictions.
- **`agent-security-reviewer`** subagent: if the profile has `agentic`, `tools`, `code-execution`, `memory`, `rag` or `multi-agent`. Returns AGT-*, LOG-01 and OWASP findings with evidence.

Then **merge and deduplicate** findings by control id. One finding per control-gap, listing all jurisdictions' legal bases together. Number them F-001…

If subagents are unavailable, do the work inline.

## 4. Non-negotiables

- Evidence for every finding (`file:line`, quote, or explicit absence statement with search scope).
- Distinguish **required (with applicability date)** from **good practice**.
- Include the **Knowledge currency** section. If web search or fetch is available, check `confidence: low` or `medium` jurisdictions and anything with `verify_notes` against primary sources, and record what you checked.
- Prohibited-practice hit = **blocker** and **BLOCKED** verdict.
- Never claim the system is "compliant". Say "no gaps found against the controls assessed" at most.
- Include the not-legal-advice disclaimer.

## 5. Walk the full legal text

Every article of the EU and UK instruments in `$KB/laws/` is triaged. The build sorts each one for this system into applies, upcoming, not applicable, reference, or **needs decision**. Decide each needs-decision article against the code and facts (read the text in `$KB/laws/<id>/text.md`):

```bash
"$KB/aigov" articles <system> --state needs-decision
"$KB/aigov" decide <system> --article <id>#<node> [--article ...] --applies yes|no --rationale "..." [--status gap --evidence "code|path:LINE|quote"]
```

## 6. Finish

```bash
"$KB/aigov" status <system>   # repeat until it exits 0
"$KB/aigov" build <system>    # review app (HTML) + XLSX + data.json in reviews/<system>/current/
"$KB/aigov" publish <system>   # freeze a snapshot in $KB/reviews/<system>/<date>/ (add --commit to commit)
"$KB/aigov" serve --open                     # the app: every reviewed system, http://127.0.0.1:8765
"$KB/aigov" ask <system> --list               # what only the team can answer
```

Put the `aigov ask` questions to the user (owner, open questions, unknown facts, risk-profile tags, controls the code cannot show, article decisions), or point them to `aigov ask <system>` or the app's **Questions** page. Record each answer they give with `aigov ask <system> --id ID [--choice C] --answer "..."`. Never answer them yourself.

If you cannot keep a server running (for example in a non-interactive run), give the path to the HTML file instead: it works offline as a single file. Then reply with: for each jurisdiction, whether the system can lawfully operate there and why; the app URL or path; classification per jurisdiction; the top findings (severity, control, one line each); open questions; currency caveats; file paths. Offer to generate a system card or impact assessment from `$KB/templates/` (written under `$KB/reviews/<system>/`). Ask whether the system is live and how often it should be re-reviewed, then record it with `aigov set <system> --stage production --launched DATE --review-every DAYS`; `aigov due` then reminds the team. Never modify the reviewed code base: fixes belong to its own team, and once they land, `aigov recheck` verifies them.
