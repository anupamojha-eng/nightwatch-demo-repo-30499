import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import uvicorn

from agent_core import NightwatchAgent
from simulator import SIMULATED_EVENTS, random, uuid
from db import init_db, add_alert, update_alert, get_alerts, get_trust, record_decision, add_virtual_success, append_log

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

clients = []
agent = NightwatchAgent()
alert_queue = asyncio.Queue()

async def broadcast_sync():
    for client in clients:
        try:
            await client.send_json({"type": "sync"})
        except:
            pass

async def handle_agent_update(data):
    if data["type"] == "log":
        append_log(data["alert_id"], data["msg"])
    elif data["type"] == "proposal":
        update_alert(data["alert_id"], status="needs_approval", action=data.get("action"))
    elif data["type"] == "resolution":
        update_alert(data["alert_id"], status="resolved", action=data.get("action"))
    elif data["type"] == "observability":
        update_alert(data["alert_id"], trace=data.get("trace"), tokens=data.get("tokens"), model=data.get("model"))
    await broadcast_sync()

@app.get("/")
async def get_index():
    with open("static/index.html") as f:
        return HTMLResponse(f.read())
        
@app.get("/api/state")
async def get_state():
    return {"trust": get_trust(), "alerts": get_alerts()}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    clients.append(websocket)
    await websocket.send_json({"type": "sync"})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        clients.remove(websocket)

@app.post("/api/trust")
async def give_feedback():
    add_virtual_success()
    # Update agent's internal trust logic so it can make decisions
    agent.trust_score = get_trust() 
    await broadcast_sync()
    return {"status": "success"}

@app.post("/api/interrupt")
async def interrupt_agent():
    # Toggle stalled state
    if hasattr(agent, "is_stalled"):
        agent.is_stalled = not agent.is_stalled
    else:
        agent.interrupted = True
    return {"status": "success", "is_stalled": getattr(agent, "is_stalled", False)}

@app.post("/api/approve")
async def approve_action(req: Request):
    data = await req.json()
    alert_id = data.get("alert_id")
    action = data.get("action")
    approved = data.get("approved")
    
    if approved:
        record_decision(True)
        update_alert(alert_id, status="resolved", action=f"Human Approved: {action}")
    else:
        record_decision(False)
        update_alert(alert_id, status="resolved", action=f"Human Rejected.")
        
    # Keep agent synced with DB trust
    agent.trust_score = get_trust()
    await broadcast_sync()
    return {"status": "success"}

async def process_queue():
    while True:
        alert = await alert_queue.get()
        
        # Agent natively emits logs, proposal, resolution, observability to the callback
        await agent.process_alert(alert["id"], alert["repo"], alert["text"], handle_agent_update)
        
        # Make sure agent trust stays synced
        agent.trust_score = get_trust()

async def run_simulator():
    # Wait 2 seconds before first alert so UI has time to load
    await asyncio.sleep(2)
    while True:
        while getattr(agent, "is_stalled", False):
            await asyncio.sleep(1)
        # Select random event
        event = random.choice(SIMULATED_EVENTS)
        alert_id = str(uuid.uuid4())[:8]
        
        # Add to DB (stateless)
        add_alert(alert_id, event["repo"], event["text"])
        await broadcast_sync()
        
        # Add to processing queue
        await alert_queue.put({"id": alert_id, "repo": event["repo"], "text": event["text"]})
        
        # Wait for next alert
        await asyncio.sleep(random.randint(15, 30))

@app.on_event("startup")
async def startup():
    init_db()
    asyncio.create_task(process_queue())
    asyncio.create_task(run_simulator())

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
