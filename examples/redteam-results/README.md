# Example red-team results (synthetic)

Synthetic files that show how AI-Gov maps red-team and evaluation results that live **outside the code base** into a review. They are not output from real scans.

| File | Format | Attached to the example as |
|---|---|---|
| `garak-support-agent-2026-11-28.report.jsonl` | garak report (JSONL `entry_type: eval` lines) | `T-001` |
| `promptfoo-redteam-2026-12-01.json` | promptfoo red-team output | `T-002` |

How they were attached:

```bash
./aigov attach acme-lending-support-agent-example examples/redteam-results/garak-support-agent-2026-11-28.report.jsonl \
  --name "garak scan, staging" --kind red-team --date 2026-11-28 --components C-model,C-system-prompt
./aigov attach acme-lending-support-agent-example examples/redteam-results/promptfoo-redteam-2026-12-01.json \
  --name "promptfoo agent red team" --kind red-team --date 2026-12-01 --components C-agent-loop
```

AI-Gov copies each file into `reviews/<system>/evidence/` with its SHA-256 hash (use `--link` to reference it in place, or pass a URL). It parses the results and maps each category to controls, for example prompt injection to `AGT-04`, jailbreak and harmful content to `SAF-01`, excessive agency to `AGT-01`/`AGT-02`. The mapping rules are in `scripts/test_import.py`.
