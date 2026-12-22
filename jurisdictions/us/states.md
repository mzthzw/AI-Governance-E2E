---
id: us-states
title: "United States: state and local AI laws"
last_verified: 2026-12-04
confidence: medium
primary_sources:
  - https://leginfo.legislature.ca.gov
  - https://cppa.ca.gov/regulations/ccpa_updates.html (CCPA ADMT regulations)
  - https://leg.colorado.gov/bills/sb24-205
  - https://capitol.texas.gov/BillLookup/History.aspx?LegSess=89R&Bill=HB149
  - https://www.ilga.gov
  - https://www.nyc.gov/site/dca/about/automated-employment-decision-tools.page
  - https://le.utah.gov
  - https://iapp.org/resources/article/us-state-ai-governance-legislation-tracker/ (secondary tracker)
verify_notes:
  - State AI law is changing month to month and is subject to federal preemption pressure (EO 14365) and litigation. Treat every entry as needing a currency check at review time.
  - Colorado is the least certain entry (repeal-and-replace by SB 26-189 in May 2026; litigation and a reported court stay). Confidence low.
---

# US state and local AI laws

The applicable state is generally where the **consumer, applicant or employee is located**, not where the company is based.

## california

| Law | Effective | Who | Requirements |
|---|---|---|---|
| **SB 53** Transparency in Frontier AI Act | 1 Jan 2026 | Frontier developers (training > 10^26 FLOP); "large" ones with > $500M revenue have more duties | Publish a frontier AI framework (catastrophic risk management), transparency reports at model release, report **critical safety incidents** to Cal OES (15 days; 24h if imminent danger), whistleblower protections. AG penalties up to $1M per violation |
| **SB 243** Companion chatbots | 1 Jan 2026 (reporting from 1 Jul 2027) | Operators of companion chatbot platforms | Clear notice that the chatbot is AI where a reasonable person could be misled; **protocol to prevent suicidal ideation and self-harm content** and refer to crisis services (published); for known minors: AI disclosure, **break reminder every 3 hours**, block sexually explicit content; annual reporting; **private right of action** |
| **SB 942** AI Transparency Act (amended by AB 853 and SB 1000, Stats. 2026 ch. 861) | Operative 2 Aug 2026 (verify) | "Covered providers": anyone producing a genAI system publicly accessible in CA (no user threshold since SB 1000; full text in `laws/us-ca-sb942-text`) | Free **AI-detection tool**; **latent disclosures** (provenance metadata) in AI-generated image, video and audio; option for **manifest (visible) disclosure**; licensee obligations. AB 853 adds duties for large platforms (2027) and capture-device makers (2028) |
| **AB 2013** Training data transparency | 1 Jan 2026 | Developers of genAI systems made available to Californians | Publish a high-level summary of training datasets (sources, whether personal info or copyrighted data, synthetic data, etc.) |
| **CCPA ADMT regulations** (CPPA) | Regulations effective 1 Jan 2026; **ADMT duties from 1 Jan 2027**; risk assessments phased in | Businesses subject to CCPA using ADMT for **significant decisions** (finance, housing, education, employment, healthcare) | **Pre-use notice**, **right to opt out** (with exceptions such as a human appeal), access to information about the logic; **risk assessments** for ADMT and for training ADMT on personal info; cybersecurity audits |
| **Civil Rights Council ADS regulations** (FEHA) | 1 Oct 2025 | Employers and their agents (including vendors) | Discrimination via automated-decision systems is unlawful; anti-bias testing is relevant to defence; keep ADS data for **4 years** |
| **AB 3030** | 1 Jan 2025 | Health facilities and clinicians using genAI for patient clinical communications | Disclaimer that the communication was AI-generated, plus instructions for reaching a human provider (unless reviewed by a licensed provider) |
| **AB 489** | 1 Jan 2026 | AI systems in healthcare | Must not imply the AI holds a healthcare licence |
| **BOT Act (SB 1001)** | 2019 | Bots used to incentivise a sale or influence a vote | Disclose bot status |
| **CCPA/CPRA** generally | In force | | Notice at collection, sensitive PI limits, deletion, opt-out of sale/share, including for AI training data |

## colorado

**Confidence: LOW. Verify before relying on this.**
- **SB 24-205** (Colorado AI Act, 2024) originally imposed developer and deployer duties for **high-risk AI systems making consequential decisions** (reasonable care against algorithmic discrimination, risk management programme, impact assessments, consumer notices, adverse-decision explanation and appeal, AG notification). Its effective date was postponed to 30 Jun 2026 (SB 25B-004).
- In **May 2026, SB 26-189 was reported to repeal and replace** it with a narrower **automated decision-making disclosure** regime effective **1 Jan 2027**.
- Federal litigation (xAI v. Colorado, with DOJ intervention) reportedly produced a **stay of enforcement** in April 2026.
- **Practical guidance**: for consequential decisions (employment, lending, housing, insurance, education, healthcare, legal, government services), design for **notice, explanation of adverse decisions, correction and appeal, and impact assessment**. These are robust across Colorado's versions and mirror CCPA ADMT and EU duties.

## texas

**TRAIGA (HB 149)**, effective **1 Jan 2026**. AG enforcement only; **60-day cure period**; civil penalties up to $200,000 per uncurable violation.
- **Prohibited for everyone**: developing or deploying AI **with intent to** manipulate people to self-harm, harm others or commit crime; **infringe constitutional rights**; **unlawfully discriminate** against a protected class (disparate impact alone is not sufficient); produce **CSAM or sexual deepfakes** of minors, or impersonate minors in sexual chats.
- **Government entities**: disclose AI interaction to consumers; no social scoring; no biometric identification without consent.
- **Healthcare**: disclose AI use in treatment to patients.
- Safe harbours and defences: substantial compliance with **NIST AI RMF** or similar is relevant; regulatory **sandbox** available.
- Also: Texas biometric law (CUBI) and the Texas Data Privacy and Security Act (profiling opt-out).

