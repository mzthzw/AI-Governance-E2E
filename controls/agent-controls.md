# Agent controls: reference patterns

How the `AGT-*`, `HOV-01`, `LOG-01` and `TRN-01` controls look in a well-built agent. Reviewers compare the target code against these patterns. Recommendations should point at the closest pattern.

## 1. Action risk tiers (AGT-02, HOV-01)

Classify every tool by its worst-case side effect and gate accordingly:

| Tier | Examples | Gate |
|---|---|---|
| 0: read-only, internal | search docs, read a ticket | None; log it |
| 1: reversible write | draft an email, create a draft PR, add a calendar hold | Log it; user can undo |
| 2: external or significant | **send** email or message, post publicly, modify customer records, call a third party | **Explicit human confirmation** with an exact preview |
| 3: irreversible, financial or rights-affecting | payments, deletions, account closure, rejecting an applicant, changing credit limits | Confirmation + **second factor or separate approver**; for decisions about people, Art. 22 / ADM-01 safeguards |

The approval prompt must state **what will happen, to whom, and why**, in plain language and without persuasive framing (OWASP ASI09).

```python
# Pattern: policy check before tool execution
def execute_tool(call, ctx):
    tier = TOOL_TIERS[call.name]
    if ctx.untrusted_content_seen and tier >= 2:
        require_human_approval(call, reason="action after reading untrusted content")
    elif tier >= 2:
        require_human_approval(call)
    audit_log.write(call, approved_by=ctx.approver, model=ctx.model_version)
    return TOOLS[call.name](**validate(call.args, TOOL_SCHEMAS[call.name]))
```

## 2. Credentials and identity (AGT-01)
- Agent has its **own identity** (service principal or workload identity), not a human's session token.
- **Scoped, short-lived tokens** per task; on-behalf-of flows with user consent for user data.
- Separate read and write credentials; no wildcard IAM.

## 3. Untrusted content handling (AGT-04)
- Clearly delimit external content and tell the model it is data, not instructions. This helps but **is not sufficient** alone.
- **Taint tracking**: once the context contains untrusted content, escalate the approval tier for side-effecting actions (pattern above).
- Restrict egress: the agent cannot send data to arbitrary URLs (blocks exfiltration via image links and fetches).
- Use injection classifiers (e.g. Prompt Shields, Llama Prompt Guard, Lakera) as a signal, not a guarantee.

## 4. Code execution (AGT-03)
- Never `eval`/`exec`/`subprocess` on model output in the application process.
- Use an isolated sandbox (container with no host mounts, gVisor/Firecracker, WASM), with no secrets in env, CPU/memory/time limits, and network off or allow-listed.

## 5. Memory and RAG (AGT-05, DAT-03, ADM-02)
- Key every memory or vector record by tenant and user; **enforce filters server-side**, not via the prompt.
- Record provenance (source, time, writer) for memory writes; validate before persisting.
- Support **purge by user** (erasure requests) and TTLs.

## 6. Bounds and kill switch (AGT-06)
- `max_steps`, `max_tokens`, `max_cost`, wall-clock timeout, per-user rate limit.
- Feature flag or config switch to **disable the agent or individual tools instantly**; documented runbook.

## 7. Observability (LOG-01)
- One trace per task: user request → plan → each model call (model ID, prompt version) → each tool call (args, result summary) → approvals (who, when) → final output.
- Use **OpenTelemetry GenAI semantic conventions** where possible; ship to an append-only store with restricted access.
- Redact PII and secrets in traces (DAT-02).

## 8. Disclosure (TRN-01)
- Messages the agent sends to third parties carry a clear AI disclosure, e.g. "This message was written and sent by an AI assistant on behalf of …".
- Voice agents announce they are AI at the start of the call.

## 9. Runtime governance tooling
- **microsoft/agent-governance-toolkit**: policy engine on tool calls, agent identity, audit. Maps to OWASP ASI.
- Framework-native: LangGraph interrupts (human-in-the-loop), OpenAI Agents SDK guardrails, Claude Agent SDK permission modes and hooks, Semantic Kernel filters.
- Guardrail libraries: NVIDIA NeMo Guardrails, Guardrails AI, Llama Guard.
