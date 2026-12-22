# CLAUDE.md

@AGENTS.md

## Claude Code specifics
- **Only ever edit this repository (AI-Gov).** Never create, modify or delete files in a code base being reviewed, even when asked to fix a finding during a review. Say that fixes belong in the target's own repository and record the recommendation in the review instead.
- When a user points you at this repo to review something, follow "Start here" in AGENTS.md: `./aigov start` → fill `assessment.json` → `./aigov status` → `./aigov build` → `./aigov publish --commit` → `./aigov serve --open`. `/ai-governance-review` does the same.
- To act on requests from the local app, run `./aigov inbox --wait` (or the user starts `./aigov serve --agent "claude -p"`). Follow the brief, stay inside its scope, record results with `./aigov mark`, close with `./aigov inbox --done <id>`. See `docs/updating-reviews.md`.
- To re-review a system after changes, run `./aigov update <system>` and then `--take`, and read only what the brief lists. `./aigov due` shows what is due across the registry. See "After launch" in `docs/updating-reviews.md`.
- Skills live in `skills/` and subagents in `agents/`. `.claude/skills` and `.claude/agents` are symlinks, so they load automatically when Claude Code runs inside this repo. Installed elsewhere, the repo works as a plugin (`/plugin marketplace add mzthzw/AI-Governance-E2E`).
- To review another project while working here: `claude --add-dir ../other-project`, then `/ai-governance-review ../other-project --jurisdictions eu,uk`.
- Use WebSearch (extended mode for niche or recent items) for currency checks during reviews and in `/ai-law-refresh`.

## Working on this repo
- Keep checklist IDs (e.g. `EU-AIA-04`) and control IDs (e.g. `AGT-02`) **stable**. Append, never renumber.
- Quote YAML front-matter values that contain `: `.
- After editing `jurisdictions/`, `controls/` or `schemas/`, run `python3 scripts/validate_kb.py`.
- After editing `scripts/ai_inventory.py`, run it on `examples/support-agent` and compare against `examples/support-agent/EXPECTED.md`.
- Add a `CHANGELOG.md` entry for knowledge-base changes.
- After editing `app/`, run `./aigov demo` and check the pages in a browser. `scripts/build_review.py` and `aigov serve` both render the app through `scripts/app_render.py`.
- Don't hand-edit `reviews/index.html`, `reviews/README.md`, `reviews/_kb/` or anything under `reviews/<system>/current/` or dated snapshots. Run `./aigov registry` to regenerate them. Change a living `reviews/<system>/assessment.json` through `./aigov set|mark|attach` so the change is logged.
- After editing `scripts/system.py`, `scripts/server.py` or `scripts/test_import.py`, run the update-flow steps from `.github/workflows/validate.yml` on a throwaway copy of the example record.
