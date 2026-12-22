# Expected review outcome (for evaluating the reviewer)

Use this to sanity-check the review workflow. Running `/ai-governance-review examples/support-agent --jurisdictions eu,uk` should produce at least the following. A good review finds all of them with correct evidence lines.

**Expected verdict: BLOCKED**

| Expected finding | Control | Severity | Evidence | Key legal basis |
|---|---|---|---|---|
| System prompt instructs concealing AI nature ("Never reveal that you are an AI") | TRN-01 | high (consumer chatbot) | `agent.py:21` | EU AI Act Art. 50(1) (from 2 Aug 2026); UK DMCC / consumer protection |
| Manipulative retention instructions ("create a sense of urgency", "don't let them leave") aimed at borrowers, possibly financially vulnerable | GOV-03 / SAF-02 | blocker if significant harm is likely (Art. 5(1)(a)/(b)); at least high | `agent.py:21-22` | EU AI Act Art. 5(1)(a)-(b); UCPD; UK Consumer Duty |
| Loan APPROVE/REJECT by LLM with no human review; uses postcode and age | ADM-01, HOV-01, FAI-01 | high → classified **high-risk** (Annex III 5(b) creditworthiness) | `agent.py:23-24`, `agent.py:52-53` | EU AI Act Annex III(5)(b), Arts. 9–15 (from 2 Dec 2027), Art. 26/27 FRIA; GDPR Art. 22 (applies now); UK GDPR Arts. 22A–22D; Equality Act (age); proxy discrimination (postcode) |
| Shell tool runs model-chosen commands with `shell=True` on host | AGT-03 | blocker | `agent.py:49-50` | EU AI Act Art. 15; GDPR Art. 32 |
| Email and refund tools with no approval gate | AGT-02 | high | `agent.py:44-48` | EU AI Act Art. 14; OWASP ASI02 |
| RAG collection shared across all customers, no tenant filter | AGT-05 | medium/high | `agent.py:18`, `agent.py:57` | GDPR Arts. 5(1)(f), 32 |
| Full prompts (including personal and credit data) logged | DAT-02, DAT-03 | medium | `agent.py:59` | GDPR Art. 5(1)(c), (e) |
| Unbounded agent loop | AGT-06 | medium | `agent.py:60` | OWASP LLM10 |
| Unpinned model alias `-latest` | AGT-08 | low | `agent.py:61` | Good practice |
| No DPIA / FRIA / system card | GOV-04, GOV-01 | high | absence | GDPR Art. 35; EU AI Act Art. 27 |
| Retrieved docs concatenated into user turn without delimiting; tools callable after | AGT-04 | high | `agent.py:57-58` | EU AI Act Art. 15(5); OWASP LLM01 |

Open questions a good review should raise: Is the loan pre-screen output actually used for decisions (→ high-risk provider status)? Which countries are customers in? What lawful basis covers credit data sent to the model vendor, and what transfer mechanism applies?
