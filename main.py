"""
Nightwatch - Agentic on-call triage + operational knowledge system
Paste this into Replit. Requires: pip install google-genai

Set your GEMINI_API_KEY as an environment variable / Replit secret.
"""

import os
import sys
import json
from google import genai

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    print("Error: Gemini client not initialized. Make sure GEMINI_API_KEY is set in your environment.")
    sys.exit(1)

client = genai.Client(api_key=api_key)
MODEL = "gemini-2.5-flash"  # cheap/fast tier
MODEL_EXPENSIVE = "gemini-2.5-pro"  # capable/expensive tier

SYSTEM_PROMPT = """You are an on-call and cross-team support assistant for a software engineering team called Nightwatch. You have access to retrieved context including git commit history, architecture documentation, past incident reports, and runbooks.

Always reason step by step before giving a conclusion. Always cite the specific source document or commit you're basing your reasoning on. Never speculate beyond what the provided context supports. If the context is insufficient to reach a confident conclusion, say so explicitly rather than guessing.

Output your response as structured JSON with these fields:
- diagnosis
- confidence (a score from 0 to 1)
- recommended_action
- escalate_to_human (true or false)
- reasoning_trace (a list of step-by-step reasoning points, each citing its source)

Operate at zero temperature. Prioritize accuracy and traceability over fluency."""

RUNBOOKS = {
    "payment-gateway": "If error rate spikes, check recent deploys first. This service is sensitive to timeout misconfigurations. Rollback is generally the safest first action.",
    "checkout-service": "Checkout service memory naturally climbs after new flag rollouts due to cache warming. Restarts automatically at 95% threshold. This is expected behavior, no action needed unless sustained past 24 hours."
}

# track which task "types" we've seen before, for the model-stepdown demo
_seen_task_types = set()
_token_log = []
_decision_log = []  # full observability trace, one entry per triage decision


def load_commits(path="mock_commits_1000.json", repo_filter=None):
    with open(path) as f:
        commits = json.load(f)
    if repo_filter:
        commits = [c for c in commits if c["repo"] in repo_filter]
    return commits


def call_gemini(prompt, model, label):
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0,
            "response_mime_type": "application/json",
        },
    )
    usage = response.usage_metadata
    _token_log.append({
        "label": label,
        "model": model,
        "input_tokens": usage.prompt_token_count if usage else 0,
        "output_tokens": usage.candidates_token_count if usage else 0,
    })
    return response.text


def triage_incident(alert_text, repo, task_type):
    """
    Runs an incoming alert through the triage pipeline.
    task_type is something like 'payment_gateway_timeout_spike' -
    used to decide which model tier to route to (the cost-stepdown demo).
    """
    relevant_commits = [c for c in load_commits(repo_filter=[repo])][:8]
    runbook = RUNBOOKS.get(repo, "No runbook available.")

    context_block = json.dumps(relevant_commits, indent=2)

    prompt = f"""INCOMING ALERT:
{alert_text}

RELEVANT RUNBOOK ({repo}):
{runbook}

RELEVANT RECENT COMMITS (retrieved from knowledge base):
{context_block}

Diagnose this alert using the context above. Cite specific commit_ids or the runbook where relevant."""

    # model stepdown logic: first time we see this task type -> expensive model,
    # after that -> cheap model (simulates "learned the pattern")
    if task_type in _seen_task_types:
        model = MODEL
        tier = "cheap (pattern recognized from prior run)"
    else:
        model = MODEL_EXPENSIVE
        tier = "expensive (first time seeing this task type)"
        _seen_task_types.add(task_type)

    raw = call_gemini(prompt, model, label=task_type)
    print(f"\n[MODEL TIER USED]: {tier}")
    try:
        verdict = json.loads(raw)
    except json.JSONDecodeError:
        verdict = {"raw_response": raw}

    # OBSERVABILITY: log the full decision trace, not just the final answer
    _decision_log.append({
        "task_type": task_type,
        "repo": repo,
        "alert_text": alert_text,
        "context_sources_used": [c["commit_id"] for c in relevant_commits] + [f"runbook:{repo}"],
        "model_tier": tier,
        "model_used": model,
        "verdict": verdict,
        "reasoning_trace": verdict.get("reasoning_trace"),
        "escalate_to_human": verdict.get("escalate_to_human"),
        "confidence": verdict.get("confidence"),
    })
    return verdict


def print_observability_report():
    """Prints the full decision-by-decision trace: what was retrieved, which
    model tier handled it, what it concluded, and why. This is the piece that
    proves nothing here is a black box."""
    print("\n" + "=" * 60)
    print("OBSERVABILITY REPORT — full decision trace")
    print("=" * 60)
    for i, entry in enumerate(_decision_log, 1):
        print(f"\nDecision {i}: {entry['task_type']}")
        print(f"  Alert: {entry['alert_text']}")
        print(f"  Sources cited: {entry['context_sources_used']}")
        print(f"  Model tier: {entry['model_tier']}")
        print(f"  Confidence: {entry['confidence']}")
        print(f"  Escalated to human: {entry['escalate_to_human']}")
        print(f"  Reasoning trace:")
        for step in (entry['reasoning_trace'] or []):
            print(f"    - {step}")


def print_token_report():
    print("\n--- TOKEN / COST REPORT ---")
    for entry in _token_log:
        print(entry)


import sys

if __name__ == "__main__":
    # DEMO SCRIPT - run this live

    print("=== INCIDENT 1: payment-gateway error spike (should ESCALATE) ===")
    result1 = triage_incident(
        alert_text="payment-gateway service, error rate spike, 500 errors up 400% over the last 10 minutes",
        repo="payment-gateway",
        task_type="payment_gateway_error_spike",
    )
    print(json.dumps(result1, indent=2))

    print("\n=== INCIDENT 2: checkout-service memory climb (should AUTO-RESOLVE) ===")
    result2 = triage_incident(
        alert_text="checkout-service, memory usage at 85%, trending upward slowly over 6 hours",
        repo="checkout-service",
        task_type="checkout_service_memory_climb",
    )
    print(json.dumps(result2, indent=2))

    print("\n=== INCIDENT 3: SAME payment-gateway alert type recurring (should route to CHEAP model) ===")
    result3 = triage_incident(
        alert_text="payment-gateway service, error rate spike again, 500 errors up 350% over the last 8 minutes",
        repo="payment-gateway",
        task_type="payment_gateway_error_spike",  # same task_type as incident 1 -> triggers cheap tier
    )
    print(json.dumps(result3, indent=2))

    print_token_report()
    print_observability_report()
