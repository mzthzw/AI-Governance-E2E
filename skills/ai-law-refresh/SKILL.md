---
name: ai-law-refresh
description: Maintainer workflow to refresh the AI law knowledge base. Re-verifies jurisdiction files against primary sources using web search, updates status, dates, last_verified and confidence, and adds new jurisdictions. Use when asked to update, refresh or check the currency of the AI governance knowledge base, or to add a new country or state.
argument-hint: "[jurisdiction ids | all | stale | add:<country or state>]"
---

# AI Law Knowledge Refresh

Keeps `jurisdictions/` accurate. AI law changes monthly. This skill is how the knowledge base stays trustworthy.

Locate `$KB` as in the `ai-governance-review` skill.

## Select targets
- `stale` (default): entries in `$KB/jurisdictions/registry.yaml` whose `last_verified` is more than 90 days old, or `confidence` is `low`.
- `all`, or a list of ids.
- `add:<name>`: create a new jurisdiction (see `$KB/docs/extending.md`).

## For each target
1. Read the file, including `verify_notes`.
2. Search the web for developments since `last_verified`: new laws, amendments, delays, guidance, court rulings, enforcement actions. Use **extended** search for niche or very recent items. Prefer **primary sources** (official journals, legislature sites, regulator sites). Use law-firm trackers (IAPP, etc.) to find leads, then confirm in primary sources.
3. Update the file:
   - Fix statuses, dates, thresholds and penalties. Keep the structure and checklist IDs stable. **Do not renumber checklist IDs.** Add new ones at the end.
   - Update `last_verified` to today and set `confidence` honestly: `high` only if confirmed in primary sources.
   - Update `verify_notes` with anything still uncertain.
   - Add or adjust provisions in `requirements/provisions.yaml` (`ref`, `obligation`, `applies_if`, `requires`, `roles`, `applies_from`, `controls`) if obligations changed. Keep provision ids stable.
4. Update `registry.yaml` (`status`, `last_verified`, `confidence`, presets).
5. Run `python3 "$KB/scripts/validate_kb.py"` and fix any errors.
6. Summarise the changes per jurisdiction with source links, in a `CHANGELOG.md` entry under today's date.
7. If a reporting deadline or recipient changed, update `requirements/incident-reporting.yaml` (keep rule ids stable; set `verify: true` when not confirmed in the primary source).
8. Run `./aigov due --no-code` and tell the user which systems are affected: each one whose laws changed has a "law" item. `./aigov update <system>` lists the provisions and articles, and `--queue` sends only those to the coding agent.

## Rules
- Never present an unverified secondary claim as settled. Put it in `verify_notes` and lower `confidence`.
- Record **dates of application**, not just enactment.
- Keep it practical: every obligation should translate to something a reviewer can check.
