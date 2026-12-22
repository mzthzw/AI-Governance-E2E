# AI-Gov guide

The detail behind the [front page](../README.md): coverage, keeping reviews current, how it works and how the repository is laid out.

## What it covers

| Region | Regimes |
|---|---|
| **EU** | AI Act (as amended by the 2026 Digital Omnibus: Annex III high-risk from **2 Dec 2027**, Art. 50 transparency from **2 Aug 2026**), GDPR for AI, plus PLD, CRA, DSA, Data Act, copyright TDM and the Platform Work Directive |
| **UK** | UK GDPR as amended by the Data (Use and Access) Act 2025, Equality Act, Online Safety Act, DMCC Act, sector regulators |
| **US** | Federal (FTC, ECOA/FCRA, civil rights, HIPAA, COPPA, TAKE IT DOWN, TCPA, EO 14365 preemption posture) and states: **California** (SB 53, SB 243, SB 942, AB 2013, CCPA ADMT), **Colorado**, **Texas** (TRAIGA), **Illinois**, **New York** (RAISE, NYC LL144), **Utah** and others |
| **APAC** | China (GenAI measures, labelling GB 45438-2025, PIPL), South Korea (AI Basic Act), Japan, Vietnam, Singapore (incl. Agentic AI framework), India, Australia |
| **Americas** | Canada (PIPEDA, Quebec Law 25, Ontario), Brazil (LGPD; PL 2338 pending) |
| **International** | Council of Europe Framework Convention on AI |
| **Frameworks** (opt-in, not law, never affect the verdict) | NIST AI RMF + GenAI Profile, ISO/IEC 42001, OWASP LLM Top 10, **OWASP Agentic Top 10**, Microsoft Responsible AI Standard and Agent Governance Toolkit |

**Full legal text.** The complete official text of 69 instruments is in `laws/`:
- **EU:** AI Act (consolidated with the 2026 Omnibus), GDPR, ePrivacy, PLD, CRA, DSA, Data Act, DSM copyright, NIS2, UCPD, Consumer Rights, Consumer Credit 2, GPSR, Accessibility Act, Platform Work, MDR and three equal-treatment directives.
- **UK:** UK GDPR, DPA 2018, DUAA 2025, PECR, Equality Act, Online Safety Act, DMCC Act, Consumer Rights Act 2015 and Consumer Credit Act 1974.
- **US federal:** FTC Act, FCRA, ECOA and Regulation B, COPPA and the COPPA Rule, TCPA and 47 CFR 64.1200, Title VII, ADEA, ADA, Fair Housing Act, HIPAA rules, ACA §1557 rule and the TAKE IT DOWN Act.
- **US states:**
  - Colorado AI Act (SB 26-189)
  - Texas TRAIGA
  - California: SB 53, SB 243, SB 942, AB 2013, AB 3030, AB 489, the BOT Act, the CCPA and its regulations
  - Utah: AI Policy Act, HB 452
  - New York: RAISE Act, AI companion law, algorithmic pricing law
  - NYC Local Law 144
- **Canada:** PIPEDA, the federal Directive on Automated Decision-Making, the Ontario Employment Standards Act and O. Reg. 476/24.
- **Australia:** Privacy Act, the 2024 Privacy Amendment Act, Australian Consumer Law and the Online Safety Act.
- **International:** Council of Europe AI Convention (as published in the EU Official Journal).

Each text comes from its official publisher. Every article, section, annex and schedule paragraph (8,029 units) is triaged and assessed against the system as a tree, so a review accounts for each one. `laws/README.md` lists what could not be fetched and why. China, Korea, Japan, Vietnam and Brazil have no official English text and stay as summaries.

Run against a **single jurisdiction** (`--jurisdictions eu`), **several** (`--jurisdictions uk,us-ca,us-nyc`), a **region preset** (`eu`, `us`, `apac`, `americas`) or **everything** (`global`). The default is `auto`, which infers jurisdictions from where the system is deployed.

## The registry

Every system has a living record in this repo. The CLI, the app and the coding agent all update it, and `publish` freezes dated snapshots:

```
reviews/
  index.html                       # the registry app (works offline: just open it)
  README.md                        # table of every system, readable on GitHub
  acme-lending-support-agent-example/
    assessment.json                # the living assessment (single source of truth)
    history.jsonl                  # every change: who, what, when
    requests/                      # work queued for the coding agent, with briefs and logs
    evidence/                      # red-team and eval results from outside the code base
    current/                       # the current build (app, workbook, dataset)
    2026-12-04/                    # a published snapshot: what was signed off
```

Commit the folder (`--commit` does it for you) and the whole team can browse it.

## Keeping a review up to date

When a feature closes a gap, the product launches somewhere new, or a red team runs a scan, the review changes with it. The terminal and the app do the same things:

```bash
./aigov gaps acme-support --law eu-ai-act                         # what keeps this law from green
./aigov recheck acme-support --control TRN-01 --paths "src/chat/**"   # a scoped brief for the coding agent
./aigov mark acme-support --control TRN-01 --status met --evidence "code|src/chat/Banner.tsx:12|You are chatting with an AI"
./aigov set acme-support --add-jurisdiction us-co --preview          # impact of a settings change
./aigov attach acme-support ~/redteam/garak.report.jsonl --name "garak scan" --kind red-team
./aigov ask acme-support                                             # questions only the team can answer
```

