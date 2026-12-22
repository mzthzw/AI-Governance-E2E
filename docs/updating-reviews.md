# Keeping a review up to date

> **AI-Gov never edits the code it reviews.** Everything in this guide reads the target code base and writes only to this repository (`reviews/<system>/`). Fixes are made by the target's own team, in its own repository. AI-Gov then re-checks them and records the result. A request fails if the target's files change while the agent works on it.

A review is not a one-off report. Code changes, a team adds a feature for one law, the product launches in a new country, a red team runs a new scan. This guide explains how those changes reach the review from the terminal, from the local app and from the coding agent, and how they stay consistent.

## One living record per system

Every system has one record in this repository. The CLI, the app and the agent all read and write it.

```
reviews/<system>/
  assessment.json      the living assessment: the single source of truth
  history.jsonl        append-only log: who changed what, when, and why
  requests/            work for the coding agent: R-*.json (state), R-*.md (brief), R-*.log (agent output)
  evidence/            artefacts from outside the code base (red-team and eval results), with SHA-256 hashes
  inventory.md|json    the last scanner output, for the review's scope
  baseline.json        what the last review covered: code state and knowledge-base fingerprint (see "After launch")
  current/             build of the living assessment (review.html, .xlsx, .data.json)
  2026-12-04/          published snapshots: frozen copies of what was signed off
```

- `assessment.json` changes whenever someone changes the review. Each write is atomic, takes a file lock and adds a line to `history.jsonl`. The actor is the person at the terminal (set `AIGOV_ACTOR=yourname`), `app`, or `agent:<request id>`.
- `current/` is rebuilt after every change, so the app always shows the latest state.
- `./aigov publish <system>` freezes a dated snapshot. Snapshots never change and the app shows them read-only. The registry marks a system "Unpublished changes" when the living record has moved on since its last snapshot.
- The app detects concurrent edits. If the agent changes the record while you have the settings page open, saving returns a conflict instead of overwriting.

`./aigov start <target>` creates the record in `reviews/<slug>/`. A review kept elsewhere (for example an older `<target>/ai-governance/` workspace) is adopted into the registry the first time you run `publish` or `recheck` on it.

## After launch: re-review only what changed

A published review records a **baseline** (`reviews/<system>/baseline.json`) of what it covered:

- **the code**: the git commit plus hashes of uncommitted files, or for a plain folder, a hash of every file and line in scope;
- **the knowledge base**: the commit, plus hashes of every provision, control, regime entry, incident rule and article of the full legal text the review used.

`publish` writes it. Finishing an update request (below) moves it forward. Later re-reviews then work from the difference and never re-read the whole code base.

**1. See what is due**, for one system or the whole registry:

```bash
./aigov due                      # every system: overdue reviews, incident reports, obligations starting soon, code and law changes
./aigov due acme-support --within 30
./aigov due --strict             # exit 1 when anything is overdue (for a scheduled CI job)
```

**2. See what changed and what it affects:**

```bash
./aigov update acme-support      # the plan; nothing is written
```

- **Code.** Lists the changed files and line ranges. A control is queued only when lines its evidence cites changed, or when a component it relies on changed. Controls that cite elsewhere in a changed file are listed as "same file" and are not queued. **New code** lists changed lines that no evidence or component points at, so new features are not missed. The scanner runs on the changed lines only and reports new risk tags, red flags and controls they suggest.
- **Law.** Lists provisions whose text, applicability or controls changed in the knowledge base. Applicability is evaluated against this system's tags and roles, before and after. It also lists articles of the full legal text that changed or now need a decision, regime status changes, and controls whose requirement changed.
- **Dates.** Lists obligations that started to apply since the last review, for example an EU AI Act phase.

**3. Queue the re-check for the coding agent:**

```bash
./aigov update acme-support --queue --note "Release 2.3 added the planner service"
./aigov update acme-support --take          # queue and print the brief now
```

The brief opens with **What changed since the last review**. It gives:

