---
id: eu-ai-act
title: EU Artificial Intelligence Act
instrument: Regulation (EU) 2024/1689, as amended by the Digital Omnibus on AI (adopted 2026)
last_verified: 2026-12-04
confidence: medium
primary_sources:
  - https://eur-lex.europa.eu/eli/reg/2024/1689/oj
  - https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai
  - https://artificialintelligenceact.eu/ (unofficial consolidated text and explorer)
verify_notes:
  - The Digital Omnibus on AI was reported adopted mid-2026 and in force from late July 2026. Secondary sources agree on the new high-risk dates (below). Check the consolidated EUR-Lex text before relying on exact article numbers or grace periods.
  - The exact grace period for Art. 50(2) machine-readable marking for systems placed on the market before 2 Aug 2026 is reported inconsistently (2 Dec 2026 vs. later). Verify.
---

# EU AI Act

## 1. Scope and extraterritorial reach (Art. 2)

Applies to:
- **Providers** placing AI systems or general-purpose AI (GPAI) models on the EU market or putting them into service, **wherever they are established**.
- **Deployers** established or located in the EU.
- Providers and deployers **outside the EU where the output of the AI system is used in the EU**.
- Importers, distributors, product manufacturers integrating AI, authorised representatives.

Key exclusions: military/defence/national security; scientific R&D before placing on market; purely personal non-professional use; free and open-source components (unless high-risk, prohibited, Art. 50, or GPAI with systemic risk).

**"AI system" (Art. 3(1))**: machine-based system designed to operate with varying levels of autonomy, that may exhibit adaptiveness after deployment, and that infers from input how to generate outputs (predictions, content, recommendations, decisions) that can influence physical or virtual environments. The Commission's guidelines (Feb 2025) exclude simple rule-based software and basic optimisation. **Any LLM-based app or agent is almost certainly an AI system.**

## 2. Roles: determine these first

| Role | Typical case in an LLM/agent product |
|---|---|
| Provider | You build and ship an AI system under your own name, **including one built on a third-party model API**. |
| Deployer | You use an AI system under your authority in a professional context (e.g. internal HR screening tool bought from a vendor). |
| GPAI model provider | You train or fine-tune and place on the market a general-purpose model. Modifying a GPAI model significantly can make you a provider of that model (Commission GPAI guidelines: indicative threshold is modification compute greater than one third of the original training compute). |
| Becoming a provider of a high-risk system (Art. 25) | You put your name on, substantially modify, or change the intended purpose of a system so it becomes high-risk. **Repurposing a general chatbot for hiring decisions does this.** |

## 3. Timeline (as amended)

| Date | What applies |
|---|---|
| 1 Aug 2024 | Entry into force |
| 2 Feb 2025 | **Prohibited practices (Art. 5)** and AI literacy (Art. 4) |
| 2 Aug 2025 | **GPAI model obligations** (Arts. 53–55), governance, penalties framework |
| 2 Aug 2026 | **Transparency obligations (Art. 50)**, the bulk of the Act generally; not postponed by the Omnibus |
| 2 Dec 2027 | **High-risk obligations for Annex III systems** (moved from 2 Aug 2026 by the Digital Omnibus) |
| 2 Aug 2028 | **High-risk obligations for Annex I systems** (AI in regulated products; moved from 2 Aug 2027) |
| 2 Aug 2027 | GPAI models placed on the market before 2 Aug 2025 must comply |

Important: postponed high-risk obligations still need **design-time** work now. Technical documentation, data governance and logging are very costly to retrofit. Reviews should flag gaps as "must fix before high-risk date" rather than "not applicable".

The Omnibus also reportedly softened the **AI literacy** duty (Art. 4) from a direct obligation on providers/deployers toward Member State and Commission promotion, and extended some SME/small mid-cap simplifications. Treat AI literacy as **strongly recommended good practice** and verify the current text.

## 4. Prohibited practices (Art. 5): BLOCKER if present

The system must not:
1. Use **subliminal, manipulative or deceptive techniques** that materially distort behaviour and cause or are likely to cause significant harm.
2. **Exploit vulnerabilities** due to age, disability or a specific social or economic situation, causing significant harm.
3. **Social scoring** leading to detrimental or unfavourable treatment in unrelated contexts or out of proportion.
4. **Predict criminal offences** based solely on profiling or personality traits.
5. **Untargeted scraping** of facial images from the internet or CCTV to build facial recognition databases.
6. **Emotion recognition in the workplace or education** (except medical or safety reasons).
7. **Biometric categorisation** inferring race, political opinions, trade union membership, religious or philosophical beliefs, sex life or sexual orientation.
8. **Real-time remote biometric identification** in publicly accessible spaces for law enforcement (narrow exceptions).

