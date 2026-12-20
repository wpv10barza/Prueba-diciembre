"""Synthetic security regression tests: never commit actual keys or workbooks."""
from pathlib import Path

import pytest

from scripts.check_repo_security import scan_path


@pytest.mark.parametrize("name", [
    "FMK_real.xlsx", "plant_data.csv", "backup.zip", "history.sqlite",
    "credential.pem", "sensitive.jsonl",
])
def test_public_repo_blocks_unreviewed_data_types(tmp_path, name):
    file = tmp_path / name
    file.write_bytes(b"test-only")
    assert scan_path(file, Path(name))


@pytest.mark.parametrize("name", [".env", ".env.production", "credentials.json"])
def test_public_repo_blocks_credentials_by_name(tmp_path, name):
    file = tmp_path / name
    file.write_text("test-only", encoding="utf-8")
    assert scan_path(file, Path(name))


def test_public_repo_accepts_benign_source(tmp_path):
    file = tmp_path / "example.py"
    file.write_text("SYNTHETIC_RECORDS = []\n", encoding="utf-8")
    assert scan_path(file, Path("example.py")) == []


@pytest.mark.parametrize("fake_secret", [
    "AI" + "za" + "A" * 33,
    "gh" + "p_" + "A" * 35,
    "github_" + "pat_" + "A" * 45,
    "da" + "pi" + "a" * 32,
])
def test_public_repo_detects_common_token_shapes(tmp_path, fake_secret):
    file = tmp_path / "module.py"
    file.write_text("token = " + repr(fake_secret), encoding="utf-8")
    assert scan_path(file, Path("module.py"))


def test_public_repo_fails_closed_for_binary_and_oversized(tmp_path):
    file = tmp_path / "unknown.dat"
    file.write_bytes(b"\xff\xfe\x00")
    assert scan_path(file, Path("unknown.dat"))
    file.write_bytes(b"a" * 2_000_001)
    assert scan_path(file, Path("unknown.dat"))
