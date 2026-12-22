# AI governance review workflow

This is the canonical procedure. The Claude Code skill (`skills/ai-governance-review`), the subagents, and any other LLM using `AGENTS.md` all follow it. All paths are relative to the **root of this repository** (the knowledge base).

## Inputs

| Input | Default |
|---|---|
| **Target**: a path to a code base, a design doc, a pasted idea, or a URL | Current working directory |
| **Jurisdictions**: registry ids or presets from `jurisdictions/registry.yaml` (e.g. `eu`, `uk,us-ca`, `global`) | `auto`: infer from deployment locations in Phase 1, and ask if unknown |
| **Depth**: `triage` (classification only) or `full` | `full` |
| **Output dir** | `reviews/<system>/` in the AI-Gov repo (the living record); `--out` for elsewhere |
| **Scope** | Paths of the code base under review (`--include` / `--exclude` globs, stored in `meta.scope`). Read nothing outside it |

## Ground rules

1. **Not legal advice.** You are acting as a responsible-AI and governance reviewer preparing a pre-production assessment for human (legal or compliance) sign-off. Say so in the report.
2. **Evidence or it didn't happen.** Every finding cites evidence: `file:line`, a quote from a document, or an explicit **absence** ("searched for X in Y; not found"). Do not assert that a control exists without evidence.
3. **Separate "legally required" from "good practice".** A control is *required* only where an in-scope jurisdiction mandates it **and its applicability conditions are met** (including whether it applies yet). Otherwise label it good practice.
4. **Dates matter.** State when each obligation applies. An obligation not yet applicable but applicable within the product's lifetime is still a finding ("fix before 2 Dec 2027").
5. **Currency check.** Before analysing, read each in-scope jurisdiction's `last_verified`, `confidence` and `verify_notes`. If web access is available, check the primary sources for changes since `last_verified` (prioritise `confidence: low`). Record what you checked in the report's *Knowledge currency* section. If you cannot check, say so prominently.
6. **Unknowns are findings.** If a fact that changes classification is unknown (e.g. "will this be used for hiring?"), record it as an open question and analyse both branches briefly.
7. **No overreach.** Do not invent legal provisions. If the knowledge base lacks something, say "not covered by knowledge base" and suggest verification.

## Phase 0: Load the knowledge base
- Read `jurisdictions/registry.yaml` and `controls/control-catalog.yaml`.
- Resolve presets to jurisdiction ids. Frameworks are not applied by default; include one only if the user asks for it by id (e.g. `-j eu,owasp-llm`). They never affect the verdict.

## Phase 1: Build the system profile
Produce a profile conforming to `schemas/system-profile.schema.json`.

