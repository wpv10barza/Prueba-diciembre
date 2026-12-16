import asyncio
import json
import pytest
from app.fmeca_gemini_mcp import orchestrate, tool_arguments

def test_reject_untrusted_tool_arguments():
    records=[{"mode_id":"TEST"}]
    for call in [{"name":"write_sheet"},{"name":"assess_mode","args":{"mode_id":"invented"}},
                 {"name":"prioritize_tasks","args":{"records":[]}}]:
        with pytest.raises(ValueError):
            tool_arguments(call,records)

def test_simulated_model_real_stdio_mcp():
    records=[{"mode_id":"TEST","task_id":"T1","severity":9,"occurrence":1,"detection":1}]
    async def selector(prompt,model):
        return [{"name":"assess_mode","args":{"mode_id":"TEST"}}],"synthetic-model-selection"
    raw=json.dumps({"proposals":[{"mode_id":"TEST","severity":9,"occurrence":1,"detection":1,
                  "rationale":"synthetic","preventive_action":"inspect"}]})
    result=asyncio.run(orchestrate("synthetic",records,selector,lambda p,m:raw))
    assert result["source"]=="simulated"
    assert result["mcp_transport"]=="stdio"
    assert result["mcp_trace"][0]["name"]=="assess_mode"
    assert result["proposals"][0]["calculation"]["rpn"]==9
    assert result["proposals"][0]["status"]=="pending_review"
