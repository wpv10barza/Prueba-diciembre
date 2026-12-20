"""FMK/Data matching must never invent source task identifiers."""
from app.fmeca_excel import reconcile


def test_195_synthetic_fmk_without_task_ids_stay_unlinked():
    data = [(5, {"TareaId": "SYN-001", "ModoDeFalla": "synthetic mode"}, [])]
    fmk = [(i + 2, {"TareaId": None, "ModoDeFalla": "synthetic mode"}, [])
           for i in range(195)]
    results = reconcile(iter(data), iter(fmk))
    assert len(results) == 195
    assert {x["status"] for x in results} == {"missing_task_id"}
    assert all(x["matched_data_row"] is None for x in results)
    assert all(x["requires_specialist_review"] is True for x in results)


def test_only_exact_task_and_mode_identify_source_row():
    data = [(5, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, []),
            (6, {"TareaId": "SYN-002", "ModoDeFalla": "mode B"}, [])]
    fmk = [(2, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, []),
           (3, {"TareaId": "SYN-002", "ModoDeFalla": "other"}, []),
           (4, {"TareaId": "SYN-MISSING", "ModoDeFalla": "mode A"}, [])]
    output = reconcile(data, fmk)
    assert [x["status"] for x in output] == [
        "matched_requires_review", "mode_unconfirmed", "unknown_task_id"]
    assert [x["matched_data_row"] for x in output] == [5, None, None]


def test_ambiguous_ids_remain_unmatched():
    data = [(5, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, []),
            (6, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, [])]
    fmk = [(2, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, [])]
    output = reconcile(data, fmk)
    assert output[0]["status"] == "ambiguous_task_id"
    assert output[0]["matched_data_row"] is None


def test_formulas_are_not_equivalent_to_verified_keys():
    data = [(5, {"TareaId": "SYN-001", "ModoDeFalla": "mode A"}, [])]
    fmk = [(2, {"TareaId": None, "ModoDeFalla": "mode A"}, ["TareaId"])]
    output = reconcile(data, fmk)
    assert output[0]["status"] == "formula_pending"
    assert output[0]["matched_data_row"] is None
