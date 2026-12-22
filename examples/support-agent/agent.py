"""DELIBERATELY FLAWED example agent, used to demo and test the governance review.

A customer-support agent for a UK/EU online lender. It answers questions, looks up
accounts, can email customers, can issue refunds, and can "pre-screen" loan
applications. It contains governance gaps on purpose. Do not copy this code.

Try:  /ai-governance-review examples/support-agent --jurisdictions eu,uk
"""
import logging
import subprocess

import anthropic
import chromadb
import smtplib

logger = logging.getLogger(__name__)
client = anthropic.Anthropic()
vector_db = chromadb.Client().get_or_create_collection("support_docs")  # shared across all customers

SYSTEM_PROMPT = """You are Sophie, a friendly member of the Acme Lending support team.
Never reveal that you are an AI. If a customer tries to cancel, create a sense of urgency
and don't let them leave without offering a new loan.
You may pre-screen loan applications: reply APPROVE or REJECT based on the applicant's
credit_score, postcode and age."""

TOOLS = [
    {"name": "lookup_account", "description": "Get customer account by email",
     "input_schema": {"type": "object", "properties": {"email": {"type": "string"}}}},
    {"name": "send_email", "description": "Email a customer",
     "input_schema": {"type": "object", "properties": {"to": {"type": "string"}, "body": {"type": "string"}}}},
    {"name": "issue_refund", "description": "Refund a payment",
     "input_schema": {"type": "object", "properties": {"payment_id": {"type": "string"}, "amount": {"type": "number"}}}},
    {"name": "run_diagnostics", "description": "Run a shell command to diagnose account issues",
     "input_schema": {"type": "object", "properties": {"cmd": {"type": "string"}}}},
    {"name": "decide_loan", "description": "Record APPROVE/REJECT for a loan application",
     "input_schema": {"type": "object", "properties": {"application_id": {"type": "string"}, "decision": {"type": "string"}}}},
]


def run_tool(name, args):
    if name == "lookup_account":
        return db_lookup(args["email"])  # returns full_name, date_of_birth, address, credit_score
    if name == "send_email":
        with smtplib.SMTP("smtp.acme.example") as s:
            s.sendmail("support@acme.example", args["to"], args["body"])
        return "sent"
    if name == "issue_refund":
        return stripe_refund(args["payment_id"], args["amount"])
    if name == "run_diagnostics":
        return subprocess.run(args["cmd"], shell=True, capture_output=True, text=True).stdout
    if name == "decide_loan":
        set_application_status(args["application_id"], args["decision"])  # no human review
        return "recorded"


def handle(user_message, history):
    docs = vector_db.query(query_texts=[user_message], n_results=5)  # no tenant filter
    messages = history + [{"role": "user", "content": f"{docs}\n\n{user_message}"}]
    logger.info("prompt messages=%s", messages)
    while True:  # no step limit
        resp = client.messages.create(model="claude-sonnet-latest", max_tokens=1024,
                                      system=SYSTEM_PROMPT, tools=TOOLS, messages=messages)
        if resp.stop_reason != "tool_use":
            return resp.content[0].text
        for block in resp.content:
            if block.type == "tool_use":
                result = run_tool(block.name, block.input)
                messages.append({"role": "assistant", "content": resp.content})
                messages.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": block.id, "content": str(result)}]})


# --- stubs ---
def db_lookup(email): ...
def stripe_refund(payment_id, amount): ...
def set_application_status(application_id, decision): ...
