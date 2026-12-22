---
id: ms-rai
title: Microsoft Responsible AI Standard and open-source governance tooling
sources:
  - https://www.microsoft.com/en-us/ai/principles-and-approach
  - https://blogs.microsoft.com/wp-content/uploads/prod/sites/5/2022/06/Microsoft-Responsible-AI-Standard-v2-General-Requirements-3.pdf
  - https://github.com/microsoft/agent-governance-toolkit
  - https://github.com/microsoft/responsible-ai-toolbox
  - https://github.com/Azure/PyRIT
  - https://github.com/microsoft/presidio
verify_notes:
  - The Agent Governance Toolkit was released in April 2026 and is changing fast (several major versions reported). Check the current README for package names and features.
---

# Microsoft Responsible AI Standard (v2) and tooling

## The Standard's six principles (goal areas)

| Principle | What reviewers check |
|---|---|
| **Accountability** | Impact assessment completed; oversight of significant adverse impacts; **fit for purpose**; data governance; **human oversight and control** |
| **Transparency** | System intelligibility for decision-making; communication to stakeholders (capabilities and limitations); **disclosure of AI interaction** |
| **Fairness** | Quality of service across demographic groups; fair allocation of resources and opportunities; minimising stereotyping, demeaning and erasing outputs |
| **Reliability and safety** | Reliability and safety guidance documented; failures and remediations; ongoing monitoring, feedback and evaluation |
| **Privacy and security** | Privacy standard and security policy compliance |
| **Inclusiveness** | Accessibility standards |

The **Microsoft Responsible AI Impact Assessment Template and Guide** (public) is a strong basis for the impact assessment in `templates/`.

## Open-source tools the reviewer can recommend

| Tool | Use |
|---|---|
| **microsoft/agent-governance-toolkit** | Runtime governance for agents: deterministic **policy enforcement** on tool calls, **agent identity**, execution isolation, audit logging. Mapped to the **OWASP Agentic Top 10**. Recommend as a concrete implementation path for AGT-* controls |
| **microsoft/responsible-ai-toolbox** | Error analysis, fairness assessment, interpretability and counterfactual dashboards for classical ML |
| **fairlearn** (fairlearn/fairlearn) | Fairness metrics and mitigation (selection rate, demographic parity, equalized odds) |
| **Azure/PyRIT** | Red-teaming automation for generative AI (prompt injection, jailbreaks, harmful content) |
| **microsoft/presidio** | PII detection and anonymisation before data reaches models or logs |
| **Azure AI Content Safety / Prompt Shields** | Managed harmful-content and prompt-injection detection |

See `docs/external-resources.md` for non-Microsoft tools.
