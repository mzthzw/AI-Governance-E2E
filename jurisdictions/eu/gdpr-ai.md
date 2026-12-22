---
id: eu-gdpr-ai
title: GDPR applied to AI systems
instrument: Regulation (EU) 2016/679 (GDPR)
last_verified: 2026-12-04
confidence: high
primary_sources:
  - https://eur-lex.europa.eu/eli/reg/2016/679/oj
  - https://www.edpb.europa.eu/our-work-tools/our-documents/opinion-board-art-64/opinion-282024-certain-data-protection-aspects_en (EDPB Opinion 28/2024 on AI models)
  - https://curia.europa.eu (C-634/21 SCHUFA; C-203/22 Dun & Bradstreet Austria)
verify_notes:
  - The Commission's Digital Omnibus also proposed GDPR changes (e.g. legitimate interest for AI training, definition of personal data). Check whether any GDPR amendments have been adopted since last_verified.
---

# GDPR for AI systems

GDPR usually applies to AI products **in parallel** with the AI Act, and is often the larger day-one risk because it has applied since 2018 and is actively enforced. Italy's Garante, for example, fined OpenAI EUR 15M in Dec 2024 and temporarily blocked DeepSeek in 2025.

## 1. Where personal data appears in LLM/agent systems

- Training or fine-tuning datasets (including scraped web data)
- **Prompts and conversation history** (users often paste personal data)
- **RAG corpora and vector stores** (embeddings of personal data are still personal data)
- **Agent memory** (long-term memory stores)
- **Logs and traces** (observability tools often capture full prompts)
- **Outputs** (hallucinated statements about real people raise accuracy issues under Art. 5(1)(d))
- Model weights themselves, where personal data is extractable (EDPB Opinion 28/2024: models are not automatically anonymous)

## 2. Core obligations and what to check

| GDPR | Requirement | Check |
|---|---|---|
| Art. 5 | Purpose limitation, **data minimisation**, accuracy, **storage limitation**, integrity and confidentiality | Retention TTLs on logs, memory and vector stores; PII redaction before sending to model APIs; no "log everything forever" |
| Art. 6 | **Lawful basis** for each processing purpose | Documented basis for training, inference and analytics separately. Legitimate interest for training needs a 3-step test (EDPB Opinion 28/2024) |
| Art. 9 | Special category data (health, biometrics, ethnicity, etc.) | Explicit consent or another Art. 9(2) condition; extra safeguards |
| Arts. 12–14 | **Transparency**: privacy notice must cover AI processing, including "meaningful information about the logic involved" for Art. 22 decisions | Privacy notice mentions AI, model providers, purposes, retention |
| Art. 15 | Right of access, including logic of automated decisions | CJEU C-203/22 (Feb 2025): the controller must explain the procedure and principles actually applied, in an intelligible way |
| Arts. 16–17 | **Rectification and erasure** | Can you delete a person's data from memory, RAG indexes, logs and fine-tuning sets? Document the approach for model weights |
| Art. 21 | Right to object | Opt-out of training on user content |
| **Art. 22** | **Solely automated decisions with legal or similarly significant effects** are prohibited unless (a) necessary for contract, (b) authorised by law, or (c) explicit consent; plus the right to human intervention, to express views and to contest | CJEU C-634/21 SCHUFA: producing a score that a third party draws strongly on counts as the decision. **Agents that approve or deny, rank candidates, set prices or limits → check here** |
| Art. 25 | **Data protection by design and by default** | Minimal data to model; scoped tool access; opt-in memory |
| Art. 28 | **Processor contracts** with model API vendors, vector DB hosts, observability vendors | DPA in place; no training on customer data unless agreed |
| Arts. 30, 32 | Records of processing; **security** | Encryption, access controls, prompt-injection-driven exfiltration defences |
| Art. 33–34 | Breach notification within 72h | Incident process covers AI-specific leaks (e.g. model reveals another user's data) |
| **Art. 35** | **DPIA** required for high-risk processing; regulators list "innovative technology" + profiling, large-scale monitoring, and AI as triggers | DPIA exists before go-live |
| Arts. 44–49 | **International transfers** | US model APIs: EU-US Data Privacy Framework certification or SCCs + transfer impact assessment; EU data residency options |

## 3. Agent-specific concerns

- **Tool-driven data flows**: agents that browse, read email or query CRMs pull in third-party personal data not covered by the original privacy notice.
- **Cross-user leakage** via shared memory or caches.
- **Exfiltration via prompt injection** (e.g. agent instructed by a web page to send data to an attacker URL) is a security failure under Art. 32 and potentially a notifiable breach.
- **Purpose creep**: logs kept "for debugging" reused for training.

## 4. Review checklist

- [ ] GDPR-01 Personal data inventory across prompts, RAG, memory, logs, training data
- [ ] GDPR-02 Lawful basis documented per purpose (inference, training, analytics)
- [ ] GDPR-03 Art. 22 analysis for any automated decision with significant effects; safeguards (human review, contest, explanation)
- [ ] GDPR-04 DPIA completed where required
- [ ] GDPR-05 Privacy notice covers AI processing and logic involved
- [ ] GDPR-06 Data subject rights operable across memory, vector stores, logs (erasure, access)
- [ ] GDPR-07 Processor agreements and transfer mechanism for each AI vendor
- [ ] GDPR-08 Retention limits on prompts, logs, memory
- [ ] GDPR-09 PII minimisation and redaction before third-party model calls where feasible
- [ ] GDPR-10 Special category data handling (Art. 9)
