import asyncio
import random
import uuid

# A mix of noise and actionable alerts
SIMULATED_EVENTS = [
    {"repo": "auth-service", "text": "auth-service CPU spiked to 65% for 1 minute then recovered."},
    {"repo": "payment-gateway", "text": "payment-gateway service, error rate spike, 500 errors up 400% over the last 10 minutes."},
    {"repo": "checkout-service", "text": "checkout-service, memory usage at 85%, trending upward slowly over 6 hours."},
    {"repo": "auth-service", "text": "Slack: @dev_dan 'auth-service taking 200ms longer to respond right now, anyone know why?'"},
    {"repo": "inventory-db", "text": "inventory-db connections nearing 80% capacity."},
    # We repeat the checkout memory one to simulate the agent learning it as a skill later
    {"repo": "checkout-service", "text": "checkout-service, memory usage at 85%, trending upward slowly over 6 hours."},
]

async def generate_events(queue: asyncio.Queue):
    """
    Simulates a continuous stream of alerts and noise pushing into a queue.
    """
    await asyncio.sleep(2) # Initial delay for UI to load
    
    for event in SIMULATED_EVENTS:
        event_id = str(uuid.uuid4())[:8]
        await queue.put({"id": event_id, "repo": event["repo"], "text": event["text"]})
        # Wait a random time between alerts to simulate real life
        await asyncio.sleep(random.uniform(15, 25))
        
    # Keep it running with generic noise if it runs out
    while True:
        await asyncio.sleep(30)
        event_id = str(uuid.uuid4())[:8]
        await queue.put({"id": event_id, "repo": "system", "text": "Routine health check ping."})