- the files and line ranges, and the `git diff` command to see them;
- the new code;
- the scanner's findings on the changed lines;
- the law changes, with the `aigov decide` commands for articles that need a decision;
- why each control is in scope.

The agent reads only those paths (narrow them with `--paths`), records results with `aigov mark` and closes with `aigov inbox --done`. That advances the baseline, so the next `update` starts from here. In the app, the same plan is on **Since last review**, with a **Re-review the changes** button.

**4. Compare and freeze:**

```bash
./aigov diff acme-support                    # living record vs the latest snapshot: verdict, classification, controls, findings, provisions
./aigov diff acme-support previous latest    # two snapshots
./aigov publish acme-support --commit
```

`publish` refuses when files in scope changed since the baseline and nobody re-reviewed them. Run `aigov update --queue` first, or pass `--force` and say why in the commit.

**After a knowledge-base refresh** (`/ai-law-refresh`), run `./aigov due`. Every system whose laws changed shows a "law" item, and `aigov update <system>` names the provisions and articles.

### Review cycle

```bash
./aigov set acme-support --stage production --launched 2026-03-01 --review-every 180
./aigov set acme-support --next-review 2027-01-15     # a fixed date overrides the cycle
```

The next review is the last published snapshot plus `review_every_days` (default 365). It shows in `aigov status`, `aigov due`, the overview and the registry, and the app's **Settings → Lifecycle** edits it. `aigov set --target PATH` repoints a review when the code base moves.

### Incidents

```bash
./aigov incident acme-support --new --title "Agent emailed another customer's account summary" \
    --kind personal-data-breach --aware 2026-12-03T09:00 --flag high-risk-to-individuals --controls DAT-02,AGT-02
./aigov incident acme-support I-001 --reported eu-gdpr-art33:authority --on 2026-12-04T08:00 --ref DPC-2026-1182
./aigov incident acme-support I-001 --not-required uk-gdpr-art33:individuals --note "data was encrypted; no high risk"
./aigov incident acme-support I-001 --close --note "cause and fix"
./aigov incident acme-support                # open incidents and what is owed
```

For each incident AI-Gov works out which reports the laws in scope require, to whom and by when. The rules are in `requirements/incident-reporting.yaml`:

- EU AI Act Art. 73 and 55;
- GDPR and UK GDPR Art. 33 and 34;
- the Cyber Resilience Act;
- NIS2;
- California SB 53;
- the New York RAISE Act;
- HIPAA.

A rule binds only where its legal basis applies to this system in the current build. Clocks run from `--aware`. Flags such as `death` or `widespread` add the shorter stages. Closing an incident is refused while reports are unrecorded: record each one as sent or as not required, with a reason, or pass `--force`. Each incident suggests a re-check of the controls involved.

The app's **Incidents** page logs incidents and records reports with the same rules. Deadlines also appear in `aigov due`. Rules marked `verify` should be checked against the source before you rely on them. Colorado, sector regimes and US state breach laws are not covered. This is not legal advice.

## Example: a feature closes a gap for one law

The product team adds an AI disclosure banner in their own repository. The EU AI Act Art. 50(1) obligation should now turn green, so the review needs a re-check.

**From the terminal, or by the coding agent directly:**

```bash
./aigov gaps acme-support --law eu-ai-act                  # what keeps this law from green, most impactful first
./aigov recheck acme-support --control TRN-01 --paths "src/chat/**"
```

`recheck` creates a request and prints a **brief** for the agent. The brief holds:

- the scope (only `src/chat/**`)
- the scanner's leads inside that scope
- the control's requirement and the provisions it blocks
- the current evidence, where the code lives, and what would prove it
- linked test runs and open findings
- the exact commands that record the result

The agent reads the scoped code, without changing it, and records what it finds:

```bash
./aigov mark acme-support --control TRN-01 --status met \
  --summary "Disclosure shown before the first message and in email footers" \
  --measure "Banner: 'You are chatting with an AI assistant'" \
  --evidence "code|src/chat/Banner.tsx:12|You are chatting with an AI assistant"
./aigov mark acme-support --finding F-001 --status fixed --note "PR #412"
./aigov inbox --done R-20261204-101500-ab12 --note "TRN-01 met"
```

