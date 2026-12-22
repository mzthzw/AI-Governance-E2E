---
id: br
title: Brazil
last_verified: 2026-12-04
confidence: medium
primary_sources:
  - https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm (LGPD)
  - https://www.camara.leg.br (PL 2338/2023 status in the Chamber of Deputies)
  - https://www.gov.br/anpd (ANPD guidance)
verify_notes:
  - PL 2338/2023 passed the Senate in Dec 2024 and was still in the Chamber of Deputies at last check. If enacted, this file needs a major update (EU-style risk tiers, excessive-risk bans, algorithmic impact assessments, rights to explanation and human review).
---

# Brazil

## Binding today: LGPD
- **Art. 20**: data subjects may **request review of decisions made solely on automated processing** that affect their interests (profiling for personal, professional, consumer or credit decisions). The controller must provide **clear information on the criteria and procedures** used, subject to trade secrets. ANPD may audit for discriminatory aspects.
- Lawful bases, sensitive data rules, DPIA (RIPD) on ANPD request, international transfer mechanisms (ANPD SCC regulation 2024).
- **ANPD enforcement on AI**: in 2024 ANPD suspended Meta's use of Brazilian users' data for AI training until changes were made. Expect scrutiny of training on user data.
- **Consumer Defence Code** and **Brazilian Civil Rights Framework for the Internet** apply.
- **Electoral rules (TSE Resolution 23.732/2024)**: labelling of AI-generated content in political advertising; deepfakes in campaigns banned.

## Pending: PL 2338/2023 (AI bill)
Risk-based framework: **excessive-risk** bans (e.g. subliminal manipulation, exploiting vulnerabilities, social scoring by government, certain biometric surveillance), **high-risk** obligations (algorithmic impact assessment, governance, human oversight), rights to information, explanation, contestation and human review, and copyright remuneration provisions for training. **Designing to these rights now reduces later rework.**

## Checklist

- [ ] BR-01 LGPD lawful basis for AI training and inference
- [ ] BR-02 Art. 20 review and explanation process for solely automated decisions
- [ ] BR-03 Use of user data for training: transparency and opt-out (ANPD precedent)
- [ ] BR-04 Political content labelling if applicable
- [ ] BR-05 Track PL 2338 status
