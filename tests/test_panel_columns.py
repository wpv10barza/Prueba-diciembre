import os
import subprocess
import sys

import pytest


@pytest.mark.parametrize("column", "BCNOHIJKLM")
def test_panel_columns(column):
    script = """
import sys
from app.column_map import SHEET_HEADERS_A_AF, assert_write_operation
from app.interpreter import FIELD_RULES, validate_model_output
col = sys.argv[1]
if col in "HIJKLM":
    assert_write_operation(col, SHEET_HEADERS_A_AF[col])
else:
    field = next(k for k, v in FIELD_RULES.items() if v["column"] == col)
    for check in (
        lambda: assert_write_operation(col, SHEET_HEADERS_A_AF[col]),
        lambda: validate_model_output({"operaciones": [{"campo": field, "valor": "test"}]}, {}, {}),
    ):
        try:
            check()
        except ValueError as exc:
            assert "bloqueada" in str(exc)
        else:
            raise AssertionError(col)
"""
    subprocess.run([sys.executable, "-c", script, column], check=True,
                   env=dict(os.environ, T26_PANEL_ONLY="1"))