In the app (`./aigov serve`), **Re-check with agent** on any control, finding, provision or law queues the same scoped re-check. AI-Gov never edits the code under review: the product team makes the change in its own repository, and the agent verifies it and updates the review. Your coding agent picks it up with `./aigov inbox --wait`, or the server starts it directly with `./aigov serve --agent "claude -p"`. **Activity** shows progress, and the review redraws when the agent finishes. **Settings** edits jurisdictions, scope, roles and risk tags, with a live impact preview, and writes them to the repo. **Test runs** maps external red-team and eval results to the controls they test. **Questions** asks the team what is not in the code (owner, open questions, the risk profile, controls to confirm, article decisions) and writes each answer to the review, the same questions `./aigov ask` puts in the terminal.

### After launch

A published review keeps a baseline of the code and the law it covered. Later reviews start from the difference:

```bash
./aigov due                                    # across the registry: reviews due, incident reports owed, obligations starting, code and law changes
./aigov update acme-support                    # changed files and lines, new code, changed law -> only the controls they affect
./aigov update acme-support --queue            # a brief for the coding agent limited to the changed lines
./aigov diff acme-support                      # living record vs the last snapshot
./aigov incident acme-support --new --title "..." --kind personal-data-breach --aware 2026-12-03T09:00
./aigov set acme-support --stage production --review-every 180
```

The agent reads the changed lines and the new code, not the whole code base. After a knowledge-base refresh, `aigov due` flags every system whose law changed. In the app, **Since last review** shows the same plan with a **Re-review the changes** button. **Incidents** works out which reports each law in scope requires, to whom and by when (EU AI Act Art. 73, GDPR and UK GDPR Art. 33/34, CRA, NIS2, California SB 53, New York RAISE, HIPAA). The registry flags systems with work due.

The full flow, including how scoping works, how requests travel from the app to the terminal and how test results are mapped: [`updating-reviews.md`](updating-reviews.md).

## How it works

```
 target (idea / doc / code)
        │
        ▼
 ① Profile ──── aigov start: the scanner finds SDKs, agents, tools, MCP, risky capabilities,
        │        personal data, high-risk domains, existing safeguards and red flags
        ▼
 ② Classify ─── per jurisdiction: prohibited? high-risk? transparency? GPAI? ADM?
        │
        ▼
 ③ Assess ───── 39 testable controls (controls/control-catalog.yaml), with evidence,
        │        recorded in assessment.json (parallel subagents for large reviews)
        ▼
 ④ Compute ──── aigov build: 205 provisions (requirements/provisions.yaml) decide what applies
        │        and when, from the profile; each provision's status comes from its controls
        ▼
 ④b Walk ────── the full text of the laws in scope (laws/), every article triaged:
        │        applies / upcoming / not applicable / reference / needs decision (aigov decide)
        ▼
 ⑤ Publish ──── review app + workbook in reviews/<system>/current/, snapshots in reviews/<system>/<date>/
        │
        ▼
 ⑥ Maintain ─── aigov set / recheck / mark / attach, or the app: settings, agent requests, test runs
                verdict per jurisdiction: CANNOT LAWFULLY OPERATE / LAWFULNESS NOT ESTABLISHED / LAWFUL NOW, ACTION DUE / NO LEGAL BLOCKERS FOUND
```

Many laws ask for the same underlying things: disclose AI, keep humans in control, log decisions, test for bias, minimise data. Assessing each control once and linking it to every provision it satisfies keeps multi-jurisdiction reviews consistent. One gap shows up in every law it affects.

## Skills and subagents

| Name | Type | Purpose |
|---|---|---|
| `/ai-governance-review` | skill | Full pre-production review → review app, workbook, registry entry |
| `/ai-risk-triage` | skill | One-page classification and top obligations for ideas or PRs |
| `/ai-law-refresh` | skill | Maintainer workflow: re-verify laws via web search, update dates and confidence, add jurisdictions |
| `jurisdiction-analyst` | subagent | Analyses one group of jurisdictions in parallel |
| `agent-security-reviewer` | subagent | Tools, approvals, sandboxing, injection, memory: OWASP Agentic and LLM mapped to law |

## Repository layout
```
aigov            CLI: start, status, build, publish, set, mark, attach, gaps, recheck, inbox, update, due, diff, incident, serve, …
jurisdictions/   registry.yaml + one file per regime (status, dates, obligations, checklist)
laws/            full official text of 69 instruments as article trees + triage.yaml per instrument
requirements/    provisions.yaml: every article / annex / section, applicability rules, implementing controls;
                 incident-reporting.yaml: report deadlines and recipients per law
controls/        control-catalog.yaml (39 controls) and agent-controls.md (reference patterns)
frameworks/      NIST AI RMF, ISO 42001, OWASP LLM / Agentic Top 10, Microsoft RAI
playbooks/       review-workflow.md (canonical procedure), intake questionnaire, code evidence guide
templates/       review report, AI system card, impact assessment (DPIA / FRIA / AIA)
schemas/         assessment, system-profile and findings JSON schemas
app/             the review app (HTML, CSS, JS; no dependencies, works offline)
reviews/         the registry: one living record per system, with history, requests, evidence and snapshots
scripts/         aigov.py (CLI), system.py (living records), lifecycle.py (baselines, change plans, incidents, due dates),
                 server.py (local app + write API), ai_inventory.py (scanner),
                 test_import.py (red-team / eval parsers), build_review.py, app_render.py, validate_kb.py
skills/ agents/  Claude Code skills and subagents (.claude/ symlinks to these)
docs/            updating reviews, external resources, extending guide, screenshots
examples/        flawed example agent, its assessment and expected findings, synthetic red-team results
```

## Keeping it current
- CI (`.github/workflows/validate.yml`) validates the knowledge base on every push and runs weekly to flag entries whose `last_verified` is older than 90 days.
- Run `/ai-law-refresh stale` to re-verify and update them.
- Entries flagged `confidence: low` at the moment: **Colorado** (repeal-and-replace and litigation), **New York RAISE Act**, **Vietnam**, **India** (synthetic content labelling rules).

