---
id: owasp-agentic
title: OWASP Top 10 for Agentic Applications (2026)
sources:
  - https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/
  - https://genai.owasp.org/initiatives/agentic-security-initiative/
verify_notes:
  - Risk names below are as published in Dec 2025. Confirm the current version on genai.owasp.org.
---

# OWASP Top 10 for Agentic Applications (2026)

Use this alongside `controls/agent-controls.md` whenever the system has **autonomy, tools, memory, or multiple agents**.

| ID | Risk | Typical failure | Key mitigations |
|---|---|---|---|
| ASI01 | **Agent goal hijack** | Injected instructions in a document or web page redirect the agent's objective | Treat all external content as untrusted data; intent and plan validation; constrain goals; human confirmation of goal changes |
| ASI02 | **Tool misuse and exploitation** | Agent uses legitimate tools in harmful ways (mass deletes, data exfiltration via email or HTTP) | Least-privilege tool design; argument validation; allow-lists; approval gates; dry-run modes |
| ASI03 | **Identity and privilege abuse** | Agent runs with a human's full credentials or shared service accounts; confused deputy | Per-agent identity; scoped, short-lived credentials; on-behalf-of auth with user consent |
| ASI04 | **Agentic supply chain vulnerabilities** | Malicious MCP server, tool, plugin, prompt template or model | Pin and verify components; vet MCP servers; signed artifacts; SBOM/AIBOM |
| ASI05 | **Unexpected code execution** | Agent generates and runs code or shell commands | Sandboxes (containers, gVisor, WASM); no host access; network egress controls; review before execution |
| ASI06 | **Memory and context poisoning** | Malicious content persisted to long-term memory or RAG, influencing future sessions | Memory provenance; validation before write; per-user isolation; expiry; ability to purge |
| ASI07 | **Insecure inter-agent communication** | Spoofed or tampered messages between agents | Authenticated channels; message signing; schema validation; trust boundaries between agents |
| ASI08 | **Cascading failures** | Error or compromise in one agent propagates through a multi-agent pipeline | Circuit breakers; blast-radius limits; independent validation steps; rate limits |
| ASI09 | **Human-agent trust exploitation** | Agent persuades humans to approve harmful actions; over-reliance; approval fatigue | Clear, honest action summaries at approval time; risk-tiered approvals; no persuasive framing |
| ASI10 | **Rogue agents** | Agent deviates from intended behaviour (misalignment, reward hacking, self-propagation) | Behavioural monitoring; anomaly detection; **kill switch**; immutable audit logs; bounded autonomy |
