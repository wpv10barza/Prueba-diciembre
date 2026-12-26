import json
import re
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
import start_panel as s


def config():
    return dict(GEMINI_API_KEY="mock", ESP32_API_TOKEN="a"*40, T26_API_TOKEN="b"*40,
                GOOGLE_SERVICE_ACCOUNT_JSON=json.dumps(dict(type="service_account",
                    client_email="mock", private_key="mock",
                    token_uri="https://oauth2.googleapis.com/token")), SPREADSHEET_ID="x"*44)


@pytest.mark.parametrize("key", s.REQUIRED)
def test_missing(key):
    env = config()
    del env[key]
    with pytest.raises(SystemExit, match=key):
        s.configure(env)


def test_block_original():
    env = config()
    env["SPREADSHEET_ID"] = re.search(r"""SPREADSHEET_ID\s+value:\s*"([\w-]+)""", s.EXAMPLE.read_text())[1]
    with pytest.raises(SystemExit, match="bloqueado"):
        s.configure(env)


def test_settings():
    env = config()
    s.configure(env)
    assert env["ALLOW_SHEET_WRITE"] == "true"
    assert env["SHEET_NAME"] == "Data" and env["HEADER_ROW"] == "4"
    assert env["GEMINI_MODEL"] == env["VOICE_GEMINI_MODEL"] == "gemini-3.5-flash-lite"


@pytest.mark.parametrize("sheet,gemini", [(False, True), (True, False), (True, True)])
def test_probes(sheet, gemini):
    gateway = Mock()
    gateway.verify_template.return_value = {"ok": sheet}
    probe = Mock(return_value=gemini)
    args = SimpleNamespace(gemini_api_key="mock"), gateway, probe
    if sheet and gemini:
        s.check(*args)
    else:
        with pytest.raises(SystemExit):
            s.check(*args)
    assert probe.called == sheet


def test_public_scope():
    assert s.allowed("GET", "/panel")
    assert s.allowed("POST", "/api/review/proposals/p-01/apply")
    assert not s.allowed("GET", "/api/health")
    assert not s.allowed("POST", "/api/apply")
