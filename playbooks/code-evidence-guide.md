# Code evidence guide

What to search for in a code base to establish whether each control is met. `scripts/ai_inventory.py` automates the first pass. Use this guide to confirm by reading code. Patterns are starting points (ripgrep syntax), not proof.

| Control | Search for (presence = possible evidence) | Red flags |
|---|---|---|
| GOV-01 inventory and owner | `CODEOWNERS`, `MODEL_CARD`, `SYSTEM_CARD`, `ai-inventory`, owner fields | No owner anywhere |
| GOV-03 prohibited practices | System prompts: `system_prompt`, `SYSTEM_PROMPT`, `role.*system`, prompt templates (`*.prompt`, `prompts/`); objectives: `engagement`, `retention`, `persuade`, `urgency`, `emotion` | Instructions to pressure, exploit loneliness or vulnerability, conceal AI nature, infer emotions of employees or students, categorise by race, religion or sexuality |
| TRN-01 AI disclosure | `"AI assistant"`, `"I am an AI"`, `virtual assistant`, `ai_disclosure`, `disclaimer`, greeting messages, email signature templates | Persona names with human backstories; instructions like "never reveal you are an AI" |
| TRN-02 content marking | `c2pa`, `c2patool`, `watermark`, `SynthID`, `provenance`, `XMP`, `exif` writes on generated media | Image/audio/video generation with no metadata step |
| TRN-03 deepfake labels | `"AI-generated"`, `label`, badges in UI on generated media | Face or voice cloning features without labels |
| ADM-01 decisions | `approve`, `reject`, `deny`, `score`, `rank`, `eligib`, `threshold`, `decision`; adverse action templates; `appeal`, `review_queue`, `human_review` | Model output directly sets status (e.g. `application.status = "rejected"`) with no review path |
| ADM-02 rights | `delete_user`, `erase`, `gdpr`, `dsar`, `export_user_data`; vector store `delete(filter=` | User data in vector stores or memory with no user key, so it cannot be deleted |
| DAT-02 minimisation | `presidio`, `redact`, `scrub`, `mask`, `anonymi`, PII filters before `client.chat`/`messages.create` | Whole DB rows or documents dumped into prompts; `logger.info(prompt)` / `print(messages)` |
| DAT-03 retention | `ttl`, `expire`, `retention`, `expiresAt`, cleanup cron | Logs or memory with no expiry |
| DAT-05 sensitive data | `face_recognition`, `dlib`, `insightface`, `deepface`, `voiceprint`, `speaker_embedding`, `dob`, `ssn`, `diagnosis`, `ethnicity`, `age_verification` | Biometric processing with no consent flow |
| DAT-06 transfers | API base URLs and regions (`api.openai.com`, `*.openai.azure.com` region, `bedrock` region, `eu.` endpoints) | EU personal data to US endpoints with no DPA noted |
| FAI-01 bias testing | `fairlearn`, `aif360`, `demographic_parity`, `disparate_impact`, `impact_ratio`, bias test directories | Hiring or credit model with no fairness tests; protected attributes or proxies (zip code) used as features |
| HOV-01 oversight | `human_in_the_loop`, `interrupt`, `approval`, `review`, `override`, `kill`, `disable` | Fully automated path for consequential decisions |
| AGT-01 least privilege | Tool definitions (`@tool`, `tools=[`, `function_declarations`, `FunctionTool`, `server.tool(`, MCP `list_tools`), credential sources | `admin` / `*` scopes; user's personal OAuth token reused; generic `http_request(url)` or `run_sql(query)` tools |
| AGT-02 approval gates | `confirm`, `require_approval`, `interrupt_before`, `HumanInputRequired`, `permission_mode`, `canUseTool` | `send_email`, `transfer`, `delete`, `post` tools with no confirmation |
| AGT-03 sandbox | `exec(`, `eval(`, `subprocess`, `os.system`, `child_process`, `vm.runIn`, `docker`, `e2b`, `gvisor`, `firecracker`, `pyodide` | `exec(llm_output)`; shell tool on the host; `shell=True` with model input |
| AGT-04 injection | Content delimiting, `prompt_shield`, `PromptGuard`, `lakera`, `rebuff`, `llm-guard`; taint flags | Web, email or file content inserted into the system prompt; actions allowed immediately after reading untrusted content |
| AGT-05 memory/RAG | Vector DB queries with `filter`/`namespace`/`tenant_id`; memory write functions | Shared index across tenants; client-side filtering only |
| AGT-06 bounds | `max_iterations`, `max_steps`, `recursion_limit`, `max_tokens`, `timeout`, `rate_limit`, `budget` | `while True` agent loops with no limit |
| AGT-08 supply chain | Lockfiles; pinned model IDs (dated versions vs `latest`); `trust_remote_code=True`; `torch.load`/`pickle.load`; MCP server config (`mcp.json`, `.mcp.json`, `claude_desktop_config`) | Unpinned `latest`; `trust_remote_code=True`; MCP servers from unknown sources via `npx -y` |
| LOG-01 logging | `opentelemetry`, `gen_ai.` attributes, `langsmith`, `langfuse`, `phoenix`, `helicone`, audit log tables | No record of tool calls or approvals; logs contain full PII with no access control |
| MON-01 evals | `evals/`, `promptfoo`, `deepeval`, `ragas`, `inspect_ai`, `garak`, `pyrit`, eval jobs in CI | No tests touching model behaviour |
| INC-01 incidents | `INCIDENT`, `runbook`, `SECURITY.md`, on-call docs | None |
| SAF-01 safety | `moderation`, `content_safety`, `llama_guard`, `self_harm`, `crisis`, `988`, `samaritans`, `age_gate`, `is_minor` | Companion or chat product with no self-harm handling |
| SAF-02 claims | README and marketing copy: "100% accurate", "unbiased", "guaranteed", "replaces your lawyer/doctor" | Unsubstantiated claims |

**Absence evidence format:** `absence: searched for "<patterns>" across <dirs/globs>; no matches`. Keep the search scope honest. If you only looked at `src/`, say so.
