---
id: uk
title: United Kingdom
last_verified: 2026-12-04
confidence: medium
primary_sources:
  - https://www.legislation.gov.uk/ukpga/2025/18 (Data (Use and Access) Act 2025)
  - https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/artificial-intelligence/
  - https://www.gov.uk/government/consultations/ai-regulation-a-pro-innovation-approach-policy-proposals
  - https://www.legislation.gov.uk/ukpga/2010/15 (Equality Act 2010)
  - https://www.legislation.gov.uk/ukpga/2023/50 (Online Safety Act 2023)
  - https://bills.parliament.uk (check for any AI bill)
verify_notes:
  - The UK government has repeatedly signalled an AI bill focused on frontier models; none had been enacted at last check. Check the Parliament bill tracker.
  - Data (Use and Access) Act 2025 ADM provisions commence by regulations; confirm commencement status.
---

# United Kingdom

The UK has **no AI-specific statute** in force. AI is regulated through existing law, enforced by sector regulators under five cross-sector principles: **safety, security and robustness; transparency and explainability; fairness; accountability and governance; contestability and redress**.

## 1. Binding law

### UK GDPR and DPA 2018, as amended by the Data (Use and Access) Act 2025
- Broadly the same as EU GDPR (see `jurisdictions/eu/gdpr-ai.md`) **except automated decision-making**:
  - The DUAA replaces the old Art. 22 with **Arts. 22A–22D**. Solely automated significant decisions are **permitted on any lawful basis** (except legitimate interests is restricted for special category data, where tighter conditions apply), **provided safeguards** exist: inform the individual, allow them to make representations, obtain **human intervention**, and **contest** the decision.
  - "Meaningful human involvement" is needed for a decision not to count as solely automated. Rubber-stamping does not count.
- DPIAs, lawful basis, transparency, rights and security all still apply. The ICO has published extensive **AI and data protection guidance** and guidance on generative AI.
- **Children's code (Age Appropriate Design Code)** applies to online services likely to be accessed by children.

### Equality Act 2010
- Indirect discrimination through AI outputs (e.g. CV screening disadvantaging a protected group) is unlawful unless objectively justified. **Public sector equality duty** applies to public bodies' AI use.

### Online Safety Act 2023
- User-to-user and search services, **including generative AI chatbots that let users share content or that search the web**, have illegal-content and child-safety duties enforced by Ofcom. Ofcom has confirmed GenAI chatbots can be in scope.
- Creating or sharing sexually explicit deepfakes is a criminal offence.

### Consumer protection (Digital Markets, Competition and Consumers Act 2024)
- CMA can directly fine for unfair commercial practices, including misleading AI claims, **fake reviews** (including AI-generated ones) and dark patterns.

### Sector regimes
- **Financial services**: FCA Consumer Duty, SM&CR accountability, PRA SS1/23 model risk management for banks (covers AI models).
- **Healthcare**: MHRA, software and AI as a medical device.
- **Employment**: Equality Act; ICO guidance on AI in recruitment (2024 audit outcomes).
- **Public sector**: Algorithmic Transparency Recording Standard (mandatory for central government departments).

### Copyright
- No commercial TDM exception at present; the government has consulted on an opt-out model. Check current status before training on scraped UK content.

## 2. Review checklist

- [ ] UK-01 UK GDPR compliance (as EU GDPR checklist), with Arts. 22A–22D safeguards for significant automated decisions
- [ ] UK-02 Meaningful human involvement where decisions are claimed not to be solely automated
- [ ] UK-03 Equality impact: bias testing across protected characteristics
- [ ] UK-04 Online Safety Act: if users share content or the chatbot searches the web, illegal-content and child-safety risk assessments
- [ ] UK-05 Children's code if likely accessed by under-18s
- [ ] UK-06 Sector regulator expectations (FCA, MHRA, etc.)
- [ ] UK-07 No misleading AI claims (DMCC Act)
- [ ] UK-08 Public sector: ATRS record published
