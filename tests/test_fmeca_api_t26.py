import json
from fastapi.testclient import TestClient
from app.main import app
from app.fmeca_gemini import suggest,validate
import pytest

client = TestClient(app)
def test_api_auth_and_calculation(monkeypatch):
    monkeypatch.delenv("T26_API_TOKEN",raising=False)
    url="/api/t26/fmeca/assess"
    payload={"mode_id":"TEST-M1","task_id":"TEST-T1","severity":9,"occurrence":1,"detection":1}
    assert client.post(url,json=payload).status_code==503
    monkeypatch.setenv("T26_API_TOKEN","synthetic-test-token")
    assert client.post(url,json=payload).status_code==401
    h={"X-T26-Token":"synthetic-test-token"}
    r=client.post(url,json=payload,headers=h)
    assert r.status_code==200 and r.json()["rpn"]==9
    assert r.json()["clasificacion_tarea"]=="critica"
    assert client.post(url,json={**payload,"severity":True},headers=h).status_code==422
    assert client.post(url,json={**payload,"status":"approved"},headers=h).status_code==422

def test_simulated_gemini_and_rejection():
    records=[{"mode_id":"TEST-M1","task_id":"TEST-T1"}]
    s={"mode_id":"TEST-M1","severity":9,"occurrence":None,"detection":1,"rationale":"synthetic","preventive_action":"inspect"}
    raw=json.dumps({"proposals":[s],"requires_review":False})
    r=suggest("synthetic case",records,generator=lambda p,m:raw)
    assert r["source"]=="simulated" and r["raw_json"]==raw and r["requires_review"]
    assert r["proposals"][0]["status"]=="pending_review"
    assert r["proposals"][0]["calculation"]["rpn"] is None
    for bad in ({**s,"mode_id":"invented"},{**s,"severity":11},{**s,"status":"applied"}):
        with pytest.raises(ValueError):
            validate(json.dumps({"proposals":[bad]}),records)
    with pytest.raises(ValueError):
        validate("not json",records)