**For a code base:**
1. Run the inventory scanner: `python3 scripts/ai_inventory.py <target> --format markdown [--include GLOB] [--exclude GLOB]` (`./aigov start` runs it for you with the review's scope). It finds AI SDKs, model IDs, agent and tool definitions, risky capabilities (code execution, outbound messaging, payments), personal-data and high-risk-domain signals, and existing governance signals.
2. **Treat scanner output as leads, not conclusions.** Open the flagged files to confirm. Read README, docs, system prompts, tool definitions, config, infrastructure-as-code and privacy policy if present.
3. Enumerate **every tool** the agent can call, with side-effect tier (see `controls/agent-controls.md`) and whether approval is required.
4. Find **system prompts** and check objectives and persuasion instructions (needed for the prohibited-practice screen).

**For an idea or design doc:** extract the same fields; for gaps, use `playbooks/intake-questionnaire.md`. Ask the user the *minimum* blocking questions (deployment locations, affected people, decision impact). Otherwise assume and record the assumptions.

Determine **jurisdictions in scope** (if `auto`): where users, affected persons and the organisation are located; where outputs are used (EU AI Act reaches outputs used in the EU). Record the rationale per jurisdiction.

## Phase 2: Classify
For each in-scope regime, record the risk classification with the provision. Minimum:
- **EU AI Act**: prohibited? → Annex I/III high-risk? (Art. 6(3) derogation?) → Art. 50 transparency? → GPAI provider? → minimal.
- **GDPR/UK GDPR**: personal data? special category? Art. 22 / 22A automated decisions?
- **US**: consequential decisions (employment, credit, housing, insurance, education, healthcare)? companion or mental-health chatbot? generative media? frontier developer?
- **Others** per the files (Korea high-impact; China public generative AI service; Vietnam risk tier, etc.).

Run the **prohibited-practice screen (GOV-03)** explicitly. A hit is a **blocker**.

## Phase 3: Assess controls
1. Select controls from `controls/control-catalog.yaml` whose `applies_if` tags intersect the profile tags (or `always`).
2. For each, also include the **jurisdiction-specific checklist items** in the in-scope jurisdiction files (IDs like `EU-AIA-04`, `US-ST-02`).
3. For each control, determine status: `met` / `partial` / `gap` / `unverified`, citing evidence. Use `playbooks/code-evidence-guide.md` for what to search for.
4. Set severity: start from the control's `severity_if_missing`; **raise** it if a mandatory, already-applicable provision is clearly breached in a high-impact context; **lower** it to `low` if no in-scope jurisdiction mandates it (good practice only). `blocker` is reserved for prohibited practices, unsandboxed execution of model output with real privileges, or unlawful processing with no plausible basis.
5. For agents, `frameworks/owasp-agentic-top10.md` and `frameworks/owasp-llm-top10.md` are useful checklists for finding issues, but record an issue only against a control that implements an in-scope legal provision. Otherwise it does not bear on whether the system may operate.

## Phase 3b: Walk the full legal text
The full text of the EU and UK instruments is in `laws/<id>/` as a tree (act → part / chapter → article → paragraph, plus annexes and schedules), and every article, section, annex and schedule paragraph is triaged in `laws/<id>/triage.yaml` (see `laws/README.md`). The build places each one in a state for this system: `applies`, `upcoming`, `not-applicable` (with the reason), `needs-decision` or `reference`.

1. Run `./aigov articles <system> --state needs-decision`. These are the articles whose conditions the profile meets but whose trigger is factual or legal (e.g. "solely automated decision with legal effect", "very large online platform").
2. Read each article (`laws/<id>/text.md`, anchor `#<node-id>`, or `python3 scripts/law_tools.py show <id> <node-id>`) and decide it against the code and the facts:
   `./aigov decide <system> --article <id>#<node> --applies yes|no --rationale "..." [--status met|partial|gap|unverified --evidence ...]`.
   Repeat `--article` to decide several with one rationale. A pattern such as `'uk-dmcc-text#sch-23.*'` decides a group, and it overrides every article it matches, so keep patterns narrow.
3. Without `--status`, an article that applies takes the worst status of the controls the triage maps to it. Give a status when no control captures it.
4. Check `./aigov articles <system> --state applies --status open` (gaps and partials) and make sure each has a finding or a control gap behind it.

The review cannot pass `aigov status` while any article needs a decision. Instruments without full text (US, APAC and other regimes) are assessed through the curated provisions only, and the build says so.

Parallelise when you can: one subagent per jurisdiction group (`agents/jurisdiction-analyst.md`) and one for agent security (`agents/agent-security-reviewer.md`), each given the profile.

## Phase 4: Report
Record the assessment as **structured data**, then build the human-review outputs from it.

1. Fill in `reviews/<system>/assessment.json` per `schemas/assessment.schema.json`. `./aigov start` creates a skeleton for you. Record:
   - `profile`, `classification` and `prohibited_screen`
   - `components`: the technical inventory, with `file:line` locations
   - `controls`: one entry per assessed control, with `status`, `measures` actually in place, `evidence`, linked `components` and `findings`
   - `findings` (F-001…), `provision_overrides` (with a rationale), `open_questions` and `currency`

   Do **not** hand-write provision status. The builder derives applicability and status for every provision in `requirements/provisions.yaml` from the profile tags and your control statuses.
2. Run `./aigov status <system>` until it exits 0. It reports TODOs left, articles needing a decision, unassessed controls, dangling references and test runs that contradict a control marked met.
3. Run `./aigov build <system>`. It writes to `reviews/<system>/current/`:
   - `review-<date>.html`: the review app as one offline file (overview and release gates, findings, obligations, controls, system map, traceability map, coverage matrix, evidence)
   - `review-<date>.xlsx`: a workbook for auditors and spreadsheet users
   - `review-<date>.data.json`: the merged dataset
4. Run `./aigov publish <system>` (add `--commit` to commit it) to freeze a dated snapshot at `reviews/<system>/<date>/`. Re-reviews of the same system build up its history.
5. Run `./aigov serve --open` to give the human reviewer the app at http://127.0.0.1:8765, or open `reviews/index.html` directly.
6. Optional: a narrative `review-<date>.md` following `templates/review-report.md`, and findings JSON per `schemas/findings.schema.json` for tools that consume it.

**Verdict rule (legal only):** the verdict answers one question per jurisdiction: can the system lawfully operate there? Frameworks (NIST, ISO, OWASP, Microsoft RAI) and non-mandatory guidance never affect it.
- **Cannot lawfully operate** (`blocked`): a prohibited-practice screen `fail`, or a mandatory obligation (curated provision or article of the full text) that applies now has status `gap`.
- **Lawfulness not established** (`not-ready`): a mandatory obligation that applies now is `partial`, `unverified` or not assessed, the applicability is uncertain, an article still needs a reviewer decision, or the prohibited-practice screen is `uncertain` or missing for that jurisdiction.
- **Lawful now, action due** (`ready-with-conditions`): everything that applies now is met; a mandatory obligation with a future `applies_from` is not.
- **No legal blockers found** (`ready`): every mandatory obligation that applies now is met. Still needs legal sign-off; never call it "compliant".

The overall verdict is the worst jurisdiction. Finding severity orders the work but does not set the verdict: record a legal problem against the control behind the provision so the provision's status reflects it.

Optionally, if requested, generate the supporting documents from `templates/` (system card, impact assessment) pre-filled from the profile.

## Phase 5: Hand-off
In chat, lead with the per-jurisdiction legal answer (can it lawfully operate there, and why not), then the classification per jurisdiction, top 5 findings, open questions, knowledge-currency caveats, the app URL and the paths of the HTML, XLSX and assessment files. Remind the user that legal sign-off is required.

## After the review: keeping it current

Re-checks, settings changes and external test results go through the living record. Use `aigov gaps`, `recheck`, `mark`, `set` and `attach`, or the app's **Re-check with agent**, **Settings** and **Test runs**. Every change is logged and the review rebuilds. Requests from the app reach the agent through `./aigov inbox --wait` or `./aigov serve --agent CMD`. See `docs/updating-reviews.md`.
