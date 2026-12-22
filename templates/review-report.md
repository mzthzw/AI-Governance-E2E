# AI Governance Review: {{system_name}}

| | |
|---|---|
| **Review date** | {{YYYY-MM-DD}} |
| **Target** | {{path / doc / idea}} ({{commit SHA if code}}) |
| **Review type** | {{triage / full}} |
| **Jurisdictions in scope** | {{ids}} |
| **Can it lawfully operate?** | {{per jurisdiction: CANNOT LAWFULLY OPERATE / LAWFULNESS NOT ESTABLISHED / LAWFUL NOW, ACTION DUE / NO LEGAL BLOCKERS FOUND, with the reason}} |
| **Overall verdict** (worst jurisdiction) | **{{CANNOT LAWFULLY OPERATE / LAWFULNESS NOT ESTABLISHED / LAWFUL NOW, ACTION DUE / NO LEGAL BLOCKERS FOUND}}** |

> This is an automated pre-production governance assessment prepared to support, not replace, review by qualified legal, privacy and compliance professionals. It is not legal advice.

## 1. Executive summary
{{3–6 sentences: what the system is, its classification under the main regimes, the verdict and the top issues blocking production.}}

**Counts:** {{n}} blocker · {{n}} high · {{n}} medium · {{n}} low

## 2. System profile
- **Purpose:** …
- **Organisation's role(s):** provider / deployer / …
- **Users / affected persons:** …
- **Models:** …
- **Autonomy level:** …
- **Tools and side effects:**

| Tool | Side-effect tier | Approval required? | Evidence |
|---|---|---|---|

- **Personal data:** …
- **Deployment locations:** …
- **Assumptions made:** …

## 3. Jurisdictions and classification

| Regime | In scope because | Classification | Key dates |
|---|---|---|---|
| EU AI Act | … | e.g. Limited risk (Art. 50(1)); not high-risk because … | Art. 50 applies from 2 Aug 2026 |
| GDPR | … | … | … |

### Prohibited-practice screen
{{Result per regime with reasoning. A hit is a blocker.}}

## 4. Findings

| ID | Severity | Control | Finding | Legal basis (required?) | Fix |
|---|---|---|---|---|---|
| F-001 | high | AGT-02 | … | EU AI Act Art. 14 (required from 2 Dec 2027 if high-risk); OWASP ASI02 (good practice) | … |

### F-001: {{title}}
- **Severity:** … · **Status:** gap / partial / unverified
- **Control:** {{id}}: {{control title}}
- **Legal basis:** {{jurisdiction: provision, mandatory yes/no, applies from}}
- **Evidence:** `path/file.py:123`, or `absence: searched …`
- **Why it matters:** …
- **Recommendation:** {{concrete change, referencing controls/agent-controls.md patterns or tools}}
- **Suggested owner / effort:** … / S·M·L

## 5. Controls met
{{Brief list of controls with evidence that they are satisfied. Credit good work.}}

## 6. Open questions
{{Facts that could change the classification or findings, with the branch impact.}}

## 7. Knowledge currency

| Jurisdiction | KB last verified | Confidence | Live check performed? | Notes |
|---|---|---|---|---|

## 8. Recommended next steps
1. Fix blockers and highs (list).
2. Documents to produce: {{DPIA / FRIA / system card / bias audit / …}} (templates in `templates/`).
3. Legal sign-off on: {{items needing human legal judgement}}.
4. Re-run this review after changes: `/ai-governance-review {{target}} --jurisdictions {{ids}}`.
