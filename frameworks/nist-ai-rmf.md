---
id: nist-ai-rmf
title: NIST AI Risk Management Framework 1.0 and Generative AI Profile
sources:
  - https://www.nist.gov/itl/ai-risk-management-framework
  - https://doi.org/10.6028/NIST.AI.600-1 (Generative AI Profile)
  - https://airc.nist.gov/AI_RMF_Knowledge_Base/Playbook (Playbook)
---

# NIST AI RMF

Voluntary, but referenced as a **safe harbour or defence** in several laws (e.g. Texas TRAIGA; the original Colorado AI Act) and widely used for US federal procurement. Use it as the **organising spine** for the governance baseline.

## Functions

| Function | Purpose | Evidence to look for |
|---|---|---|
| **GOVERN** | Culture, policies, accountability, roles, third-party risk | Named owner; AI policy; risk tolerance; vendor due diligence; incident process |
| **MAP** | Context: intended purpose, users, impacted people, legal requirements, benefits and costs | System profile; intended and foreseeable misuse; stakeholder analysis; jurisdiction mapping (what this repo produces) |
| **MEASURE** | Test, evaluate, verify and validate: accuracy, robustness, bias, safety, privacy, security | Eval suites, red-team results, bias metrics, drift monitors |
| **MANAGE** | Prioritise and treat risks, monitor, respond, decommission | Risk register with treatments; monitoring dashboards; rollback and kill switch |

## Generative AI Profile (NIST AI 600-1): 12 risk areas

1. CBRN information or capabilities
2. Confabulation (hallucination)
3. Dangerous, violent or hateful content
4. Data privacy
5. Environmental impacts
6. Harmful bias and homogenisation
7. Human-AI configuration (automation bias, over-reliance, anthropomorphisation)
8. Information integrity (mis/disinformation)
9. Information security (prompt injection, data poisoning, exfiltration)
10. Intellectual property
11. Obscene, degrading or abusive content (including CSAM and NCII)
12. Value chain and component integration (third-party models, data and plugins)

Reviews should state which of the 12 apply and which controls address them.

Related: **NIST AI 100-2 (Adversarial ML taxonomy)**; **NIST Cyber AI Profile** and agent security work; NIST **Dioptra** test platform (open source).
