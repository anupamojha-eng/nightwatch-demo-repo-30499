import asyncio
import os
from agent_core import NightwatchAgent

async def mock_send_cb(data):
    print("MOCK CB:", data)

async def main():
    agent = NightwatchAgent()
    await agent.process_alert("test", "test-repo", "CPU spike", mock_send_cb)

asyncio.run(main())
