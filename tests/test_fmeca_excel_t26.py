from openpyxl import Workbook
from app.column_map import SHEET_HEADERS_A_AF
from app.fmeca_excel import read_rows, reconcile, audit

def test_excel_read_only(tmp_path):
    p = tmp_path / "synthetic.xlsx"
    w = Workbook()
    d = w.active
    d.title = "Data"
    for i, h in enumerate(SHEET_HEADERS_A_AF.values(), 1):
        d.cell(4,i,h)
    d.cell(5,3,"mode"); d.cell(5,5,"TEST-01")
    f = w.create_sheet("FMK")
    f.append(["TareaId","ModoDeFalla","EstadoCarga"])
    f.append(["TEST-01","mode","synthetic"])
    f.append([None,"mode","synthetic"])
    f.append(["TEST-01","other","synthetic"])
    f.append(["=1+1","mode","synthetic"])
    w.create_sheet("fmeca").append(["TareaId"])
    w.save(p)
    before = p.read_bytes()
    result = reconcile(read_rows(p,"Data"),read_rows(p,"FMK"))
    assert [r["status"] for r in result] == ["matched_requires_review","missing_task_id","mode_unconfirmed","formula_pending"]
    assert audit(p)["sheets"]["fmeca"]["records"] == 0
    assert p.read_bytes() == before
