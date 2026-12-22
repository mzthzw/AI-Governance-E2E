#!/usr/bin/env python3
"""AI inventory scanner: the first-pass evidence gatherer for AI governance reviews.

Walks a code base and reports:
  * AI SDKs, agent frameworks, model identifiers, vector stores, MCP servers
  * Agent tool definitions and risky capabilities (code execution, outbound messaging,
    payments, destructive operations)
  * Personal-data, sensitive-data and high-risk-domain signals
  * Existing governance signals (guardrails, human approval, tracing, evals, fairness,
    redaction, content provenance, AI disclosure)
  * Specific red flags (exec on model output, trust_remote_code, "never reveal you are an AI", ...)

It infers system-profile tags (schemas/system-profile.schema.json) and lists the controls
from controls/control-catalog.yaml that those tags make applicable.

Output is LEADS FOR A HUMAN/LLM REVIEWER, not conclusions. Every hit must be confirmed
by reading the code.

Standard library only (PyYAML optional, used to list applicable controls).

Usage:
  python3 scripts/ai_inventory.py <path> [--format markdown|json] [--json OUT.json] [--max-examples N]
"""
from __future__ import annotations

import argparse
import json
import fnmatch
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next",
    ".nuxt", "vendor", "target", "site-packages", ".tox", ".mypy_cache", ".pytest_cache",
    ".idea", ".vscode", "coverage", ".terraform", "ai-governance", ".cache", "out",
}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".java", ".kt", ".cs",
            ".rb", ".rs", ".php", ".swift", ".scala", ".ipynb"}
