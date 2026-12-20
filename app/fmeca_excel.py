"""Local read-only inspection of existing T26 workbooks; no macros or network."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from openpyxl import load_workbook
from .column_map import SHEET_HEADERS_A_AF

HEADER_ROWS = {"Data": 4, "FMK": 1, "fmeca": 1, "Listas": 1, "Hoja1": 3, "Plan_PM_RCMII": 1}
def clean(value):
    return str(value).strip() if value is not None else ""

def read_rows(path, sheet):
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Solo XLSX; macros no autorizadas")
    if sheet not in HEADER_ROWS:
        raise ValueError("Hoja no admitida")
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        ws = book[sheet]
        # Some exports omit dimension metadata; reset only those dimensions.
        if ws.max_row is None or ws.max_column is None:
            ws.reset_dimensions()
        header_no = HEADER_ROWS[sheet]
        headers = None
        for row_no, cells in enumerate(ws.iter_rows(), 1):
            if row_no < header_no:
                continue
            if row_no == header_no:
                headers = {i: clean(c.value) for i, c in enumerate(cells) if clean(c.value)}
                if len(set(headers.values())) != len(headers):
                    raise ValueError("Encabezados duplicados")
                if sheet == "Data" and list(headers.values()) != list(SHEET_HEADERS_A_AF.values()):
                    raise ValueError("Data no coincide con mapa A–AF")
                continue
            if not any(c.value is not None and c.value != "" for c in cells):
                continue
            values = {h: cells[i].value if i < len(cells) and cells[i].data_type != "f" else None for i, h in headers.items()}
            formulas = [h for i, h in headers.items() if i < len(cells) and cells[i].data_type == "f"]
            yield row_no, values, formulas
    finally:
        book.close()

def reconcile(data_rows, fmeca_rows):
    """Exact populated IDs only, mode corroboration required. Never infer by text."""
    index = {}
    for data_row_number, row, _ in data_rows:
        task = clean(row.get("TareaId"))
        if task:
            index.setdefault(task, []).append((data_row_number, row))
    output = []
    for number, row, formulas in fmeca_rows:
        task, mode = clean(row.get("TareaId")), clean(row.get("ModoDeFalla"))
        matches = index.get(task, [])
        state = ("formula_pending" if "TareaId" in formulas or "ModoDeFalla" in formulas else
                 "missing_task_id" if not task else "unknown_task_id" if not matches else
                 "ambiguous_task_id" if len(matches) != 1 else
                 "mode_unconfirmed" if not mode or mode != clean(matches[0][1].get("ModoDeFalla")) else
                 "matched_requires_review")
        output.append({"source_row": number, "status": state,
                       "matched_data_row": matches[0][0] if state == "matched_requires_review" else None,
                       "requires_specialist_review": True})
    return output

def audit(path):
    path = Path(path)
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        sheets = [(s.title, s.sheet_state) for s in book]
    finally:
        book.close()
    result = {"sha256": sha256(path.read_bytes()).hexdigest(), "sheets": {}}
    for name, state in sheets:
        if name not in HEADER_ROWS:
            continue
        n = ids = formulas = 0
        counts = Counter()
        for _, row, f in read_rows(path, name):
            n += 1
            ids += bool(clean(row.get("TareaId")))
            formulas += len(f)
            if name == "FMK":
                counts["populated_status" if clean(row.get("EstadoCarga")) else "missing_status"] += 1
        result["sheets"][name] = {"visibility": state, "records": n, "task_ids_present": ids,
                                  "formula_fields": formulas, "status_presence": dict(counts)}
    return result
