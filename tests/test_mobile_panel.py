from fastapi.testclient import TestClient
from app import main


def test_mobile(monkeypatch):
    client = TestClient(main.app)
    monkeypatch.setenv("T26_API_TOKEN", "test")
    assert client.get("/panel").status_code == 200
    assert client.get("/panel/mobile.js").status_code == 200
    url = "/api/panel/row/10"
    assert client.get(url).status_code == 401
    monkeypatch.setattr(main.gateway, "verify_template", lambda: {"ok": True})
    monkeypatch.setattr(main.gateway, "read_values", lambda _: [[""] * 11 + [3]])
    headers = {"X-T26-Token": "test"}
    data = client.get(url, headers=headers).json()
    assert data["L"] == 3 and data["M"] == ""
    assert client.get("/api/panel/row/4", headers=headers).status_code == 404
