# Intake questionnaire

Use this for **ideas and design docs**, or to fill gaps in a code-base review. Ask only what you cannot infer. Questions marked ★ can change the classification, so ask them before concluding.

## Purpose and context
1. ★ What does the system do, for whom, and what decisions or actions does it take or influence?
2. ★ Who is **affected** by its outputs, including people who never use it (candidates, borrowers, patients, message recipients)?
3. ★ Will outputs be used to make or support decisions about people's **employment, credit, insurance, housing, education, healthcare, access to public services, legal matters**, or in **law enforcement, migration or elections**?
4. Is it internal-only, B2B, or consumer-facing?
5. ★ Could **children** use it, or is it directed at them?
6. Is it a **companion, emotional-support or mental-health** product?

## Geography
7. ★ In which countries (and US states) will it be offered, and where are users and affected people located?
8. Where is the organisation established? Where are data and models hosted?

## Models and data
9. Which models and vendors (API vs self-hosted)? Any fine-tuning or training of your own models? Training compute scale?
10. What personal data goes into prompts, RAG, memory, logs or training? Any **special category** data (health, biometrics, ethnicity, sexuality, religion, politics, union membership) or **biometric** processing (face, voice)?
11. Is user content used to train or improve models?
12. Retention periods for conversations, logs and memory?

## Autonomy and tools (agents)
13. ★ What tools or actions can the agent take? Which are irreversible, financial, or external-facing (sending emails, posting, calling)?
14. Which actions require human approval, and who approves?
15. Does the agent execute code? Where?
16. Does it read untrusted external content (web, email, uploaded files)?
17. Multiple agents? Long-term memory?
18. Can operators stop it instantly?

## Generated content
19. Does it generate images, audio or video? Realistic depictions of real people?
20. Is AI-generated text published to the public (articles, posts, reviews)?

## Existing governance
21. Is there a DPIA, risk assessment, model card, eval suite, red-team report, incident process or bias audit?
22. Who is the accountable owner?

## Legal triggers (they decide which articles of the full legal text apply)
Tags are in `docs/profile-tags.md`. A missing tag makes the articles that need it not applicable, so ask:
23. Does the organisation obtain **credit reports or bureau scores** (`uses-consumer-reports`), report customer data to **credit bureaus** (`furnishes-credit-data`), or act as a **consumer reporting agency** (`consumer-reporting-agency`)?
24. Does the system place **phone calls, voice messages or text messages** to people (`telephone-outreach`)? For marketing (`direct-marketing`)?
25. Is it used to **recruit** (screen, rank, interview candidates; write or target job postings) (`recruitment`), or to **monitor workers** (`employee-monitoring`)?
26. Healthcare in the US: is the organisation a HIPAA **covered entity or business associate** (`hipaa-covered`)? Does the programme receive **federal financial assistance** (`federal-financial-assistance`)?
27. Public sector: is the user a **federal institution** (`federal-institution`)? Social media with minimum-age rules (`age-restricted-social-media`)?
