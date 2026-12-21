"""Fail-closed operator routes and read-only deployment configuration."""
from dataclasses import replace
from pathlib import Path
import secrets

import pytest
import yaml
from fastapi.testclient import TestClient

from app import main as backend
from app.device_store import DeviceCommandStore
from app.history_store import HistoryStore
from app.review_store import ReviewStore

PROPOSAL = {"row": 7, "column": "L", "value": 2}
REVIEW = {"row": 7, "matched": "Synthetic task", "operations": [{
    "campo": "frecuencia", "columna_actualizar": "L",
    "encabezado": "Frecuencia", "valor_actualizar": 2,
}]}
APPLY = {"proposal_id": "synthetic-missing"}
SEARCH = {"query": "synthetic task", "top_k": 2}

ROUTES = [
    ("POST", "/api/review/proposals", REVIEW),
    ("GET", "/api/review/proposals/synthetic-missing", None),
    ("POST", "/api/review/proposals/synthetic-missing/approve", None),
    ("POST", "/api/review/proposals/synthetic-missing/reject", None),
    ("POST", "/api/review/proposals/synthetic-missing/apply", None),
    ("POST", "/api/proposal", PROPOSAL),
    ("POST", "/proposal", PROPOSAL),
    ("POST", "/api/apply", APPLY),
    ("POST", "/apply", APPLY),
    ("GET", "/api/device/v1/commands/pending", None),
    ("GET", "/api/config", None),
    ("GET", "/api/index/sheet/status", None),
    ("POST", "/api/index/sheet/rebuild", {"max_rows": 1}),
    ("POST", "/api/index/sheet/search", SEARCH),
    ("GET", "/api/sheet/verify", None),
    ("GET", "/sheet/verify", None),
    ("POST", "/api/extract", {"text": "Synthetic task"}),
]


@pytest.fixture
def safe_backend(monkeypatch):
    monkeypatch.setattr(backend, "settings", replace(
        backend.settings, allow_sheet_write=False, esp32_api_token=secrets.token_urlsafe(32),
        allow_insecure_device_api=False, spreadsheet_id="",
        google_api_key="", google_access_token="", google_service_account_json="",
        gemini_api_key="",
    ))
    monkeypatch.setattr(backend, "device_commands", DeviceCommandStore())
    monkeypatch.setattr(backend, "review_store", ReviewStore())
    monkeypatch.setattr(backend, "history_store", HistoryStore())

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected provider access in denied/read-only test")

    for method in ("_request", "verify_template", "read_values", "batch_update_cells"):
        monkeypatch.setattr(backend.gateway, method, forbidden)
    monkeypatch.setattr(backend, "interpret_command", forbidden)
    with TestClient(backend.app) as client:
        yield client
    assert backend.history_store.recent()["sheet_changes"] == []


@pytest.mark.parametrize("method,path,payload", ROUTES, ids=[
    f"{method} {path}" for method, path, _ in ROUTES
])
@pytest.mark.parametrize("case,expected", [
    ("unconfigured", 503), ("missing", 401), ("wrong", 401),
    ("device-and-proxy-identity", 401), ("duplicate", 401),
])
def test_operator_routes_fail_closed(safe_backend, monkeypatch, method, path,
                                    payload, case, expected):
    configured = secrets.token_urlsafe(32)
    monkeypatch.setenv("T26_API_TOKEN", configured)
    headers = {}
    if case == "unconfigured":
        monkeypatch.delenv("T26_API_TOKEN")
        headers = {"X-T26-Token": configured}
    elif case == "wrong":
        headers = {"X-T26-Token": secrets.token_urlsafe(32)}
    elif case == "device-and-proxy-identity":
        headers = {"X-3C-Device-Token": backend.settings.esp32_api_token,
                   "X-Forwarded-User": "synthetic-user",
                   "X-Forwarded-Access-Token": secrets.token_urlsafe(32),
                   "Authorization": "Bearer " + secrets.token_urlsafe(32)}
    elif case == "duplicate":
        headers = [("X-T26-Token", configured), ("X-T26-Token", configured)]
    result = safe_backend.request(method, path, headers=headers, json=payload)
    assert result.status_code == expected
    assert result.json()["detail"] == (
        "T26 API no configurada" if expected == 503 else "Credencial T26 inválida"
    )
    assert backend.device_commands.latest_pending() is None
    assert backend.history_store.recent()["summary"]["apply_attempts"] == 0


def test_authorized_pending_review_and_aliases_without_sheet_access(
    safe_backend, review_auth_headers,
):
    cmd, _ = backend.device_commands.enqueue({
        "device_id": "synthetic-panel", "request_id": "test-001", "text": "Synthetic command",
    })
    pending = safe_backend.get("/api/device/v1/commands/pending", headers=review_auth_headers)
    assert pending.status_code == 200
    assert pending.json()["command"]["id"] == cmd["id"]
    created = safe_backend.post("/api/review/proposals", headers=review_auth_headers,
                                json={**REVIEW, "external_command_id": cmd["id"]})
    assert created.status_code == 201
    path = f"/api/review/proposals/{created.json()['id']}"
    assert safe_backend.get(path, headers=review_auth_headers).status_code == 200
    assert safe_backend.post(path + "/approve", headers=review_auth_headers).status_code == 200
    assert backend.device_commands.get(cmd["id"])["status"] == "approved_not_applied"
    for apply_path, payload in [
        (path + "/apply", None),
        ("/api/apply", {"proposal_id": created.json()["id"]}),
        ("/apply", {"proposal_id": created.json()["id"]}),
    ]:
        result = safe_backend.post(apply_path, headers=review_auth_headers, json=payload)
        assert result.status_code == 502
        assert result.json()["detail"] == "Escritura deshabilitada por configuracion."
        assert backend.device_commands.get(cmd["id"])["status"] == "approved_not_applied"
    for row, alias in enumerate(("/api/proposal", "/proposal"), start=8):
        p = safe_backend.post(alias, headers=review_auth_headers, json={**PROPOSAL, "row": row})
        assert p.status_code == 201
    assert safe_backend.get("/api/config", headers=review_auth_headers).status_code == 200
    assert safe_backend.get("/api/index/sheet/status", headers=review_auth_headers).status_code == 200
    assert backend.history_store.recent()["summary"]["blocked"] == 3


def test_yaml_intentionally_read_only_and_secret_references():
    config = yaml.safe_load((Path(__file__).resolve().parents[1] / "app.yaml").read_text())
    entries = {entry["name"]: entry for entry in config["env"]}
    assert config["command"] == ["python", "app.py"]
    for name in ("ALLOW_SHEET_WRITE", "ALLOW_INSECURE_DEVICE_API", "T26_MCP_HTTP_ENABLED"):
        assert entries[name] == {"name": name, "value": "false"}
    for name in ("GEMINI_API_KEY", "T26_API_TOKEN"):
        assert entries[name] == {"name": name, "valueFrom": name.lower()}
    assert all(name not in entries for name in (
        "GOOGLE_ACCESS_TOKEN", "GOOGLE_API_KEY", "GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID",
    ))
    assert len(entries) == len(config["env"])
