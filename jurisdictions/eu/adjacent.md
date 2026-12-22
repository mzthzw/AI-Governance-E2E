---
id: eu-adjacent
title: Other EU laws that commonly apply to AI products
last_verified: 2026-12-04
confidence: medium
primary_sources:
  - https://eur-lex.europa.eu/eli/reg/2022/2065/oj (Digital Services Act)
  - https://eur-lex.europa.eu/eli/dir/2024/2853/oj (Product Liability Directive)
  - https://eur-lex.europa.eu/eli/reg/2024/2847/oj (Cyber Resilience Act)
  - https://eur-lex.europa.eu/eli/reg/2023/2854/oj (Data Act)
  - https://eur-lex.europa.eu/eli/dir/2019/790/oj (DSM Copyright Directive)
verify_notes:
  - The AI Liability Directive proposal was withdrawn by the Commission in 2025. Confirm it has not been revived.
---

# Adjacent EU law

| Instrument | Status | Why it matters for AI |
|---|---|---|
| **Product Liability Directive (EU) 2024/2853** | Member State transposition due **9 Dec 2026**; applies to products placed on the market after that | **Software and AI systems are "products"**. Strict liability for defective products, including defects from self-learning behaviour after deployment and **missing security updates**. Disclosure obligations and presumptions ease the claimant's burden. |
| **Cyber Resilience Act (EU) 2024/2847** | Vulnerability reporting from **11 Sep 2026**; main obligations from **11 Dec 2027** | Products with digital elements (including software with AI) need secure-by-design, vulnerability handling and SBOMs. High-risk AI meeting CRA requirements is deemed to meet AI Act Art. 15 cybersecurity. |
| **Digital Services Act (EU) 2022/2065** | In force | Platforms that host or recommend content: recommender-system transparency (Art. 27), very large platforms must assess systemic risks including generative AI and offer a non-profiling recommender option (Art. 38). |
| **Data Act (EU) 2023/2854** | Applies from 12 Sep 2025 | Rights over connected-product data; cloud switching; constraints on use of user-generated device data, relevant to AI training. |
| **DSM Copyright Directive Arts. 3–4** | In force | Text-and-data-mining exception **subject to machine-readable opt-out** for commercial TDM. Relevant to scraping and training. |
| **NIS2 Directive (EU) 2022/2555** | Transposed by Member States | Essential and important entities: cybersecurity risk management covers AI systems they operate. |
| **Unfair Commercial Practices Directive / Consumer Rights** | In force | Dark patterns, misleading AI claims ("AI-washing"), undisclosed AI personas. |
| **Platform Work Directive (EU) 2024/2831** | Transposition by 2 Dec 2026 | Algorithmic management of platform workers: transparency, human monitoring and review, bans on processing certain data (e.g. emotional state). |
| **Employment and equality directives** | In force | Discriminatory outcomes from AI in hiring or pay remain unlawful regardless of AI Act classification. |
| **Medical Device Regulation 2017/745 / IVDR** | In force | Software intended for diagnosis or treatment is a medical device → AI Act Annex I high-risk path. |

## Checklist

- [ ] EU-ADJ-01 Product liability exposure assessed (security update policy, defect monitoring) for products placed on the market after 9 Dec 2026
- [ ] EU-ADJ-02 CRA applicability assessed; SBOM and vulnerability disclosure process
- [ ] EU-ADJ-03 If platform: DSA recommender transparency and systemic risk duties
- [ ] EU-ADJ-04 Training data respects TDM opt-outs
- [ ] EU-ADJ-05 No misleading AI capability claims or dark patterns
- [ ] EU-ADJ-06 Algorithmic management of workers meets Platform Work Directive where applicable
- [ ] EU-ADJ-07 Medical/diagnostic purpose → MDR/IVDR route checked
