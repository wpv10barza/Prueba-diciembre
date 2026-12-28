"""Local ASGI contract tests; no deployed services or real credentials."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import main as backend
from app.device_store import DeviceCommandStore
from app.history_store import HistoryStore
from app.review_store import ReviewStore

COMMANDS = "/api/device/v1/commands"
AUTH = {"X-3C-Device-Token": "synthetic-test-token"}
COMMAND = {
    "device_id": "test-panel",
    "request_id": "test-request-001",
    "text": "Revisar tarea de mantenimiento de prueba",
}


@pytest.fixture
def local_client(monkeypatch, review_auth_headers):
    monkeypatch.setattr(backend, "settings", replace(
        backend.settings, esp32_api_token=AUTH["X-3C-Device-Token"],
        allow_insecure_device_api=False, allow_sheet_write=False,
        spreadsheet_id="", google_api_key="", google_access_token="",
        google_service_account_json="", gemini_api_key="",
    ))
    monkeypatch.setattr(backend, "device_commands", DeviceCommandStore())
    monkeypatch.setattr(backend, "review_store", ReviewStore())
    monkeypatch.setattr(backend, "history_store", HistoryStore())

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected external Sheets access")

    monkeypatch.setattr(backend.gateway, "_request", forbidden)
    monkeypatch.setattr(backend.gateway, "batch_update_cells", forbidden)
    with TestClient(backend.app, headers=review_auth_headers) as client:
        yield client
    assert backend.history_store.recent("test-panel")["sheet_changes"] == []


@pytest.mark.parametrize("headers", [{}, {"X-3C-Device-Token": "incorrect"}],
                         ids=["missing", "incorrect"])
def test_command_endpoint_rejects_missing_or_bad_token(local_client, headers):
    response = local_client.post(COMMANDS, headers=headers, json=COMMAND)
    assert response.status_code == 401
    assert response.json() == {"detail": "Token del dispositivo inválido."}
    assert backend.device_commands.latest_pending() is None


def test_command_submission_retry_and_authenticated_status(local_client):
    response = local_client.post(COMMANDS, headers=AUTH, json=COMMAND)
    assert response.status_code == 200
    body = response.json()
    assert body["command_id"]
    assert body["request_id"] == COMMAND["request_id"]
    assert body["status"] == "pending_confirmation"
    assert body["duplicate"] is False
    assert body["requires_human_confirmation"] is True
    assert body["message"] == "Comando recibido para revisión humana."
    path = body["status_path"]
    assert path == f"{COMMANDS}/{body['command_id']}"
    repeat = local_client.post(COMMANDS, headers=AUTH, json=COMMAND)
    assert repeat.status_code == 200
    assert repeat.json() == {**body, "duplicate": True}
    denied = local_client.get(path)
    assert denied.status_code == 401
    status = local_client.get(path, headers=AUTH)
    assert status.status_code == 200
    command = status.json()["command"]
    assert command["id"] == body["command_id"]
    assert command["status"] == "pending_confirmation"
    assert command["text"] == COMMAND["text"]
    assert command["proposal_id"] is None
    assert command["result"] is None
    missing = local_client.get(f"{COMMANDS}/nonexistent", headers=AUTH)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Comando no encontrado o vencido."


@pytest.mark.parametrize("payload,code,detail", [
    ({**COMMAND, "text": "  "}, 400, "text es obligatorio."),
    ({**COMMAND, "device_id": "bad device"}, 400,
     "device_id contiene caracteres no permitidos."),
    ({"device_id": "test-panel", "request_id": "missing-text"}, 422, None),
], ids=["blank-text", "bad-device", "missing-text"])
def test_invalid_command_does_not_enter_queue(local_client, payload, code, detail):
    response = local_client.post(COMMANDS, headers=AUTH, json=payload)
    assert response.status_code == code
    if detail is not None:
        assert response.json()["detail"] == detail
    else:
        assert any(error["loc"] == ["body", "text"]
                   for error in response.json()["detail"])
    assert backend.device_commands.latest_pending() is None


def test_device_status_poll_observes_human_rejection(local_client):
    command = local_client.post(COMMANDS, headers=AUTH, json=COMMAND)
    assert command.status_code == 200
    cid = command.json()["command_id"]
    path = command.json()["status_path"]
    proposal = local_client.post("/api/review/proposals", json={
        "row": 7, "matched": "Tarea sintética", "external_command_id": cid,
        "operations": [{
            "campo": "frecuencia", "columna_actualizar": "L",
            "encabezado": "Frecuencia", "valor_actualizar": 2,
        }],
    })
    assert proposal.status_code == 201
    pid = proposal.json()["id"]
    review = local_client.get(path, headers=AUTH).json()["command"]
    assert review["status"] == "pending_review"
    assert review["proposal_id"] == pid
    rejected = local_client.post(f"/api/review/proposals/{pid}/reject")
    assert rejected.status_code == 200
    final = local_client.get(path, headers=AUTH)
    assert final.status_code == 200
    assert final.json()["command"]["status"] == "rejected"
    assert final.json()["command"]["result"] == "Rechazado por revision humana."
    assert backend.device_commands.latest_pending() is None


def test_device_status_poll_distinguishes_approval_from_application(local_client):
    command = local_client.post(COMMANDS, headers=AUTH, json=COMMAND)
    assert command.status_code == 200
    path = command.json()["status_path"]
    proposal = local_client.post("/api/review/proposals", json={
        "row": 7, "matched": "Tarea sintética",
        "external_command_id": command.json()["command_id"],
        "operations": [{"campo": "frecuencia", "columna_actualizar": "L",
                        "encabezado": "Frecuencia", "valor_actualizar": 2}],
    })
    assert proposal.status_code == 201
    approval = local_client.post(f"/api/review/proposals/{proposal.json()['id']}/approve")
    assert approval.status_code == 200
    response = local_client.get(path, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["command"]["status"] == "approved_not_applied"
    assert response.json()["command"]["result"] == "Aprobado por humano; Google Sheets aun no modificado."