See the Commission Guidelines on prohibited practices (Feb 2025). Agentic risk: an agent optimising for engagement, conversion or retention **with persuasion tactics aimed at vulnerable users** can drift into (1) and (2). Check system prompts and reward or objective definitions.

## 5. High-risk classification (Art. 6, Annexes I and III)

A system is high-risk if:
- **(a)** It is a safety component of, or is itself, a product covered by Annex I Union harmonisation law (machinery, toys, medical devices, IVD, radio equipment, vehicles, lifts, etc.) requiring third-party conformity assessment, **or**
- **(b)** It falls in an **Annex III** area:
  1. **Biometrics**: remote biometric identification (not mere verification), biometric categorisation by sensitive attributes, emotion recognition.
  2. **Critical infrastructure**: safety components in digital infrastructure, road traffic, water, gas, heating, electricity.
  3. **Education and vocational training**: admission, evaluating learning outcomes, assessing appropriate level of education, monitoring cheating in tests.
  4. **Employment and workers management**: recruitment, filtering applications, evaluating candidates, decisions on promotion, termination, task allocation based on behaviour or traits, monitoring and evaluating performance.
  5. **Access to essential private and public services**: public benefits eligibility, **creditworthiness and credit scoring** (except fraud detection), **life and health insurance risk assessment and pricing**, emergency call triage and dispatch.
  6. **Law enforcement** (various).
  7. **Migration, asylum, border control** (various).
  8. **Administration of justice and democratic processes**: assisting judicial authorities; influencing elections or voting behaviour.

**Art. 6(3) derogation**: an Annex III system is *not* high-risk if it does not pose a significant risk of harm and only (a) performs a narrow procedural task, (b) improves the result of a previously completed human activity, (c) detects decision patterns without replacing human assessment, or (d) performs a preparatory task. **Never applies if the system performs profiling of natural persons.** A provider relying on it must document the assessment and register the system (Art. 49(2)).

## 6. Provider obligations for high-risk systems

| Article | Obligation | What to look for in a code base or design |
|---|---|---|
| 9 | Risk management system across the lifecycle | Risk register, threat model, misuse analysis, residual-risk acceptance |
| 10 | Data and data governance: relevance, representativeness, bias examination, data provenance | Dataset cards, bias evaluation scripts, data lineage, special category data handling under Art. 10(5) |
| 11 + Annex IV | Technical documentation | System description, architecture, model cards, eval results, version history |
| 12 | **Automatic logging** of events over the lifetime | Structured, tamper-evident logs of inputs, outputs, decisions, model versions, reference DBs, human reviewers |
| 13 | Transparency and instructions for use to deployers | Docs covering intended purpose, accuracy metrics, known limitations, oversight measures |
| 14 | **Human oversight** by design | Ability to understand, monitor, override, interrupt ("stop button"); automation-bias mitigations |
| 15 | Accuracy, robustness, **cybersecurity** | Eval suites, adversarial or red-team testing, prompt-injection defences, data/model poisoning defences, fallback behaviour |
| 16–17 | Quality management system | Documented processes, change control, accountability |
| 18–19 | Documentation and log retention | At least 10 years for docs; logs at least 6 months |
| 43–48 | Conformity assessment, EU declaration of conformity, CE marking | |
| 49 | Registration in the EU database | |
| 72 | Post-market monitoring | Monitoring plan, drift detection, feedback loops |
| 73 | **Serious incident reporting** | Incident process; within 15 days (shorter for widespread or death cases) |

## 7. Deployer obligations for high-risk systems (Art. 26, 27)

- Use per instructions; assign **competent human oversight**; ensure input data is relevant and sufficiently representative; monitor; keep logs at least 6 months.
- **Inform workers and their representatives** before using high-risk AI at work.
- **Inform natural persons** that they are subject to a high-risk AI system making or assisting decisions about them (Art. 26(11)).
- **Right to explanation** (Art. 86) for affected persons subject to decisions based on Annex III outputs with legal or similarly significant effects.
- **Fundamental Rights Impact Assessment (Art. 27)** required for public bodies, private entities providing public services, and deployers of credit scoring or life/health insurance pricing systems. See `templates/impact-assessment.md` (Annex B).

