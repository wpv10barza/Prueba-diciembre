"""Read-only CLI. Keep real workbooks and outputs outside public Git."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.fmeca_excel import audit, read_rows, reconcile
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    result = audit(args.path)
    if {"Data","FMK"} <= set(result["sheets"]):
        from collections import Counter
        result["reconciliation"] = dict(Counter(x["status"] for x in reconcile(read_rows(args.path,"Data"),read_rows(args.path,"FMK"))))
    print(json.dumps(result, ensure_ascii=False, indent=2))
