# AGENTS.md: instructions for any LLM or coding agent

This repository is an **AI governance knowledge base and review procedure**. It lets an LLM act as a Responsible AI / AI Governance team that reviews an AI idea, design, application or code base against AI legislation in one or many jurisdictions **before production**.

If you are Claude Code, prefer the packaged skills (`/ai-governance-review`, `/ai-risk-triage`, `/ai-law-refresh`). They follow the same procedure. Other agents (Codex, Cursor, Copilot, Gemini CLI, etc.) should follow this file.

## Start here: a user has pointed you at this repo

If the user asks for an AI governance review (or just says "review my app with AI-Gov"), run the process end to end. The commands work from any directory; `./aigov` is at the repo root.

1. **Ask only what you cannot infer**: the target (a path, repo or idea) and where it will be offered (jurisdictions: ids or presets from `./aigov jurisdictions`, e.g. `eu,uk`, `us`, `global`).
2. **Start the record**: `./aigov start <target> -j <jurisdictions> [--include GLOB] [--exclude GLOB]`. This scans the code (only the scoped paths) and creates `reviews/<system>/` in this repo with `assessment.json` (a pre-filled skeleton) and `NEXT_STEPS.md`. Use `--include` when the user names part of a code base.
3. **Do the review**: follow `NEXT_STEPS.md` and `playbooks/review-workflow.md`. Read the code, confirm the scanner's leads and replace every `TODO` in `assessment.json`: profile, components (with `connects_to`), classification, prohibited-practice screen, every control's status with evidence, and findings. Then decide every article of the full legal text that needs a reviewer: `./aigov articles <system> --state needs-decision`, then `./aigov decide <system> --article ID --applies yes|no --rationale ...`.
4. **Check**: `./aigov status <system>` until it exits 0.
5. **Build**: `./aigov build <system>`. This writes the review app (HTML), the workbook (XLSX) and the dataset to `reviews/<system>/current/`.
6. **Freeze a snapshot**: `./aigov publish <system> --commit`. This stores a dated, read-only snapshot in `reviews/<system>/<date>/`, so the registry keeps every system's history. Push only if the user asks.
7. **Show it**: `./aigov serve --open` (http://127.0.0.1:8765) or open `reviews/index.html`. Then tell the user, for each jurisdiction, whether the system can lawfully operate there and why (the `legal` block in the build output), the classification per jurisdiction, top findings, the app URL and the file paths, and remind them it needs legal sign-off.
8. **Ask what the code cannot tell you**: `./aigov ask <system> --list`. Put the questions to the user (or point them to `./aigov ask <system>` or the app's **Questions** page) and record their answers; never invent them.

## When asked to update a review, or a request arrives from the app

Reviews are living records. Change them with the CLI, never by hand-editing `assessment.json` while the app is open. Every command logs to `reviews/<system>/history.jsonl`. The full flow is in `docs/updating-reviews.md`.

- **Requests from the app.** These are always re-checks: read the code, record the result. Run `./aigov inbox --wait`, or `./aigov inbox` to list them and `./aigov inbox --take <id>` to take one. Each prints a brief: the scope, the controls, the provisions they block, current evidence, linked tests and the exact commands. Read **only** the code in the brief's scope. If you must go outside it, stop and say why. Finish with `./aigov inbox --done <id> --note "result"`, or `--fail <id>` if you cannot do it.
- **"We added X, re-check law Y".** Run `./aigov gaps <system> --law <regime>`, then `./aigov recheck <system> --control <ids> --paths <glob>` and follow the brief it prints.
- **Questions for the team.** `./aigov ask <system> --list` lists what only people can answer: owner, open questions, unknown facts, risk-profile tags, controls the code cannot show, article decisions. Put them to the user and record each answer with `./aigov ask <system> --id ID [--choice C] --answer "..."`, or point them to `./aigov ask <system>` or the app's **Questions** page. Never answer them yourself or guess.
- **Article decisions.** `./aigov articles <system> --state needs-decision` lists the articles of the full legal text a reviewer must decide; record each with `./aigov decide <system> --article ID --applies yes|no --rationale ...` (`--clear` removes a decision).
- **Record results.** Use `./aigov mark <system> --control ID --status met|partial|gap|unverified --summary ... --measure ... --evidence "code|path:LINE|quote"`. `met` and `partial` need new positive evidence in the same command. For findings: `./aigov mark <system> --finding F-001 --status fixed --note ...`.
- **Settings.** Use `./aigov set <system> --add-jurisdiction X --remove-jurisdiction Y --include GLOB --tag T --role R --override PROVISION=not-applicable:"why"`. Run `--preview` first and tell the user the impact.
- **External red-team or eval results.** Use `./aigov attach <system> FILE|URL --name N --kind red-team [--controls ...] [--link]`. Then use the run as evidence (`--test T-001`) and reconcile any `CHECK` warnings.
- **After launch: "re-review it", "what changed", "it's been six months".** Never re-read the whole code base. Run `./aigov update <system>` to see the changed files and lines, the new code, the law changes and the controls they affect. Then run `./aigov update <system> --take` and follow the brief: read only the changed lines and the new code it lists, record with `mark` and `decide`, and finish with `inbox --done`, which moves the baseline. Then `./aigov diff <system>` and `./aigov publish <system> --commit`. `./aigov due` lists what is due across the registry.
- **Incidents.** `./aigov incident <system> --new --title ... --kind ... --aware DATE-TIME` lists the reports each in-scope law requires and their deadlines. Record them with `--reported RULE:STAGE --on DATE --ref ...` or `--not-required RULE:STAGE --note why`. Never record a report the user has not confirmed was sent.
- **Lifecycle.** `./aigov set <system> --stage production --launched DATE --review-every DAYS`.
- Set `AIGOV_ACTOR` to identify yourself in the history, for example `AIGOV_ACTOR=agent:codex`.

## When asked to review an AI system

1. Follow **`playbooks/review-workflow.md`** step by step. It is the canonical procedure.
2. Determine jurisdictions with **`jurisdictions/registry.yaml`** (ids and presets such as `eu`, `uk`, `us`, `apac`, `americas`, `global`).
3. For code, start with `python3 scripts/ai_inventory.py <target>` and confirm its leads by reading code.
4. Assess controls from **`controls/control-catalog.yaml`** plus each in-scope jurisdiction file's checklist.
5. Record the result in `assessment.json` per `schemas/assessment.schema.json`, then `aigov build` and `aigov publish`. A narrative report per `templates/review-report.md` is optional.

## Rules you must follow
- **Never edit the code base under review.** Read it; write only inside this repository (`reviews/<system>/`). Do not create, modify, delete, format or commit files in the target, even to "fix" a finding. Fixes belong to the target's own team. Record the gap and a concrete recommendation instead. AI-Gov fails any request during which the target changed.
- **Not legal advice.** Prepare analysis for human legal or compliance sign-off, and say so.
- **Evidence for every finding**: `file:line`, a document quote, or an explicit absence statement with search scope.
- **Required vs good practice**: only call something legally required if an in-scope law mandates it, its conditions are met, and you state when it applies.
- **Knowledge currency**: check `last_verified`, `confidence` and `verify_notes`. AI law changes monthly. If you have web access, verify low and medium confidence items against primary sources. Always report what was and was not verified.
- **Never invent legal provisions.** If something is not covered, say so.
- **Never declare a system "compliant".**
- **The verdict is legal only.** It answers "can this lawfully operate in each jurisdiction?" from binding, mandatory provisions and the prohibited-practice screen. Frameworks (NIST, ISO, OWASP, Microsoft RAI) are off by default and never affect it.

## Repository map
| Path | Contents |
|---|---|
| `jurisdictions/` | Per-jurisdiction law knowledge (front matter: status, dates, confidence, sources) |
| `frameworks/` | NIST AI RMF, ISO 42001, OWASP LLM and Agentic Top 10, Microsoft RAI (opt-in reference only; not law, no effect on the verdict) |
| `laws/` | The **full official text** of EU, UK, US federal and state, Canadian, Australian and CoE instruments as trees (`tree.json`, `text.md`) and the triage of every article (`triage.yaml`). See `laws/README.md` |
| `requirements/` | `provisions.yaml`: every article, annex and section, with applicability rules and the controls that implement it |
| `controls/` | Unified control catalog and agent control patterns |
| `playbooks/` | Review workflow, intake questionnaire, code evidence guide |
| `templates/` | Review report, system card, impact assessment (DPIA/FRIA/AIA) |
| `schemas/` | JSON schemas for the assessment, system profile and findings |
| `scripts/` | `aigov.py` (CLI behind `./aigov`), `system.py` (living records), `server.py` (local app and write API), `ai_inventory.py` (scanner), `test_import.py` (red-team and eval parsers), `build_review.py`, `validate_kb.py` |
| `app/` | The review app (HTML/CSS/JS, no dependencies) used for every review and the registry |
| `reviews/` | The registry: a living record per system (assessment, history, requests, evidence, current build, snapshots); `index.html` to browse them |
| `skills/`, `agents/` | Claude Code skills and subagents (also a Claude Code plugin) |
| `examples/` | A deliberately flawed agent plus expected findings |

## When asked to update the knowledge base
Follow `skills/ai-law-refresh/SKILL.md` and `docs/extending.md`. To refresh or add a full legal text, edit `laws/manifest.yaml`, run `python3 scripts/law_import.py <id>`, triage it (`python3 scripts/law_tools.py outline <id> --units`, then `laws/<id>/triage.yaml`) and run `python3 scripts/law_tools.py check <id>`. Run `python3 scripts/validate_kb.py` before committing.
