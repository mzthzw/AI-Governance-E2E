# Changelog

## 2026-12-04: after launch, re-review only what changed (v0.8.0)
- **Review baselines.** `publish` writes `reviews/<system>/baseline.json`, which records what the review covered:
  - **Code:** the git commit and the hashes of uncommitted files, or for a plain folder, a hash of every file and line in scope.
  - **Knowledge base:** a fingerprint of every provision, control, regime entry, incident rule and article of the full legal text the review used.

  Snapshots keep a copy. The baseline advances when an update request is finished. `meta.commit` and `meta.review_date` are now set at publish. A second publish on the same day gets its own folder (`2026-12-04-2`) instead of overwriting the first.
- **`aigov update <system>`** plans a re-review from the difference.
  - **Code:** changed files and line ranges. Only controls whose cited lines or components changed are queued. Controls elsewhere in a changed file are listed separately. Changed lines that no evidence points at are listed as new code.
  - **Scanner:** runs on the changed lines only and reports new risk tags, red flags and the controls they suggest.
  - **Law:** provisions whose text, applicability (for this system's tags and roles) or controls changed; changed articles of the full text and articles needing a decision; regime status changes; obligations that started to apply since the last review.

  `--queue` / `--take` send it to the coding agent as an `update` request. Its brief opens with "What changed since the last review" and limits reading to the changed files.
- **`publish` refuses** when code in scope changed since the baseline and was not re-reviewed (`--force` to override).
- **`aigov due [system]`** lists what is due across the registry or for one system: overdue or upcoming periodic reviews, incident reports with deadlines, obligations starting within the window, open high-severity findings, stale test runs, knowledge-base and code changes since the last review, open requests and unpublished changes. `--strict` exits 1 when anything is overdue.
- **`aigov diff <system> [FROM] [TO]`** compares builds: the living record against the latest snapshot, or two snapshots (verdict, per-jurisdiction outcome, classification, controls, findings, provisions).
- **Lifecycle.** `aigov set --stage --launched --review-every --next-review` records the stage and the review cycle (`meta.lifecycle`; default every 365 days from the last snapshot). `--target` repoints a review whose code base moved.
- **Incidents.**
  - **Logging:** `aigov incident` records post-launch incidents in a new `incidents` list in the assessment, with kind, severity, flags, the controls and components involved, reports and notes.
  - **Reporting rules:** a new `requirements/incident-reporting.yaml` covers EU AI Act Art. 73 and 55, GDPR and UK GDPR Art. 33 and 34, the Cyber Resilience Act Art. 14, NIS2 Art. 23, California SB 53, the New York RAISE Act and HIPAA. For each incident AI-Gov works out which reports bind this system, to whom and by when, counted from when the organisation became aware. Flags such as death, widespread infringement and imminent risk add the shorter stages. CRA, NIS2, SB 53 and RAISE are marked `verify`.
  - **Closing:** an incident cannot be closed while reports are unrecorded.
  - **Not covered:** Colorado, sector regimes and US state breach statutes.
- **App.**
  - New **Since last review** page: what is due, the review cycle, code, law and date changes, and the diff against the last snapshot. Its **Re-review the changes** button queues the update for the agent.
  - New **Incidents** page: log an incident, record reports, close it, and re-check the controls involved.
  - Overview: a "Since the last review" block.
  - Settings: a **Lifecycle** section.
  - Registry cards: badges for items due, code changes and incident reports.
  - Working builds are evaluated as of today, so obligations that start after the review date show as they apply now.
- **Server:** `GET|POST /api/systems/<s>/update`, `POST /api/systems/<s>/incidents[/<id>]`, both token-protected.
- **Schema:** `meta.lifecycle` and `incidents`. **validate_kb** checks every incident rule: regime, basis provisions and articles, kinds, flags and stages.
- **CI** runs the after-launch flow on a throwaway copy (publish, change the target, update, queue, done, incident, due, diff) and prints `aigov due` for the registry.

## 2026-12-04: questions for the team (v0.7.0)
- **`aigov ask`** asks a person what the review cannot get from the code and writes each answer to the record: the owner, unanswered open questions, unknown facts, risk-profile tags that change which laws apply, controls the agent could not verify, and articles that need a decision. Interactive by default (skip, skip a group, "No" to the rest of a group); `--list`/`--json` to see them; `--id --choice --answer` for one answer from a script or an agent.
- **Questions page in the app** (Manage, with a count; linked from the overview). Served by `aigov serve`, answers are saved through a new `POST /api/systems/<s>/answers` (token-protected, like every write) and the review rebuilds in the background; read-only copies show the exact `aigov ask` command for each answer.
- **Question bank** `playbooks/questions.yaml`: one plain-language question per profile tag, asked only when relevant (e.g. `recruitment` only for `employment` systems, `hipaa-covered` only with US jurisdictions in scope).
- **Answers are kept** in a new `answers` list in the assessment (schema updated), so nothing is asked twice; open questions also store `answer`, `answered_by` and `answered_at`, shown on the overview. A "Yes" that adds a tag queues the newly relevant controls for the agent, like `aigov set`. Control answers are recorded as `interview` evidence; article answers become `aigov decide` decisions with the answer as the rationale.
- The built dataset includes `questions` and `answers`; CI covers `aigov ask` and the token check on the new endpoint.

## 2026-12-04: profile tags for statute triggers (v0.6.1)
- **New profile tags** (`docs/profile-tags.md`): consumer-reporting-agency, uses-consumer-reports, furnishes-credit-data, telephone-outreach, recruitment, employee-monitoring, hipaa-covered, federal-financial-assistance, federal-institution, age-restricted-social-media.
- **The triage of 23 instruments uses them** in place of reviewer decisions where the tag decides applicability (FCRA, TCPA, PECR, CCA, AU Privacy Act Part IIIA, AU OSA Part 4A, DADM, HIPAA, ACA §1557, hiring rules). Reviewer decisions across all instruments fell from 1,057 to 971. Factual thresholds (employer size, autodialer use, nationwide CRA) remain reviewer decisions.
- **The scanner suggests the new tags** from code signals: telephony SDKs, credit bureau calls, recruiting and monitoring terms. The intake questionnaire asks about them.
- **Example:** tagged `uses-consumer-reports` (it declines applications partly on credit-bureau data).

## 2026-12-04: full legal text for the US, Canada, Australia and the CoE Convention (v0.6.0)
- **41 more instruments** imported from official publishers and triaged unit by unit, making 69 instruments and 8,029 units in total (all triaged):
  - **US federal (15):** FTC Act 41–58, FCRA, ECOA, Regulation B, COPPA and the COPPA Rule, TCPA and 47 CFR 64.1200, Title VII, ADEA, ADA I/III, Fair Housing Act, HIPAA (45 CFR 164), ACA §1557 rule (45 CFR 92) and the TAKE IT DOWN Act. Sources: OLRC release point 119-149, eCFR and govinfo.
  - **US states (17):**
    - Colorado SB 26-189;
    - Texas HB 149;
    - California: SB 53, SB 243, SB 942 (as amended by SB 1000), AB 2013, AB 3030, AB 489, the BOT Act, the CCPA and its regulations (effective 1 Jan 2026), from the Legislative Counsel's pubinfo archive and cppa.ca.gov;
    - Utah 13-72, 13-72a, 13-77;
    - New York GBL Art. 44-B, 47, 48 and § 349-a;
    - NYC Local Law 144.
  - **Canada (4):** PIPEDA, Directive on Automated Decision-Making, Ontario ESA 2000, O. Reg. 476/24.
  - **Australia (4):** Privacy Act 1988 (Compilation 104), the Privacy and Other Legislation Amendment Act 2024, Australian Consumer Law, Online Safety Act 2021.
  - **CoE Framework Convention on AI**, as published in OJ L 2026/1081.
- **Sources are pluggable:** `scripts/law_sources/<publisher>.py`, one manifest fragment per region in `laws/manifest.d/`.
  - Texts behind bot challenges, API keys or broken TLS are not fetched. They are listed in `laws/README.md`: India, Singapore, Quebec, Illinois, the NYC DCWP rules, and the California Civil Rights Council ADS rules.
  - The India parser is ready for when MeitY serves the importer.
- **KB corrections found while importing:**
  - The SB 942 summary no longer has a 1M-user threshold (removed by SB 1000).
  - The Utah AI Policy Act citation is now Utah Code 13-77 (it was 13-75).
- **App:**
  - Units without a heading (US code sections) show the first words of their text.
  - Paragraph references no longer double the brackets.
- **Caveats:** the triage is AI-assisted and needs legal review. Uncertain dates are recorded in `note` fields. Examples:
  - TAKE IT DOWN sec. 3 from 19 May 2026;
  - Reg B small-business data from 2028;
  - a HIPAA amending rule effective 19 Jan 2027 (re-import after it);
  - Utah sunsets on 1 Jul 2027;
  - New York Art. 47 and § 349-a commencement;
  - Australian Online Safety Act amendments that commenced 3 Dec 2026 but are not yet compiled;
  - Colorado's 1 Jan 2027 date, not checked for litigation stays.

## 2026-12-04: full legal text of EU and UK law, every article triaged (v0.5.0)
- **`laws/`** holds the full official text of 28 instruments as trees (act → part / chapter → article → paragraph, plus annexes and schedules):
  - 19 EU instruments from the EU Publications Office (latest consolidated version, otherwise the OJ text; reuse under Decision 2011/833/EU). The AI Act is consolidated to 2026-07-27, including the Digital Omnibus (Reg. (EU) 2026/1744).
  - 9 UK instruments from legislation.gov.uk (revised text, Open Government Licence v3). For each UK instrument, the amendments the publisher has not yet applied are listed in `unapplied-effects.json`.
  - Each instrument has `tree.json`, `text.md` (anchors per node), `text.js` (for the app) and `source.json` (URL, version, sha256).
- **Every article is triaged:** all 5,806 articles, sections, annexes and schedule paragraphs are covered by `laws/<id>/triage.yaml`.
  - The triage gives each one a kind (obligation, prohibition, classification, right, or one of the non-assessed kinds: definitions, scope, authorities, enforcement, amending, final, reference).
  - It also records profile tag and role conditions, `applies_from` / `until` dates, the controls and curated provisions it maps to, and `decide: reviewer` where the trigger is a fact. The format is in `laws/README.md`.
- **Each review walks the tree.** Every unit ends up in one state: applies, upcoming, not-applicable (with the reason), needs-decision or reference.
  - Status comes from a reviewer decision, else the mapped controls, else the curated provisions.
  - The legal verdict now counts applicable articles as well as curated provisions. Provisions already covered by an article are not counted twice.
  - `aigov status` fails while any article needs a decision.
- **New commands:**
  - `aigov articles` lists articles by state, status or law.
  - `aigov decide` records whether an article binds the system, with a rationale and an optional status and evidence. Patterns are allowed.
  - Schema: `article_decisions[]`.
- **New scripts:**
  - `scripts/law_import.py` (re)imports texts listed in `laws/manifest.yaml`.
  - `scripts/law_tools.py` provides `outline`, `show`, `check`, `stats` and `jsgen`.
  - `validate_kb.py` now fails on untriaged units or rules that point at missing nodes, tags, roles, controls or provisions.
- **New profile tags:** online-platform, intermediary-service, user-to-user-service, search-service, connected-product, digital-product, medical-device, device-access, direct-marketing, platform-work, essential-entity, eaa-service, financial-services.
- **App:** a new **Law text** page shows instruments by regime, articles grouped by chapter with state and status, filters, CSV export, and an article page with the official text (loaded on demand), the reason, the decision, the command to change it, the mapped controls and the provisions. The Overview links each jurisdiction's legal answer to its articles.
- **Example:** the example review records reviewer decisions for its articles.
- **Not covered:** China, Korea, Japan, Vietnam and Brazil have no official English text and stay as summaries. US and other regimes still use curated provisions only.
- **Caveats:** the triage was prepared with AI assistance and needs legal review. Commencement dates noted as unverified in `note` fields (several OSA, DMCC subscription-contract, DUAA and AI Act Art. 43–49 dates) must be checked against commencement instruments.

## 2026-12-04: legal-only verdict per jurisdiction (v0.4.0)
- The verdict now answers one question: can the system lawfully operate in each jurisdiction in scope? It is computed from binding, mandatory provisions and the prohibited-practice screen only. Levels: **Cannot lawfully operate** (prohibited practice, or an obligation in force now is a `gap`), **Lawfulness not established** (in force but `partial`, unverified or unassessed; screen uncertain or missing), **Lawful now, action due** (only obligations not yet in force are open), **No legal blockers found**. The overall verdict is the worst jurisdiction. The verdict keys (`blocked`, `not-ready`, `ready-with-conditions`, `ready`) are unchanged.
- Finding severity no longer sets the verdict; it only orders the work.
- The build writes `meta.legal`: one entry per jurisdiction (EU instruments grouped as one) with the verdict, the reasons, the blocking and unconfirmed provisions and upcoming due dates. `aigov build`, the workbook summary and a new "Can it lawfully operate?" section on the app's Overview show it.
- Frameworks (NIST AI RMF, ISO 42001, OWASP LLM / Agentic, Microsoft RAI) are no longer applied by default (`presets.baseline` is empty). List one by id in `-j` to show it; it never affects the verdict. The `frameworks` preset includes all five.

## 2026-12-04: living review records, agent requests, scoping, external test runs (v0.3.0)
- Each system now has a living record in `reviews/<system>/`. It holds `assessment.json` as the single source of truth, `history.jsonl` (who changed what), `requests/`, `evidence/`, `current/` (the current build) and dated snapshots from `publish`. Writes are atomic and locked. The app detects concurrent edits.
- `aigov start` creates the record in `reviews/<slug>/` and accepts `--include` and `--exclude`. The scanner (`ai_inventory.py --include/--exclude`) and every agent brief respect the review's scope.
- New commands:
  - `aigov set`: jurisdictions, tags, roles, scope, owner and applicability overrides, with `--preview` of the impact.
  - `aigov mark`: control and finding outcomes. `met` and `partial` need new positive evidence.
  - `aigov attach`: external red-team and eval results.
  - `aigov gaps`: what keeps a system or one law from green.
  - `aigov recheck`: a scoped brief for the coding agent.
  - `aigov inbox`: the request queue; `--wait`, `--take`, `--done`, `--fail`.
  - `aigov systems`: lists the systems in the registry.
- The local server (`scripts/server.py`) has a write API restricted to localhost and guarded by a page token. `aigov serve --agent CMD` runs your coding agent on each request from the app. `--commit` commits every change.
- New pages in the app:
  - **Settings**: jurisdictions by region, code scope, roles, risk profile and owner, with a live impact preview.
  - **Activity**: agent requests with live status, briefs and logs, plus the change history.
  - **Test runs**: results by category, mapped to controls.
- New actions in the app: **Re-check with agent** on controls, findings, provisions and laws; finding decisions saved to the repo, with an optional agent verification; provision applicability overrides. Snapshots open read-only. Opened from a file, the app shows the equivalent terminal command for each action.
- `scripts/test_import.py` parses garak, promptfoo, JUnit, CSV and JSON results and maps categories to controls. A control marked met while a linked test failed is flagged everywhere.
- Schema: `meta.owner`, `meta.scope`, `findings[].resolution`, `test_runs[]`.
- The example is now a living record with two synthetic red-team runs (`examples/redteam-results/`).
- New guide: `docs/updating-reviews.md`.
- The code base under review is read-only. Requests are re-checks only, and briefs, agent prompts, AGENTS.md, CLAUDE.md, the skill and the subagents all say so. AI-Gov fingerprints the target (git HEAD and status, or file sizes and modification times) when a request starts. It fails the request if the target changed by the time it closes. `start --out` and `build --out` refuse paths inside the target.

## 2026-12-04: review app, registry and agent entry point (v0.2.0)
- `requirements/provisions.yaml`: 205 provisions across all regimes, each with applicability rules (`applies_if`, `requires`, `roles`, `applies_from`) and implementing controls. It replaces the `maps_to` crosswalk in the control catalog.
- `schemas/assessment.schema.json`: the reviewer's structured output. `aigov build` merges it with the knowledge base and computes the applicability and status of every provision.
- The review app (`app/`): navigable records for findings, obligations, controls and components; a system map; a traceability map with lineage tracing; a coverage matrix; an evidence register; search; light and dark themes; exports. Offline single file or `aigov serve`.
- The registry: `aigov publish` files each review in `reviews/<system>/<date>/`; `reviews/index.html` browses them all.
- `./aigov` CLI (start, status, build, publish, registry, serve, demo, scan, jurisdictions, validate) and a "Start here" section in AGENTS.md, so a coding agent pointed at the repo can run a review end to end.
- Components can declare `connects_to` so the system map is drawn exactly.

## 2026-12-04: initial knowledge base (v0.1.0)
- 22 jurisdiction entries (EU, UK, US federal + 7 states/cities, China, South Korea, Japan, Vietnam, Singapore, India, Australia, Canada, Brazil, CoE Convention) and 5 baseline frameworks.
- EU AI Act entry reflects the Digital Omnibus on AI (Annex III high-risk → 2 Dec 2027; Annex I → 2 Aug 2028; Art. 50 unchanged from 2 Aug 2026). Confidence medium pending a consolidated-text check.
- Colorado reflects the reported SB 26-189 repeal-and-replace (effective 1 Jan 2027) and litigation stay. Confidence low.
- 39-control crosswalk, review workflow, scanner, Claude Code skills and subagents, example agent.