CONFIG_EXT = {".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".env", ".tf", ".properties"}
TEXT_EXT = {".md", ".txt", ".prompt", ".j2", ".jinja", ".hbs", ".mdx", ".rst", ".html"}
SPECIAL_FILES = {"requirements.txt", "pyproject.toml", "package.json", "Pipfile", "go.mod",
                 "Cargo.toml", "pom.xml", "build.gradle", "Dockerfile", ".mcp.json", "mcp.json",
                 "claude_desktop_config.json", ".env.example"}
MAX_FILE_BYTES = 1_000_000


@dataclass
class Rule:
    id: str
    category: str
    label: str
    pattern: str
    tags: tuple = ()
    exts: set | None = None  # None = all scanned files
    flags: int = re.IGNORECASE
    regex: re.Pattern = field(init=False)

    def __post_init__(self):
        self.regex = re.compile(self.pattern, self.flags)


CODE_ONLY = CODE_EXT | {".prompt", ".j2", ".jinja"}
CODE_AND_CONFIG = CODE_EXT | CONFIG_EXT

RULES: list[Rule] = [
    # ---------------- AI SDKs / providers ----------------
    Rule("sdk.openai", "ai_sdk", "OpenAI SDK", r"(\bimport openai\b|from openai import|require\(['\"]openai['\"]\)|from ['\"]openai['\"]|\"openai\"\s*:|^openai[=<>~ ]|github\.com/openai/openai-go|sashabaranov/go-openai)", ("uses-llm",), flags=re.I | re.M),
    Rule("sdk.anthropic", "ai_sdk", "Anthropic SDK", r"(\bimport anthropic\b|from anthropic import|@anthropic-ai/sdk|\"anthropic\"\s*:|^anthropic[=<>~ ]|anthropic-sdk-go|claude-agent-sdk|@anthropic-ai/claude-agent-sdk)", ("uses-llm",), flags=re.I | re.M),
    Rule("sdk.google", "ai_sdk", "Google Gemini / Vertex AI", r"(google\.generativeai|from google import genai|google-genai|@google/genai|@google/generative-ai|vertexai|aiplatform)", ("uses-llm",)),
    Rule("sdk.azure_openai", "ai_sdk", "Azure OpenAI / Azure AI", r"(AzureOpenAI|azure-ai-inference|azure\.ai\.inference|@azure/openai|openai\.azure\.com|azure-ai-projects)", ("uses-llm",)),
    Rule("sdk.bedrock", "ai_sdk", "AWS Bedrock", r"(bedrock-runtime|BedrockRuntime|langchain_aws|@aws-sdk/client-bedrock|invoke_model|converse\()", ("uses-llm",)),
    Rule("sdk.other", "ai_sdk", "Other LLM provider SDK", r"(\bimport cohere\b|mistralai|groq\b|together\b|fireworks|replicate|ollama|litellm|huggingface_hub|InferenceClient|@huggingface/inference|deepseek)", ("uses-llm",), CODE_AND_CONFIG),
    Rule("sdk.local_models", "ai_sdk", "Local model runtime (transformers / llama.cpp / vLLM)", r"(from transformers import|AutoModelFor|pipeline\(|llama_cpp|vllm|sentence_transformers|onnxruntime)", ("uses-llm",), CODE_AND_CONFIG),
    Rule("sdk.vercel_ai", "ai_sdk", "Vercel AI SDK", r"(from ['\"]ai['\"]|['\"]@ai-sdk/|generateText\(|streamText\()", ("uses-llm",), CODE_AND_CONFIG),

    # ---------------- Model identifiers ----------------
    Rule("model.id", "model_id", "Model identifier string", r"['\"`]((gpt-[0-9o][\w.\-]*)|(o[1-9](-mini|-pro)?)|(claude-[\w.\-]+)|(gemini-[\w.\-]+)|(llama-?[0-9][\w.\-]*)|(mistral-[\w.\-]+)|(command-r[\w.\-]*)|(text-embedding-[\w.\-]+)|(dall-e-[0-9])|(gpt-image-[\w.\-]+)|(whisper-[\w.\-]+)|(deepseek-[\w.\-]+))['\"`]", ("uses-llm",), CODE_AND_CONFIG),
    Rule("model.unpinned", "red_flag", "Unpinned 'latest' model alias", r"['\"`][\w.\-]*(-latest|:latest)['\"`]", (), CODE_AND_CONFIG),

    # ---------------- Agent frameworks ----------------
    Rule("agent.langchain", "agent_framework", "LangChain / LangGraph", r"(langchain|langgraph|create_react_agent|AgentExecutor|StateGraph)", ("agentic",), CODE_AND_CONFIG),
    Rule("agent.llamaindex", "agent_framework", "LlamaIndex", r"(llama_index|llamaindex)", ("uses-llm",), CODE_AND_CONFIG),
    Rule("agent.multi", "agent_framework", "Multi-agent framework (CrewAI / AutoGen / AG2 / Swarm)", r"(\bcrewai\b|\bautogen\b|\bag2\b|autogen_agentchat|GroupChat|\bCrew\(|openai\.swarm|handoffs?=)", ("agentic", "multi-agent"), CODE_AND_CONFIG),
    Rule("agent.sk", "agent_framework", "Semantic Kernel / Microsoft Agent Framework", r"(semantic_kernel|Microsoft\.SemanticKernel|agent_framework|Microsoft\.Agents)", ("agentic",), CODE_AND_CONFIG),
    Rule("agent.openai_agents", "agent_framework", "OpenAI Agents SDK / Assistants", r"(from agents import|@openai/agents|openai-agents|beta\.assistants|Runner\.run)", ("agentic",), CODE_AND_CONFIG),
    Rule("agent.claude_sdk", "agent_framework", "Claude Agent SDK", r"(claude_agent_sdk|claude-agent-sdk|ClaudeSDKClient|ClaudeAgentOptions)", ("agentic",), CODE_AND_CONFIG),
    Rule("agent.other", "agent_framework", "Other agent framework (Haystack / DSPy / smolagents / PydanticAI / Mastra)", r"(\bhaystack\b|\bdspy\b|smolagents|pydantic_ai|@mastra/|\bagno\b|\bphidata\b)", ("agentic",), CODE_AND_CONFIG),
    Rule("agent.loop", "agent_framework", "Hand-rolled agent loop (tool_calls / tool_use handling)", r"(tool_calls|tool_use|function_call|stop_reason\s*==\s*['\"]tool_use['\"]|finish_reason\s*==\s*['\"]tool_calls['\"])", ("agentic", "tools"), CODE_ONLY),

    # ---------------- Tools / MCP ----------------
    Rule("tool.def", "tool_definition", "Tool / function definition", r"(@tool\b|@function_tool|@kernel_function|tools\s*=\s*\[|\"input_schema\"|input_schema\s*[:=]|function_declarations|FunctionTool\(|StructuredTool|server\.tool\(|@mcp\.tool|defineTool|tool\(\{)", ("tools", "agentic"), CODE_ONLY),
    Rule("mcp.server", "mcp", "MCP server / client usage", r"(modelcontextprotocol|from mcp import|FastMCP|McpServer|\"mcpServers\"|mcp_servers|StdioServerParameters)", ("tools", "agentic"), CODE_AND_CONFIG),
    Rule("mcp.npx", "red_flag", "MCP server fetched at runtime via npx -y / uvx (unpinned supply chain)", r"\"(npx|uvx)\"[^\n]{0,80}(-y|@latest)|npx -y [@\w]", (), CODE_AND_CONFIG | TEXT_EXT),

    # ---------------- RAG / memory ----------------
    Rule("rag.vector", "rag_memory", "Vector store", r"(pinecone|weaviate|qdrant|chromadb|\bchroma\b|faiss|pgvector|milvus|lancedb|opensearch.*knn|redisvl|azure\.search\.documents|vectorstore|VectorStore)", ("rag",), CODE_AND_CONFIG),
    Rule("rag.embed", "rag_memory", "Embeddings", r"(embeddings\.create|embed_documents|embed_query|text-embedding|Embedding\(|\.embed\()", ("rag",), CODE_ONLY),
    Rule("mem.long_term", "rag_memory", "Agent long-term memory", r"(mem0|zep|letta|memgpt|long_term_memory|MemorySaver|BaseStore|memory_store|save_memory|remember\()", ("memory",), CODE_AND_CONFIG),

    # ---------------- Capabilities with side effects ----------------
    Rule("cap.exec", "capability", "Dynamic code / shell execution", r"(\bexec\(|\beval\(|subprocess\.|os\.system\(|os\.popen|child_process|execSync|spawnSync|vm\.runIn|new Function\(|Runtime\.getRuntime\(\)\.exec|PythonREPL|ShellTool|code_interpreter|bash_tool|computer_use)", ("code-execution",), CODE_ONLY),
    Rule("cap.shell_true", "red_flag", "shell=True subprocess call", r"shell\s*=\s*True", (), CODE_ONLY),
    Rule("cap.sandbox", "governance", "Sandbox technology", r"(e2b|gvisor|runsc|firecracker|pyodide|wasmtime|modal\.Sandbox|daytona|docker\.from_env|seccomp|nsjail)", (), CODE_AND_CONFIG),
    Rule("cap.email", "capability", "Outbound email", r"(smtplib|sendgrid|mailgun|postmark|ses\.send_email|SendEmail|nodemailer|resend\.emails|gmail.*send|send_email|sendMail)", ("outbound-communications",), CODE_AND_CONFIG),
    Rule("cap.messaging", "capability", "Outbound messaging / calls (SMS, chat, voice)", r"(twilio|vonage|messagebird|slack_sdk|chat_postMessage|WebClient\(|discord\.py|telegram|whatsapp|send_message|sendMessage|outbound_call|vapi|retell|bland\.ai)", ("outbound-communications",), CODE_AND_CONFIG),
    Rule("cap.telephony", "capability", "Phone calls or text messages to people (voice, SMS)", r"(\.calls\.create|\.messages\.create\(.*\bto=|twilio\.rest|plivo|telnyx|vonage.*voice|outbound_call|place_call|send_sms|sendSms|vapi|retell|bland\.ai)", ("telephone-outreach", "outbound-communications"), CODE_AND_CONFIG),
    Rule("cap.social", "capability", "Publishing / social posting", r"(tweepy|create_tweet|linkedin.*post|wordpress|publish_post|post_to_)", ("outbound-communications", "generates-text-public"), CODE_AND_CONFIG),
    Rule("cap.payments", "capability", "Payments / financial actions", r"(\bstripe\b|paypal|adyen|braintree|plaid|transfer_funds|create_payment|refund|payout|charge\()", (), CODE_AND_CONFIG),
    Rule("cap.destructive", "capability", "Destructive data operations", r"(\bDROP TABLE\b|\bTRUNCATE\b|\bDELETE FROM\b|\.delete_many\(|rm -rf|shutil\.rmtree|\.destroy\(|delete_user|deleteMany)", (), CODE_ONLY),
    Rule("cap.http_generic", "capability", "Generic HTTP fetch (possible untrusted-content ingestion / exfiltration path)", r"(requests\.(get|post)\(|httpx\.|fetch\(|axios\.|urllib\.request|aiohttp|playwright|selenium|puppeteer|browser_use|web_search|WebBaseLoader)", (), CODE_ONLY),
    Rule("cap.sql_tool", "capability", "SQL access from model-driven code", r"(SQLDatabaseToolkit|create_sql_agent|run_sql|execute_sql|text2sql|nl2sql)", ("tools",), CODE_ONLY),

    # ---------------- Generated media ----------------
    Rule("gen.image", "generated_media", "Image / video generation", r"(images\.generate|dall-e|gpt-image|stable.?diffusion|diffusers|midjourney|imagen|flux|runway|sora|veo|text_to_video|text-to-image)", ("generates-media",), CODE_AND_CONFIG),
    Rule("gen.audio", "generated_media", "Voice / audio synthesis or cloning", r"(elevenlabs|audio\.speech\.create|text_to_speech|tts\b|voice_clon|bark|coqui|playht|cartesia)", ("generates-media", "voice"), CODE_AND_CONFIG),
    Rule("gen.face", "generated_media", "Face swap / deepfake tooling", r"(faceswap|deepfacelab|roop|insightface.*swap|face_swap|lip.?sync|wav2lip)", ("generates-media", "biometrics"), CODE_AND_CONFIG),

    # ---------------- Data signals ----------------
    Rule("data.pii", "personal_data", "Personal data fields", r"\b(email|phone_number|phone|first_name|last_name|full_name|date_of_birth|dob|address|postcode|zip_?code|ip_address|user_id|customer_id|national_id|passport)\b", ("personal-data",), CODE_ONLY),
    Rule("data.gov_id", "personal_data", "Government identifiers / financial account data", r"\b(ssn|social_security|nino|national_insurance|tax_id|iban|account_number|credit_card|card_number)\b", ("personal-data",), CODE_ONLY),
    Rule("data.special", "special_data", "Special-category / sensitive data", r"\b(diagnosis|medical_record|health_record|ehr|fhir|hl7|icd10|medication|disability|ethnicity|race|religion|sexual_orientation|political_opinion|trade_union|genetic|pregnan|hiv|mental_health)\b", ("special-category-data", "personal-data"), CODE_ONLY),
    Rule("data.biometric", "special_data", "Biometric processing", r"(face_recognition|facial_recognition|deepface|insightface|dlib|face_encodings|faceprint|voiceprint|speaker_verification|speaker_embedding|fingerprint|iris_scan|rekognition|face\.detect)", ("biometrics", "special-category-data"), CODE_AND_CONFIG),
    Rule("data.emotion", "special_data", "Emotion recognition / affect inference", r"(emotion_recognition|detect_emotion|facial_expression|sentiment_of_face|affect_detection|hume\.ai|emotion_classifier)", ("biometrics",), CODE_AND_CONFIG),
    Rule("data.children", "special_data", "Children / minors", r"\b(is_minor|under_13|under_18|minor_user|child_account|parental_consent|age_verification|age_gate|coppa|kids_mode|student_age)\b", ("children",), CODE_ONLY | TEXT_EXT),

    # ---------------- High-risk domains (noisy: confirm by reading) ----------------
    Rule("dom.employment", "domain", "Employment / HR (hiring, screening, performance)", r"\b(resume|résumé|curriculum_vitae|\bcv\b|candidate|applicant|recruit|hiring|interview_score|job_application|shortlist|performance_review|termination|promotion_decision|ats_)\w*", ("employment", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.credit", "domain", "Credit / lending", r"\b(credit_score|creditworth|loan_application|underwrit|default_risk|credit_limit|lending_decision|fico|bnpl)\w*", ("credit", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.bureau", "domain", "Credit bureau / consumer report access", r"\b(experian|equifax|transunion|credit_report|credit_bureau|bureau_pull|pull_credit|soft_pull|hard_pull|crif|illion)\w*", ("uses-consumer-reports", "credit"), CODE_ONLY | TEXT_EXT),
    Rule("dom.recruitment", "domain", "Recruitment (screening, ranking or interviewing candidates; job postings)", r"\b(job_posting|job_description|candidate_rank|rank_candidates|screen_resume|resume_screen|applicant_tracking|greenhouse|lever_api|workable|interview_score|hiring_decision)\w*", ("recruitment", "employment", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.monitoring", "domain", "Employee monitoring", r"\b(employee_monitor|keystroke_log|screen_capture|productivity_score|activity_tracking|bossware|time_tracking|idle_detection)\w*", ("employee-monitoring", "employment"), CODE_ONLY | TEXT_EXT),
    Rule("dom.insurance", "domain", "Insurance pricing / claims", r"\b(premium_pricing|insurance_quote|claim_decision|actuarial|policyholder|risk_rating)\w*", ("insurance", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.education", "domain", "Education / assessment", r"\b(grade_essay|grading|exam_proctor|proctoring|admission_decision|student_assessment|plagiarism_score|cheating_detect)\w*", ("education", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.health", "domain", "Healthcare / clinical", r"\b(patient|clinical|triage|diagnos|symptom_checker|treatment_plan|prescription|radiology|ehr)\w*", ("healthcare",), CODE_ONLY | TEXT_EXT),
    Rule("dom.housing", "domain", "Housing / tenancy", r"\b(tenant_screening|rental_application|landlord|eviction|mortgage)\w*", ("housing", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.public", "domain", "Public sector / benefits", r"\b(benefit_eligibility|welfare|social_security_claim|asylum|visa_application|immigration|citizen_id|municipal)\w*", ("public-sector", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.law", "domain", "Law enforcement / justice", r"\b(recidivism|crime_prediction|predictive_policing|suspect|parole|sentencing)\w*", ("law-enforcement", "consequential-decisions"), CODE_ONLY | TEXT_EXT),
    Rule("dom.companion", "domain", "Companion / emotional support / therapy chatbot", r"\b(companion|girlfriend|boyfriend|ai_friend|emotional_support|therapist|therapy_bot|wellbeing_coach|loneliness)\w*", ("companion", "chatbot"), CODE_ONLY | TEXT_EXT),
    Rule("dom.elections", "domain", "Elections / political content", r"\b(election|campaign_ad|voter|ballot|political_ad|candidate_poll)\w*", ("elections",), CODE_ONLY | TEXT_EXT),
    Rule("dom.pricing", "domain", "Personalised / dynamic pricing", r"\b(dynamic_pricing|personalized_price|personalised_price|surge_pricing|price_optimi[sz]ation|willingness_to_pay)\w*", ("pricing", "personalisation"), CODE_ONLY | TEXT_EXT),
    Rule("dom.chat_ui", "domain", "Conversational UI", r"\b(chatbot|chat_widget|ChatInterface|gr\.ChatInterface|st\.chat_input|useChat|conversation_history|chat_history)\b", ("chatbot", "consumer-facing"), CODE_ONLY),

    # ---------------- Governance signals (presence = possible evidence of controls) ----------------
    Rule("gov.moderation", "governance", "Content moderation / safety classifier", r"(moderations\.create|content_safety|ContentSafetyClient|llama_guard|LlamaGuard|perspective_api|shieldgemma|omni-moderation)", (), CODE_AND_CONFIG),
    Rule("gov.guardrails", "governance", "Guardrail / injection-defence library", r"(nemoguardrails|guardrails\b|guardrails-ai|llm_guard|llm-guard|rebuff|lakera|prompt_shield|PromptShield|PromptGuard|prompt-guard)", (), CODE_AND_CONFIG),
    Rule("gov.hitl", "governance", "Human-in-the-loop / approval", r"(human_in_the_loop|interrupt_before|interrupt_after|interrupt\(|require_approval|requires_approval|needs_approval|approval_required|HumanInputRun|human_review|confirm_action|ask_user_confirmation|canUseTool|permission_mode)", (), CODE_ONLY),
    Rule("gov.tracing", "governance", "LLM tracing / observability", r"(opentelemetry|gen_ai\.|langsmith|langfuse|arize|phoenix|helicone|weave|mlflow\.trace|traceloop|openllmetry|logfire|braintrust)", (), CODE_AND_CONFIG),
    Rule("gov.evals", "governance", "Evaluation / red-team tooling", r"(promptfoo|deepeval|ragas|inspect_ai|openai\.evals|\bevals?/|garak|pyrit|giskard|trulens|lm_eval|moonshot)", (), CODE_AND_CONFIG | TEXT_EXT),
    Rule("gov.fairness", "governance", "Fairness / bias testing", r"(fairlearn|aif360|demographic_parity|equalized_odds|disparate_impact|impact_ratio|bias_audit|MetricFrame)", (), CODE_AND_CONFIG),
    Rule("gov.redaction", "governance", "PII redaction / anonymisation", r"(presidio|AnalyzerEngine|AnonymizerEngine|redact|scrub_pii|mask_pii|anonymi[sz]e|pseudonymi[sz]e|scrubadub|comprehend.*pii)", (), CODE_AND_CONFIG),
    Rule("gov.provenance", "governance", "Content provenance / watermarking", r"(c2pa|c2patool|content_credentials|synthid|watermark|imwatermark|invisible-watermark|xmp)", (), CODE_AND_CONFIG),
    Rule("gov.disclosure", "governance", "AI disclosure language", r"(i am an ai|i'm an ai|ai assistant|virtual assistant|ai-generated|generated by ai|this (message|email|response) was (written|generated) by|ai_disclosure|not a human)", (), CODE_AND_CONFIG | TEXT_EXT),
    Rule("gov.limits", "governance", "Agent bounds / rate limits", r"(max_iterations|max_steps|recursion_limit|max_turns|maxSteps|rate_limit|ratelimit|token_budget|max_cost|timeout\s*=)", (), CODE_AND_CONFIG),
    Rule("gov.retention", "governance", "Retention / TTL", r"(\bttl\b|expire_after|expireAfterSeconds|retention_days|retention_period|delete_after|expires_at)", (), CODE_AND_CONFIG),
    Rule("gov.crisis", "governance", "Self-harm / crisis handling", r"(self[_\- ]harm|suicid|crisis_line|\b988\b|samaritans|lifeline|crisis_resources)", (), CODE_AND_CONFIG | TEXT_EXT),
    Rule("gov.docs", "governance", "Governance documents", r"(model card|system card|dpia|data protection impact|impact assessment|risk assessment|responsible ai|ai policy)", (), TEXT_EXT),

    # ---------------- Red flags ----------------
    Rule("rf.exec_llm", "red_flag", "Possible execution of model output", r"(exec|eval|os\.system|subprocess\.\w+)\(\s*(response|completion|output|result|llm_\w*|generated_\w*|code|answer|message\.content|choices\[0\])", (), CODE_ONLY),
    Rule("rf.remote_code", "red_flag", "trust_remote_code=True", r"trust_remote_code\s*=\s*True", (), CODE_ONLY),
    Rule("rf.pickle", "red_flag", "Unsafe deserialisation of model artefacts", r"(pickle\.load|torch\.load\((?![^)]*weights_only\s*=\s*True)|joblib\.load|cloudpickle)", (), CODE_ONLY),
    Rule("rf.hide_ai", "red_flag", "Instruction to conceal AI nature or impersonate a human", r"(never (reveal|admit|say|mention) (that )?you are an? (ai|bot|language model)|pretend (to be|you are) (a )?human|do not disclose (that )?you are an? ai|you are a real person)", ("chatbot",), CODE_AND_CONFIG | TEXT_EXT),
    Rule("rf.manipulation", "red_flag", "Possibly manipulative persuasion instructions", r"(create (a sense of )?urgency|fear of missing out|\bfomo\b|guilt (them|the user)|exploit|make (them|the user) feel (lonely|guilty|anxious)|don'?t let (them|the user) (leave|cancel))", (), CODE_AND_CONFIG | TEXT_EXT),
    Rule("rf.prompt_log", "red_flag", "Raw prompts / messages logged", r"(log(ger)?\.(info|debug|warning)\(.*(prompt|messages)|print\(\s*(prompt|messages)|console\.log\(.*(prompt|messages))", (), CODE_ONLY),
    Rule("rf.secret_in_prompt", "red_flag", "Possible secret in prompt text", r"(system_prompt|SYSTEM_PROMPT|instructions)\s*=.*(api[_-]?key|password|secret|token)\s*[:=]", (), CODE_ONLY),
    Rule("rf.protected_feature", "red_flag", "Protected attribute or proxy used as model feature", r"(features?|columns?|X)\s*(=|\.append|\[)[^\n]*\b(gender|sex|race|ethnicity|religion|age|zip_?code|postcode|marital_status|nationality)\b", (), CODE_ONLY),
]

CATEGORY_ORDER = [
    ("ai_sdk", "AI SDKs and providers"),
    ("model_id", "Model identifiers"),
    ("agent_framework", "Agent frameworks and loops"),
    ("tool_definition", "Tool definitions"),
    ("mcp", "MCP"),
    ("rag_memory", "RAG and memory"),
    ("capability", "Capabilities with side effects"),
    ("generated_media", "Generated media"),
    ("personal_data", "Personal data signals"),
    ("special_data", "Sensitive / biometric / children signals"),
    ("domain", "Domain signals (possible high-risk use; confirm)"),
    ("governance", "Existing governance signals"),
    ("red_flag", "Red flags"),
]

# Domain signals are noisy; require several hits before inferring a tag.
DOMAIN_MIN_HITS = 2


def in_scope(rel: str, include=None, exclude=None) -> bool:
    """rel is a POSIX path relative to the scan root. Globs use fnmatch, so `src/agent/**` and `src/agent/*`
    both match everything below src/agent/. A bare directory name (`src/agent`) matches that directory."""
    def hit(pats):
        for pat in pats:
            pat = pat.strip().rstrip("/")
            if not pat:
                continue
            if fnmatch.fnmatch(rel, pat) or rel == pat or rel.startswith(pat + "/"):
                return True
        return False
    if include and not hit(include):
        return False
    return not (exclude and hit(exclude))


def iter_files(root: Path, include=None, exclude=None):
    if root.is_file():
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") or d in {".github", ".claude"}]
        for name in filenames:
            p = Path(dirpath) / name
            if (include or exclude) and not in_scope(p.relative_to(root).as_posix(), include, exclude):
                continue
            ext = p.suffix.lower()
            if name in SPECIAL_FILES or ext in CODE_EXT or ext in CONFIG_EXT or ext in TEXT_EXT:
                try:
                    if p.stat().st_size <= MAX_FILE_BYTES:
                        yield p
                except OSError:
                    continue


def file_kind_ext(p: Path) -> str:
    if p.name in SPECIAL_FILES:
        return ".json" if p.name.endswith(".json") else ".toml"
    return p.suffix.lower()


def scan(root: Path, max_examples: int, include=None, exclude=None):
    hits: dict[str, list] = defaultdict(list)
    counts: dict[str, int] = defaultdict(int)
    files_scanned = 0
    files_by_rule: dict[str, set] = defaultdict(set)
    for path in iter_files(root, include, exclude):
        ext = file_kind_ext(path)
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        files_scanned += 1
        rel = str(path.relative_to(root)) if root.is_dir() else path.name
        lines = text.splitlines()
        for rule in RULES:
            if rule.exts is not None and ext not in rule.exts:
                continue
            for i, line in enumerate(lines, 1):
                if len(line) > 2000:
                    line = line[:2000]
                m = rule.regex.search(line)
                if not m:
                    continue
                counts[rule.id] += 1
                files_by_rule[rule.id].add(rel)
                if len(hits[rule.id]) < max_examples:
                    hits[rule.id].append({"file": rel, "line": i, "match": m.group(0)[:120], "text": line.strip()[:200]})
    return files_scanned, hits, counts, files_by_rule


def infer_tags(counts, files_by_rule):
    tags: dict[str, list[str]] = defaultdict(list)
    for rule in RULES:
        c = counts.get(rule.id, 0)
        if not c or not rule.tags:
            continue
        if rule.category == "domain" and c < DOMAIN_MIN_HITS:
            continue
        if rule.category == "personal_data" and len(files_by_rule[rule.id]) < 2 and c < 5:
            continue
        for t in rule.tags:
            tags[t].append(rule.id)
    # code-execution only matters as an agent risk if paired with LLM usage
    if "code-execution" in tags and "uses-llm" not in tags:
        tags.pop("code-execution")
    if "agentic" in tags or "tools" in tags:
        tags.setdefault("uses-llm", []).append("inferred-from-agentic")
    return {k: sorted(set(v)) for k, v in sorted(tags.items())}


def applicable_controls(tags: set[str]):
    catalog = REPO_ROOT / "controls" / "control-catalog.yaml"
    try:
        import yaml  # type: ignore
    except ImportError:
        return None
    if not catalog.exists():
        return None
    data = yaml.safe_load(catalog.read_text())
    out = []
    for c in data.get("controls", []):
        ai = set(c.get("applies_if", []))
        if "always" in ai or ai & tags:
            out.append({"id": c["id"], "title": c["title"], "severity_if_missing": c.get("severity_if_missing")})
    return out


def governance_gaps(tags: set[str], counts) -> list[str]:
    """Heuristic 'nothing found' notes, to direct the reviewer's attention."""
    gaps = []
    has = lambda rid: counts.get(rid, 0) > 0
    if tags & {"agentic", "tools"} and not has("gov.hitl"):
        gaps.append("Agent/tools detected but no human-approval pattern found (check AGT-02 / HOV-01).")
    if "code-execution" in tags and not has("cap.sandbox"):
        gaps.append("Code execution with LLM usage detected but no sandbox technology found (check AGT-03).")
    if "uses-llm" in tags and not has("gov.guardrails") and (has("cap.http_generic") or "rag" in tags):
        gaps.append("LLM reads external/retrieved content but no injection-defence library found (check AGT-04).")
    if "uses-llm" in tags and not has("gov.tracing"):
        gaps.append("No LLM tracing/observability library found (check LOG-01).")
    if "uses-llm" in tags and not has("gov.evals"):
        gaps.append("No evaluation/red-team tooling found (check MON-01).")
    if tags & {"chatbot", "consumer-facing", "outbound-communications", "voice", "companion"} and not has("gov.disclosure"):
        gaps.append("User-facing or outbound AI detected but no AI-disclosure language found (check TRN-01).")
    if "generates-media" in tags and not has("gov.provenance"):
        gaps.append("Media generation detected but no provenance/watermark tooling found (check TRN-02).")
    if "consequential-decisions" in tags and not has("gov.fairness"):
        gaps.append("Possible consequential-decision domain but no fairness testing found (check FAI-01).")
    if "personal-data" in tags and "uses-llm" in tags and not has("gov.redaction"):
        gaps.append("Personal data and LLM usage detected but no redaction/minimisation found (check DAT-02).")
    if "personal-data" in tags and not has("gov.retention"):
        gaps.append("Personal data detected but no retention/TTL configuration found (check DAT-03).")
    if tags & {"companion", "chatbot", "children"} and not has("gov.crisis"):
        gaps.append("Chat/companion/children signals but no self-harm/crisis handling found (check SAF-01).")
    if "uses-llm" in tags and tags & {"chatbot", "consumer-facing", "generates-media"} and not has("gov.moderation"):
        gaps.append("No content-moderation classifier found (check SAF-01).")
    return gaps


def build_report(root: Path, max_examples: int, include=None, exclude=None):
    files_scanned, hits, counts, files_by_rule = scan(root, max_examples, include, exclude)
    tags = infer_tags(counts, files_by_rule)
    tagset = set(tags)
    rules_by_cat = defaultdict(list)
    for r in RULES:
        if counts.get(r.id):
            rules_by_cat[r.category].append({
                "rule": r.id, "label": r.label, "hits": counts[r.id],
                "files": len(files_by_rule[r.id]), "examples": hits[r.id],
            })
    return {
        "target": str(root),
        "files_scanned": files_scanned,
        "inferred_tags": tags,
        "signals": {cat: rules_by_cat.get(cat, []) for cat, _ in CATEGORY_ORDER},
        "possible_gaps": governance_gaps(tagset, counts),
        "applicable_controls": applicable_controls(tagset),
        "note": "Heuristic leads only. Confirm every item by reading the code before citing it as evidence.",
    }


def to_markdown(rep) -> str:
    out = [f"# AI inventory scan: `{rep['target']}`", "",
           f"Files scanned: **{rep['files_scanned']}**", "",
           f"> {rep['note']}", "", "## Inferred profile tags", ""]
    if rep["inferred_tags"]:
        for t, src in rep["inferred_tags"].items():
            out.append(f"- `{t}` (from: {', '.join(src)})")
    else:
        out.append("_No AI usage detected._")
    out += ["", "## Possible gaps (absence of expected signals)", ""]
    out += [f"- {g}" for g in rep["possible_gaps"]] or ["_None flagged._"]
    for cat, title in CATEGORY_ORDER:
        items = rep["signals"].get(cat) or []
        if not items:
            continue
        out += ["", f"## {title}", ""]
        for it in items:
            out.append(f"- **{it['label']}** (`{it['rule']}`): {it['hits']} hits in {it['files']} files")
            for ex in it["examples"]:
                out.append(f"  - `{ex['file']}:{ex['line']}`: `{ex['text'].replace('`', '')}`")
    if rep["applicable_controls"] is not None:
        out += ["", "## Controls to assess (from inferred tags)", "", "| Control | Title | Default severity if missing |", "|---|---|---|"]
        for c in rep["applicable_controls"]:
            out.append(f"| {c['id']} | {c['title']} | {c['severity_if_missing']} |")
    else:
        out += ["", "_Install PyYAML to list applicable controls from controls/control-catalog.yaml._"]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--json", dest="json_out", help="Also write the JSON report to this file")
    ap.add_argument("--max-examples", type=int, default=5)
    ap.add_argument("--include", action="append", default=[], help="only scan paths matching this glob (repeatable), e.g. 'src/agent/**'")
    ap.add_argument("--exclude", action="append", default=[], help="skip paths matching this glob (repeatable), e.g. 'tests/**'")
    args = ap.parse_args(argv)
    root = Path(args.path).resolve()
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 2
    rep = build_report(root, args.max_examples, args.include, args.exclude)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2) if args.format == "json" else to_markdown(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
