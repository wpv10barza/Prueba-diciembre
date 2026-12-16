import asyncio
from app.fmeca_mcp import create_server, install_mcp
from fastapi import FastAPI
from fastapi.testclient import TestClient

def test_mcp_tool_registry_and_call():
    async def run():
        server=create_server()
        tools=await server.list_tools()
        assert {t.name for t in tools}=={"assess_mode","prioritize_tasks","search_modes"}
        result=await server.call_tool("assess_mode",{"record":{"mode_id":"TEST","severity":9,"occurrence":1,"detection":1}})
        assert result
    asyncio.run(run())

def test_http_auth(monkeypatch):
    monkeypatch.setenv("T26_MCP_HTTP_ENABLED","true")
    monkeypatch.setenv("T26_API_TOKEN","synthetic-test-token")
    monkeypatch.setenv("T26_MCP_ALLOWED_HOSTS","testserver")
    app=FastAPI()
    install_mcp(app)
    with TestClient(app) as c:
        assert c.post("/t26/mcp",json={}).status_code==401
        r=c.post("/t26/mcp",headers={"X-T26-Token":"synthetic-test-token","Accept":"application/json, text/event-stream"},
          json={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"synthetic","version":"1"}}})
        assert r.status_code==200,r.text
        assert "result" in r.json()