## illinois

| Law | Effective | Requirements |
|---|---|---|
| **HB 3773** (Human Rights Act amendment) | 1 Jan 2026 | Employers must not use AI that has a **discriminatory effect** in recruitment, hiring, promotion, discipline, discharge or terms of employment; must not use **zip code as a proxy** for protected classes; must **notify employees and applicants** when AI is used for these purposes (IDHR rules) |
| **AI Video Interview Act** | 2020 | Notice, explanation of how AI evaluates, **consent** before AI analysis of video interviews; limit sharing; delete within 30 days on request; demographic reporting if AI alone decides who gets an in-person interview |
| **BIPA** | 2008 | **Written consent** before collecting biometric identifiers (face geometry, voiceprints); public retention and destruction policy; **private right of action** (statutory damages). Major litigation risk for face or voice AI |
| **Wellness and Oversight for Psychological Resources Act** | Aug 2025 | AI must not provide therapy or make independent therapeutic decisions; licensed professionals may use AI for administrative or supplementary support only, with consent |

## new-york-state

**Confidence: LOW to MEDIUM. Verify.**
- **RAISE Act** (signed Dec 2025 with chapter amendments): **large frontier model developers** must publish safety and security protocols and report safety incidents (reported 72-hour window); oversight office within DFS. Reported effective **1 Jan 2027**.
- **Algorithmic Pricing Disclosure Act** (in force Nov 2025): prices set by an algorithm using personal data must carry the disclosure **"THIS PRICE WAS SET BY AN ALGORITHM USING YOUR PERSONAL DATA."**
- **AI companion safeguards** (General Business Law Art. 47, effective Nov 2025): AI companions must detect and respond to suicidal ideation and self-harm (crisis referral) and **disclose they are not human** at the start of interaction and at least every 3 hours.
- NY State and DFS insurance circular letter (2024) on AI in underwriting and pricing: no unfair discrimination, governance and vendor oversight.

## new-york-city

**Local Law 144 (AEDT)**, enforced since 5 Jul 2023 by DCWP.
- Applies to automated employment decision tools that **substantially assist or replace** discretionary hiring or promotion decisions for candidates or employees in NYC.
- **Independent bias audit within one year before use** (selection or scoring rates and impact ratios by sex, race/ethnicity and intersectional categories); **publish a summary** on the website.
- **Notice to candidates** at least 10 business days before use, including job qualifications assessed and the option to request an alternative process or accommodation.
- Penalties $500–$1,500 per violation per day. A Dec 2025 NY State Comptroller audit criticised weak enforcement; expect tightening.

## utah

- **AI Policy Act** (SB 149, 2024, amended by SB 226 and SB 332 in 2025; sunset extended to July 2027): must **disclose generative AI use when a consumer clearly asks**; **regulated occupations** (licensed professions) must **proactively disclose** AI in "high-risk" interactions (sensitive personal data or significant personal decisions such as financial, legal, medical, mental health advice). Companies are liable for their genAI's consumer-protection violations ("the AI did it" is no defence).
- **HB 452 mental health chatbots** (May 2025): disclose that the chatbot is AI, restrictions on advertising within conversations, limits on sale or sharing of user health information.

## other-states (selected; verify)

- **Comprehensive privacy laws** (Virginia, Connecticut, Colorado CPA, Texas, Oregon, Montana, New Jersey, Minnesota and others): **right to opt out of profiling** for decisions with legal or similarly significant effects; **data protection assessments** for profiling; sensitive data consent. Minnesota adds a right to question profiling results.
- **Chatbot disclosure**: Maine (2025) requires disclosure when AI chatbots are used in trade in ways that could mislead consumers into thinking they are human.
- **Voice and likeness**: Tennessee ELVIS Act (2024); New York and California digital replica laws for performers.
- **Election deepfakes**: many states require disclaimers on AI-generated political ads within pre-election windows.
- **Insurance**: NAIC Model Bulletin on AI adopted by many state insurance regulators (AI programme, governance, vendor oversight).

## Review checklist

- [ ] US-ST-01 States of users, applicants and employees identified; matrix of applicable state laws produced
- [ ] US-ST-02 Employment use: NYC LL144 bias audit and notice; Illinois notice and video interview consent; California FEHA ADS regulations
- [ ] US-ST-03 Consequential decisions: notice, explanation, appeal and impact assessment (CO, CA ADMT, state privacy laws)
- [ ] US-ST-04 Companion or mental-health chatbots: AI disclosure, self-harm protocols, minor protections (CA SB 243, NY, UT HB 452, IL WOPR)
- [ ] US-ST-05 GenAI content provenance and detection tool (CA SB 942) for any genAI system publicly accessible in California
- [ ] US-ST-06 Training data summary published (CA AB 2013) if offering genAI to Californians
- [ ] US-ST-07 Frontier developer duties (CA SB 53, NY RAISE) if applicable
- [ ] US-ST-08 Biometrics: BIPA/CUBI consent and retention policies
- [ ] US-ST-09 Texas TRAIGA prohibited intents excluded; NIST AI RMF alignment documented as a defence
- [ ] US-ST-10 Algorithmic pricing disclosure (NY) if personalised pricing is used
- [ ] US-ST-11 Licensed professions (UT, CA AB 489): disclosure and no implied licensure
