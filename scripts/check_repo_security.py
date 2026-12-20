#!/usr/bin/env python3
"""Fail-closed public-repository guard for tracked T26 files.

The guard does not certify that prose is non-confidential. It prevents common
secret formats and source workbooks/datasets from entering public CI.
Synthetic Excel fixtures must be generated at test runtime, not committed.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = Path("scripts/check_repo_security.py")

# Public sandbox: keep private workbooks, datasets and backup archives off Git.
BLOCKED_SUFFIXES = {
    ".xlsx", ".xlsm", ".xls", ".xlsb", ".ods", ".csv", ".tsv",
    ".zip", ".rar", ".7z", ".sqlite", ".db", ".parquet",
    ".feather", ".pickle", ".pkl", ".jsonl", ".ndjson",
    ".pem", ".key", ".p12", ".pfx", ".bin",
}
BLOCKED_NAMES = {
    ".env", ".env.local", ".env.production", ".env.staging",
    "credentials.json", "service-account.json", "service_account.json",
}
PATTERNS = {
    "Google API key": re.compile("AI" + "za[0-9A-Za-z_-]{30,}"),
    "GitHub token": re.compile("gh" + "(?:p|o|u|s|r)_[0-9A-Za-z]{30,}"),
    "GitHub fine-grained token": re.compile("github_" + "pat_[0-9A-Za-z_]{40,}"),
    "AWS access key": re.compile("AK" + "IA[0-9A-Z]{16}"),
    "Databricks PAT": re.compile("da" + "pi[0-9a-fA-F]{32,}"),
}
PRIVATE_KEY_MARKER = "-----BEGIN " + "PRIVATE KEY-----"
MAX_TEXT_SIZE = 2_000_000


def tracked_files() -> list[Path]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [ROOT / item.decode() for item in raw.split(b"\0") if item]


def scan_path(path: Path, relative: Path) -> list[str]:
    """Return findings without exposing any sensitive content."""
    label = relative.as_posix()
    if relative == SELF:
        return []
    if path.suffix.lower() in BLOCKED_SUFFIXES:
        return [f"{label}: restricted data/archive or credential file type"]
    if path.name.lower() in BLOCKED_NAMES or path.name.lower().startswith(".env."):
        return [f"{label}: restricted credential filename"]
    if not path.is_file():
        return [f"{label}: tracked file missing from checkout"]
    if path.stat().st_size > MAX_TEXT_SIZE:
        return [f"{label}: oversized text file requires private review"]
    try:
        content = path.read_text(encoding="utf-8")
    except (UnicodeError, OSError):
        return [f"{label}: unreviewed binary or unreadable file"]
    if "\0" in content:
        return [f"{label}: binary content in text file"]
    findings = []
    if PRIVATE_KEY_MARKER in content or re.search(
        "-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", content
    ):
        findings.append(f"{label}: private key material")
    for name, pattern in PATTERNS.items():
        if pattern.search(content):
            findings.append(f"{label}: {name}")
    return findings


def main() -> int:
    findings = []
    for path in tracked_files():
        findings.extend(scan_path(path, path.relative_to(ROOT)))
    if findings:
        print("PUBLIC_REPO_SECURITY_FAILED")
        for finding in findings:
            print(" -", finding)
        return 1
    print("PUBLIC_REPO_SECURITY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
