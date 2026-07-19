import asyncio
import json
import os
from google import genai
from knowledge_base import retrieve_context

class NightwatchAgent:
    def __init__(self):
        try:
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
        except Exception:
            self.client = None
        self.trust_score = 10  # Starts low
        self.skills = {}       # Cached zero-token resolutions
        self.interrupted = False
        self.is_stalled = False
        
    async def wait_if_stalled(self, alert_id, send_update_cb):
        if self.is_stalled:
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": "⏸️ Agent stalled. Waiting for human to clear interrupt."})
            while self.is_stalled:
                await asyncio.sleep(0.5)
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": "▶️ Interrupt cleared. Resuming agent."})

    async def process_alert(self, alert_id: str, repo: str, alert_text: str, send_update_cb):
        """
        Processes an alert, streams observability updates, and respects interrupt signals.
        """
        self.interrupted = False
        await self.wait_if_stalled(alert_id, send_update_cb)
        
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"🚨 Received Alert: {alert_text}"})
        await asyncio.sleep(1)
        
        if self.interrupted: return await self._handle_interrupt(alert_id, send_update_cb)

        # 1. Model Routing based on Skills
        is_known = alert_text in self.skills
        model_to_use = "gemini-2.5-flash" if is_known else "gemini-2.5-pro"
        
        if is_known:
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"🧠 Known pattern detected. Routing to cheaper {model_to_use}..."})
        else:
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"⚠️ Novel pattern. Routing to frontier {model_to_use}..."})
            
        await asyncio.sleep(0.5)

        # 2. Retrieval (Mock RAG)
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": "🔍 Retrieving context from Git, Jira, Slack, and Confluence..."})
        context = retrieve_context(repo, alert_text)
        await asyncio.sleep(1.5)
        
        if self.interrupted: return await self._handle_interrupt(alert_id, send_update_cb)

        # 3. Reasoning (LLM Call)
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"🤔 Reasoning over context using {model_to_use}..."})
        
        if not self.client:
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": "❌ ERROR: Gemini Client not initialized. Please set GEMINI_API_KEY."})
            return
            
        prompt = f"""INCOMING ALERT:\n{alert_text}\n\nREPO: {repo}\n\nRETRIEVED CONTEXT:\n{context}\n\n
        Diagnose this alert. Output ONLY structured JSON with fields:
        - diagnosis (string)
        - recommended_action (string)
        - escalate_to_human (boolean)
        - reasoning_trace (array of strings, step-by-step logic)
        """
        
        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=model_to_use,
                contents=prompt,
                config={
                    "temperature": 0,
                    "response_mime_type": "application/json",
                }
            )
            verdict = json.loads(response.text)
            
            # Extract token usage
            input_tokens = response.usage_metadata.prompt_token_count if response.usage_metadata else 0
            output_tokens = response.usage_metadata.candidates_token_count if response.usage_metadata else 0
            total_tokens = response.usage_metadata.total_token_count if response.usage_metadata else 0
        except Exception as e:
            await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"❌ Error during reasoning: {e}"})
            return

        await asyncio.sleep(1)
        if self.interrupted: return await self._handle_interrupt(alert_id, send_update_cb)

        # Stream the reasoning results and observability data
        await send_update_cb({"type": "observability", "alert_id": alert_id, "tokens": total_tokens, "model": model_to_use, "trace": verdict.get('reasoning_trace', [])})
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"💡 Diagnosis: {verdict.get('diagnosis')}"})
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"🛠️ Proposed Action: {verdict.get('recommended_action')}"})
        
        # 4. Action Phase (Gated by Trust)
        if verdict.get('escalate_to_human'):
            await send_update_cb({"type": "resolution", "alert_id": alert_id, "action": "Escalated to human on-call.", "auto": False})
        else:
            if self.trust_score >= 50:
                # High trust -> Autonomous execution
                await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"✅ Trust Score ({self.trust_score}) >= 50. Taking autonomous action."})
                await asyncio.sleep(1)
                
                action_taken = verdict.get('recommended_action')
                await send_update_cb({"type": "resolution", "alert_id": alert_id, "action": f"Auto-Resolved: {action_taken}", "auto": True})
                
                # Build skill for future
                self.skills[alert_text] = action_taken
                await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"🎓 Learned new skill. Saved resolution for this exact pattern."})
                
            else:
                # Low trust -> Propose only
                await send_update_cb({"type": "log", "alert_id": alert_id, "msg": f"⚠️ Trust Score ({self.trust_score}) < 50. Proposing action for human approval."})
                await send_update_cb({"type": "proposal", "alert_id": alert_id, "action": verdict.get('recommended_action')})

    async def _handle_interrupt(self, alert_id, send_update_cb):
        await send_update_cb({"type": "log", "alert_id": alert_id, "msg": "🛑 HANDOFF INITIATED. Agent paused. Awaiting human instructions."})
        self.interrupted = False