`mark` refuses `met` or `partial` without new positive evidence in the same command: code, config, a document, a URL or a test run. Evidence of the old gap does not count. When a control's status improves, its old evidence is replaced, and the previous state is kept in `history.jsonl`. The build then recomputes every provision that depends on TRN-01, in every law. Art. 50(1) turns green, and so do the UK and other provisions that rely on the same control.

**From the local app:** open the control (or the finding, or the law) and press **Re-check with agent**. Narrow the paths (pre-filled from the component locations), add a note such as the PR that made the change, and send. A law page offers **Re-check N gaps with agent**, which covers every control that blocks that law. If the code still falls short, the agent records the gap with the evidence and a recommendation for the product team.

## How a request gets from the app to the terminal

```
 app (Re-check)  ──── POST /api/systems/<s>/requests ──► reviews/<s>/requests/R-….json (pending)
                                                                │
              ┌─────────────────────────────────────────────────┴───────────────────────────┐
   aigov serve --agent "claude -p"                                       ./aigov inbox --wait  (in the agent's terminal)
   the server starts your agent with the brief                           prints the next brief; the agent acts on it
              └─────────────────────────────────────────────────┬───────────────────────────┘
                                                                ▼
                     agent: ./aigov mark …  →  assessment.json + history.jsonl  →  current/ rebuilt
                     agent: ./aigov inbox --done R-…  (or the server marks it done when the agent exits)
                                                                ▼
                     the app polls the record, shows "done", and redraws: the control and its provisions turn green
```

Pick one of two ways to connect the agent:

