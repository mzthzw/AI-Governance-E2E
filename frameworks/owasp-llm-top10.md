---
id: owasp-llm
title: OWASP Top 10 for LLM Applications (2025)
sources:
  - https://genai.owasp.org/llm-top-10/
---

# OWASP Top 10 for LLM Applications (2025)

Security failures here are **legal failures too**: EU AI Act Art. 15 (cybersecurity), GDPR Art. 32 (security of processing), FTC unfairness and breach-notification laws.

| ID | Risk | What to check in code |
|---|---|---|
| LLM01 | **Prompt injection** (direct and indirect) | Untrusted content (web pages, emails, documents, tool outputs) concatenated into prompts; no separation of instructions from data; no output validation before actions |
| LLM02 | **Sensitive information disclosure** | Secrets or PII in system prompts or context; cross-tenant RAG retrieval; verbose logging of prompts |
| LLM03 | **Supply chain** | Unpinned models or packages; unverified model weights (pickle); unvetted plugins or MCP servers |
| LLM04 | **Data and model poisoning** | Training or fine-tune data provenance; writeable RAG corpora; user feedback loops into training |
| LLM05 | **Improper output handling** | LLM output passed to `eval`, `exec`, shell, SQL, HTML (XSS), file paths without validation |
| LLM06 | **Excessive agency** | Tools with more permissions than needed; no approval for destructive actions; broad API scopes |
| LLM07 | **System prompt leakage** | Security relying on secrecy of the system prompt; credentials in prompts |
| LLM08 | **Vector and embedding weaknesses** | No access control on vector store; embedding inversion; mixed-tenant indexes |
| LLM09 | **Misinformation** | No grounding or citations for factual claims; no hallucination evals in high-stakes domains |
| LLM10 | **Unbounded consumption** | No rate limits, token budgets, max iterations or cost caps (denial of wallet) |
