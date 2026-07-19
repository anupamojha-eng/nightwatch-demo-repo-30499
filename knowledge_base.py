import json

# --- MOCK CONFLUENCE (Runbooks & Architecture) ---
CONFLUENCE_DOCS = {
    "payment-gateway": """
        ## Architecture
        The payment-gateway routes all external transactions to Stripe and PayPal. It uses a Redis cache for idempotency.
        
        ## Runbook
        - **Error Rate Spikes (> 5%)**: This service is highly sensitive to timeout misconfigurations and external API latency. If errors spike, CHECK RECENT DEPLOYS. Rollback is generally the safest first action.
        - **Redis Disconnects**: Usually self-healing. Do not page unless sustained for > 5 minutes.
    """,
    "checkout-service": """
        ## Architecture
        Orchestrates the user cart and shipping calculations. Highly memory intensive.
        
        ## Runbook
        - **Memory Leaks / High Memory**: Memory naturally climbs after new flag rollouts due to aggressive cache warming. The Kubernetes pod restarts automatically at 95% threshold. This is EXPECTED BEHAVIOR. No action needed unless crashlooping past 24 hours.
        - **Latency**: If latency > 2s, check inventory-db connection pool.
    """,
    "auth-service": """
        ## Architecture
        Handles JWT minting and validation. Backed by PostgreSQL.
        
        ## Runbook
        - **CPU Spikes**: JWT signing is CPU bound. Spikes up to 80% during morning login rushes are normal.
        - **500 Errors**: Usually indicates database connection exhaustion.
    """
}

# --- MOCK JIRA (Epics & Current Sprint) ---
JIRA_EPICS = [
    {
        "key": "ENG-402",
        "title": "Migrate Payment Gateway to Stripe V3",
        "status": "IN PROGRESS",
        "description": "We are gradually rolling out the new Stripe SDK. Watch out for increased latency or timeout drops during the rollout phase. Feature flag: `stripe_v3_rollout`."
    },
    {
        "key": "ENG-410",
        "title": "Aggressive Caching for Checkout",
        "status": "IN PROGRESS",
        "description": "To prep for Black Friday, we are warming the checkout cache aggressively. This will eat a lot of RAM but saves DB hits."
    }
]

# --- MOCK SLACK (Tribal Knowledge) ---
SLACK_HISTORY = [
    {
        "channel": "#eng-payments",
        "user": "@sarah_lead",
        "text": "Hey all, just heads up, if you mess with the connection timeout on payment-gateway, it immediately throws 500s because the downstream legacy systems can't handle fast retries. Always keep it > 10000ms."
    },
    {
        "channel": "#eng-checkout",
        "user": "@dev_dan",
        "text": "Why is checkout-service memory always sitting at 80% now? Oh right, ENG-410. I set it to auto-restart at 95%, so we can ignore memory alerts for checkout for now."
    }
]

# --- MOCK COMMITS (Git History) ---
MOCK_COMMITS = [
    # Payment Gateway
    {"repo": "payment-gateway", "commit": "c0192a", "message": "hotfix", "diff": "timeout_ms = 3000 // was 15000", "author": "junior_dev"},
    {"repo": "payment-gateway", "commit": "c0192b", "message": "bump deps", "diff": "stripe-sdk v2 -> v3", "author": "dependabot"},
    # Checkout Service
    {"repo": "checkout-service", "commit": "d9812f", "message": "update config", "diff": "ENABLE_AGGRESSIVE_CACHE = true", "author": "dev_dan"},
    {"repo": "checkout-service", "commit": "d9813a", "message": "tweak k8s limits", "diff": "memory_limit: 4Gi -> 6Gi", "author": "infra_team"},
    # Auth Service
    {"repo": "auth-service", "commit": "a1129x", "message": "rotate keys", "diff": "jwt_secret updated", "author": "sec_ops"}
]

def retrieve_context(repo: str, alert_text: str) -> str:
    """
    Simulates a RAG retrieval step. Pulls relevant data from all mock sources based on the repo and alert keywords.
    """
    context_chunks = []
    
    # 1. Confluence
    if repo in CONFLUENCE_DOCS:
        context_chunks.append(f"--- CONFLUENCE RUNBOOK ({repo}) ---\n{CONFLUENCE_DOCS[repo]}")
        
    # 2. Jira
    relevant_jiras = [j for j in JIRA_EPICS if repo.split('-')[0] in j['title'].lower() or repo.split('-')[0] in j['description'].lower()]
    if relevant_jiras:
        context_chunks.append("--- JIRA EPICS ---")
        for j in relevant_jiras:
            context_chunks.append(f"[{j['key']}] {j['title']} ({j['status']}): {j['description']}")
            
    # 3. Slack
    relevant_slack = [s for s in SLACK_HISTORY if repo in s['text'] or repo.split('-')[0] in s['channel']]
    if relevant_slack:
        context_chunks.append("--- SLACK HISTORY (Tribal Knowledge) ---")
        for s in relevant_slack:
            context_chunks.append(f"{s['channel']} | {s['user']}: {s['text']}")
            
    # 4. Commits
    relevant_commits = [c for c in MOCK_COMMITS if c['repo'] == repo]
    if relevant_commits:
        context_chunks.append("--- RECENT COMMITS ---")
        for c in relevant_commits:
            context_chunks.append(f"[{c['commit']}] {c['author']}: {c['message']} -> {c['diff']}")
            
    return "\n\n".join(context_chunks)