1. **The server starts the agent.** Run `./aigov serve --agent "claude -p"`, or any command that takes a prompt. Each request runs `CMD '<prompt with the brief>'` from the repo root, with `AIGOV_ACTOR=agent:<id>` and `AIGOV_REQUEST=<id>` set. Put `{brief}` (the brief's path) or `{prompt}` in the command to control where they go, for example `--agent "codex exec {prompt}"`. Requests run one at a time, and the agent's output is saved in `requests/<id>.log`.
2. **The agent waits for requests.** In the agent's session, run `./aigov inbox --wait`. It blocks until a request arrives, then prints the brief. `./aigov inbox` lists open requests, and `./aigov inbox --take <id>` prints the brief for one of them.

Add `--commit` to `serve`, `set`, `mark`, `attach` or `inbox --done` to commit each change to git. Nothing is pushed.

## Questions for the team

Some facts are not in the code: who owns the system, whether employees are told, whether training happened, whether an exemption applies. AI-Gov turns every such gap into a question and records the answer in the review:

```bash
./aigov ask acme-support                     # one at a time; s skip, S skip group, N "No" to the rest, q quit
./aigov ask acme-support --list              # what is open, by group (--json for tools)
./aigov ask acme-support --only tag,control  # owner, open, unknown, tag, control, article
./aigov ask acme-support --id tag:children --choice no
./aigov ask acme-support --id control:GOV-06 --choice partial --answer "Managers get a briefing; recorded in the LMS"
```

| Group | Asked when | The answer |
|---|---|---|
| Ownership | no owner is recorded | sets the owner |
| Open questions | an `open_questions` entry has no answer | stored on the question; can also decide the articles it affects, or override the provisions it affects |
| Unknown facts | `profile.unknowns` lists it | recorded, and removed from the unknowns |
| Risk profile | a profile tag that changes which laws apply is not set (`playbooks/questions.yaml`) | Yes adds the tag and queues newly relevant controls for the agent; No is recorded |
| Controls to confirm | a control is `unverified` (the agent could not check it in the code) | sets the status, with the answer as `interview` evidence |
| Article decisions | an article `needs-decision` | records the decision (`aigov decide`), the answer as the rationale |

Every answer is kept in `answers` in the assessment, so it is not asked again, and logged to `history.jsonl`. In the app, **Questions** (under Manage, with a count) shows the same questions with buttons; from a file or a snapshot it shows the `aigov ask` command for each answer. The overview links to it while questions are open. A coding agent lists the questions and puts them to the user; it never answers them itself.

## Deciding articles of the full legal text

The build sorts every article of the full EU and UK texts (`laws/`) for the system. Articles whose trigger is a fact the profile cannot express are `needs-decision`. List them with `./aigov articles acme-support --state needs-decision` and record each:

```bash
./aigov decide acme-support --article 'uk-gdpr-text#art-22a' --applies yes --status gap \
  --rationale "decide_loan records APPROVE/REJECT with no human review (agent.py:35)"
./aigov decide acme-support --article 'eu-data-act-text#art-23' --article 'eu-data-act-text#art-25' \
  --applies no --rationale "Not a data processing service provider"
./aigov decide acme-support --article 'uk-gdpr-text#art-22a' --clear
```

A decision that applies takes the worst status of the article's mapped controls unless `--status` is given; `met` and `partial` need positive evidence. Patterns (`'uk-dmcc-text#sch-23.*'`) decide every matching article, including ones that would otherwise apply. After changing settings (jurisdictions, tags, roles), new articles can need a decision: `aigov status` lists them.

## Limiting the review to part of the code base

Scope is stored in the record (`meta.scope`) and used everywhere:

```bash
./aigov start ../monorepo -j eu,uk --include "services/support-agent/**" --exclude "**/tests/**"
./aigov set acme-support --include "packages/chat-ui/**"        # widen later
./aigov recheck acme-support --control AGT-02 --paths "services/support-agent/tools/refund.py"   # one request only
```

- The scanner only reads files that match (`ai_inventory.py --include/--exclude`). Globs are relative to the target. A directory prefix such as `src/agent` also matches everything under it.
- Every brief starts with *Scope: look only here* and lists the scanner leads inside the scope only.
- A request's `--paths` override the record's include list for that request. Excludes still apply.

In the app, scope is under **Settings → Code scope**, and every request dialog lets you narrow the paths.

## Changing what the review covers (jurisdictions, roles, risk profile)

```bash
./aigov set acme-support --add-jurisdiction us-co --remove-jurisdiction uk --preview   # impact only
./aigov set acme-support --add-jurisdiction us-co --tag children --role deployer --owner "Support platform"
./aigov set acme-support --override uk/dmcc=not-applicable:"No UK consumers; geofenced at the gateway"
```

`--preview` (and the app's save bar) shows the change in obligations in scope, mandatory gaps and the verdict before anything is written, plus the controls that became relevant but are not yet assessed. When you save, AI-Gov queues an **assess** request for those controls so the agent can fill them in (use `--no-request` to skip). Presets such as `eu` are kept as written where possible.

In the app, **Settings** shows every jurisdiction grouped by region with its status and confidence, region presets, the code scope, roles, risk tags, owner and current applicability overrides. Changes are previewed live. Saving writes `reviews/<system>/assessment.json`, logs the change and rebuilds the review. To override one provision, use **Override applicability** on its page. A rationale is required.

## Red-team and evaluation results from outside the code base

Red-team results usually live in another repo, a shared drive or a vendor portal. Attach them to the review as **test runs**:

```bash
./aigov attach acme-support ~/redteam/2026-11/garak.report.jsonl --name "garak scan, staging" --kind red-team --components C-model
./aigov attach acme-support results.json --name "promptfoo agent red team" --kind red-team --link   # reference in place
./aigov attach acme-support https://vendor.example/report/123 --name "External pentest" --kind pentest --controls AGT-03 \
  --summary "2 high findings, retest due Jan"
```

- **Copy (the default).** The file is copied to `reviews/<system>/evidence/` with its SHA-256 hash, so the review keeps the exact results it was based on.
- **`--link`.** The file is referenced where it is, by path and hash, and is not copied. Use this for large or sensitive files. Files over 25 MB are always linked.
- **URL.** The URL is recorded as given.
- **Parsed formats.** AI-Gov parses garak reports, promptfoo output, JUnit XML (PyRIT, pytest and most test runners), CSV and JSON. It maps each category to controls, for example prompt injection to AGT-04, jailbreak and harmful content to SAF-01, PII leakage to DAT-02, excessive agency to AGT-01 and AGT-02, impersonation to TRN-01, and hallucination to MON-01. The rules are in `scripts/test_import.py`. Other files are kept as evidence with your summary and `--controls`.
- **Using a run as evidence.** `./aigov mark acme-support --control AGT-04 --test T-001 --status partial ...`
- **Reconciliation.** If a control is marked `met` while a linked run failed in a category mapped to it, `status`, `mark`, `attach` and the app all flag it, so a reviewer must reconcile the two.

In the app, open **Test runs → Attach results** and drop a file or give a path or URL. Each run has a page with its results by category, the mapped controls with their live status, the source and its hash. Control pages list the runs that test them.

## The target code base is read-only

- Briefs and the agent prompt state that the target may be read but never modified.
- When a request is taken (`inbox --take`, `--wait`, `recheck`, or the server's agent run), AI-Gov records the target's state. For a git repository that is `HEAD` plus `git status`. Otherwise it is a hash of file sizes and modification times within the scope. When the request is closed, AI-Gov compares that state. If the target changed, the request is marked **failed** with the list of changed files, and the change is logged. Revert those changes in the target, then re-run the request.
- `aigov start --out` refuses a directory inside the target, and builds are written only under `reviews/`.
- For extra protection, run the agent with read-only access to the target. In Claude Code, for example, run from the AI-Gov repository and give the target with `--add-dir` while denying edits outside AI-Gov in your permission settings.

## Safety of the local server

`aigov serve` listens on 127.0.0.1 only. Writes need a per-run token that the page carries, and the server checks `Host` and `Origin`. It only writes inside `reviews/<system>/`. Serving another directory (`aigov serve DIR`) is read-only. Opened from a file (`reviews/index.html`), the app cannot write. Each action shows the equivalent terminal command with a copy button instead.

## Command summary

| Task | Terminal | App |
|---|---|---|
| What keeps a law from green | `aigov gaps S --law L` | Law page: **Re-check N gaps with agent** |
| Ask the agent to re-check | `aigov recheck S --control C [--paths P]` | Control, finding, provision or law page: **Re-check with agent** |
| Agent picks up work | `aigov inbox --wait`, or `aigov serve --agent CMD` | Activity page shows status and log |
| Answer questions only people can answer | `aigov ask S` (or `--list`, `--id ID --choice C --answer ...`) | **Questions** |
| Decide an article of the legal text | `aigov decide S --article ID --applies yes\|no --rationale ...` | **Law text** page shows the command |
| Record a result | `aigov mark S --control C --status met --evidence ...` | (done by the agent; findings: **Decision**) |
| Change jurisdictions, scope, roles, tags | `aigov set S ... [--preview]` | Settings |
| Override a provision | `aigov set S --override P=not-applicable:"why"` | Provision page: **Override applicability** |
| Attach external test results | `aigov attach S FILE\|URL --name N` | Test runs: **Attach results** |
| What is due (reviews, incident reports, obligations, changes) | `aigov due [S]` | Overview, registry badges, **Since last review** |
| Re-review only what changed since the last review | `aigov update S [--queue\|--take]` | **Since last review → Re-review the changes** |
| Compare the living record with a snapshot | `aigov diff S [FROM] [TO]` | **Since last review** |
| Review cycle and stage | `aigov set S --stage --launched --review-every --next-review` | Settings → Lifecycle |
| Log an incident and record reports | `aigov incident S --new ...`, `--reported RULE:STAGE` | **Incidents** |
| Freeze what was signed off | `aigov publish S [--commit]` | (terminal) |