## 8. Transparency obligations (Art. 50): applies to MOST LLM products from 2 Aug 2026

| Obligation | Who | Practical requirement |
|---|---|---|
| 50(1) **Disclose AI interaction** | Provider | People must be informed they are interacting with an AI system unless obvious from context. Chatbots, voice agents, **agents sending emails or messages to third parties**. |
| 50(2) **Machine-readable marking** of synthetic audio, image, video, text | Provider of generative systems | Watermarks, metadata (e.g. C2PA), fingerprints; effective, interoperable, robust as technically feasible. Exemption for assistive editing that does not substantially alter input. See the Commission's Code of Practice on marking and labelling AI-generated content. |
| 50(3) Inform people exposed to **emotion recognition or biometric categorisation** | Deployer | Notice and GDPR compliance |
| 50(4) Disclose **deepfakes**; disclose AI-generated **text published to inform the public on matters of public interest** (unless human-reviewed with editorial responsibility) | Deployer | Visible labelling |

Information must be given clearly at the latest at the time of first interaction or exposure, and must be accessible.

## 9. GPAI model obligations (Arts. 53–55)

Only relevant if you **train, or substantially modify, and release** a general-purpose model.
- Technical documentation (Annex XI) for the AI Office and information for downstream providers (Annex XII).
- **Copyright policy** including respecting text-and-data-mining opt-outs (DSM Directive Art. 4(3)).
- **Public summary of training content** using the Commission template.
- **Systemic risk** (presumed above 10^25 FLOP training compute or by designation): model evaluation including adversarial testing, systemic risk assessment and mitigation, serious incident reporting, cybersecurity.
- The **GPAI Code of Practice** (July 2025: transparency, copyright, safety and security chapters) is the main route to show compliance.
- Open-source exemption from some documentation duties (not for systemic-risk models).

**Downstream builders using an API model are usually NOT GPAI providers** but are providers of the AI *system*. Check model provider documentation is obtained (Annex XII) and pass-through obligations are met.

## 10. Penalties (Art. 99)

- Prohibited practices: up to **EUR 35M or 7%** of worldwide annual turnover.
- Most other obligations: up to **EUR 15M or 3%**.
- Supplying incorrect information to authorities: up to **EUR 7.5M or 1%**.
- SMEs and start-ups: the lower of the two amounts. GPAI providers: up to EUR 15M or 3% (Commission-enforced).

## 11. Agent-specific interpretation notes

- **An agent is an AI system**. Its classification depends on **what it is used for**, not the fact that it is agentic. A coding agent is minimal-risk; the same agent framework screening CVs is high-risk.
- **Tools change intended purpose**: if an agent can take actions in an Annex III domain (e.g. reject a loan application via API), assess it as such.
- **Art. 14 human oversight → agent approval gates**: consequential actions need human-in-the-loop or human-on-the-loop with the ability to interrupt. A "stop" mechanism must exist.
- **Art. 12 logging → agent traces**: log tool calls, arguments, results, model and prompt versions, and which human approved what.
- **Art. 15 cybersecurity** explicitly covers attacks that manipulate training data, inputs ("adversarial examples") and model flaws. Prompt injection via tool outputs is in scope.
- **Art. 50(1) and outbound actions**: agents that email, call or message people on a user's behalf must make the AI nature clear to recipients where not obvious.

## 12. Review checklist (map findings to these IDs)

- [ ] EU-AIA-01 System is an "AI system"; roles (provider, deployer, etc.) identified
- [ ] EU-AIA-02 No Art. 5 prohibited practice (including via agent objectives or persuasion tactics)
- [ ] EU-AIA-03 High-risk classification documented (Annex I/III; Art. 6(3) reasoning if relied on)
- [ ] EU-AIA-04 Art. 50 disclosures: AI interaction notice; synthetic content marking; deepfake/public-interest text labels
- [ ] EU-AIA-05 If high-risk: Arts. 9–15 controls present or planned before the applicable date
- [ ] EU-AIA-06 If high-risk deployer: Art. 26 duties, worker notice, affected-person notice, FRIA where required
- [ ] EU-AIA-07 If GPAI provider: Arts. 53–55 and Code of Practice
- [ ] EU-AIA-08 Upstream model provider documentation obtained (Annex XII) and contractual allocation of duties
- [ ] EU-AIA-09 AI literacy measures for staff operating the system (good practice; verify current legal status)
- [ ] EU-AIA-10 Serious incident and post-market monitoring process exists (mandatory if high-risk)
