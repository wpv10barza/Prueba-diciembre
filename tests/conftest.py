"""Explicit operator credentials for tests of the pre-existing review flow."""
import secrets

import pytest


@pytest.fixture
def review_auth_headers(monkeypatch):
    token = secrets.token_urlsafe(32)
    monkeypatch.setenv("T26_API_TOKEN", token)
    return {"X-T26-Token": token}
