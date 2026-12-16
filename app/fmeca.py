"""T26: deterministic, read-only FMECA. Scores are not specialist approval."""
from dataclasses import dataclass, asdict
from time import perf_counter
from typing import Iterable

def score(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 10:
        raise ValueError("S, O y D deben ser enteros entre 1 y 10")
    return value

def risk_level(rpn: int | None) -> str:
    if rpn is None:
        return "pendiente"
    if isinstance(rpn, bool) or not isinstance(rpn, int) or not 1 <= rpn <= 1000:
        raise ValueError("RPN fuera del rango 1–1000")
    return "baja" if rpn < 100 else "media" if rpn < 200 else "alta"

@dataclass(frozen=True)
class Mode:
    mode_id: str
    task_id: str | None = None
    severity: int | None = None
    occurrence: int | None = None
    detection: int | None = None
    function: str = ""
    functional_failure: str = ""
    failure_mode: str = ""
    cause: str = ""
    effect: str = ""
    detection_control: str = ""

def assess(mode: Mode) -> dict:
    start = perf_counter()
    if not isinstance(mode.mode_id, str) or not mode.mode_id.strip():
        raise ValueError("mode_id requerido")
    s, o, d = (score(v) for v in (mode.severity, mode.occurrence, mode.detection))
    rpn = s * o * d if None not in (s, o, d) else None
    critical = "critica" if (s is not None and s >= 9) or (rpn is not None and rpn >= 200) else ("pendiente" if rpn is None else "no_critica")
    return {**asdict(mode), "rpn": rpn, "criticidad": risk_level(rpn),
            "clasificacion_tarea": critical, "requires_specialist_review": True,
            "missing_scores": [name for name, v in zip(("S", "O", "D"), (s, o, d)) if v is None],
            "processing_ms": round((perf_counter() - start) * 1000, 4)}

def prioritize(modes: Iterable[Mode]) -> dict:
    """Conservative aggregation: any critical mode wins, otherwise any missing score wins.
    Rank by criticality, maximum known RPN, maximum known S, then task ID.
    Unlinked modes remain separate, never assigned a fabricated task identifier.
    """
    start = perf_counter()
    groups, unlinked, seen = {}, [], set()
    for mode in modes:
        result = assess(mode)
        if mode.mode_id in seen:
            raise ValueError("mode_id duplicado")
        seen.add(mode.mode_id)
        if not mode.task_id or not mode.task_id.strip():
            unlinked.append(result)
            continue
        groups.setdefault(mode.task_id.strip(), []).append(result)
    tasks = []
    for task, results in groups.items():
        states = {r["clasificacion_tarea"] for r in results}
        state = "critica" if "critica" in states else "pendiente" if "pendiente" in states else "no_critica"
        rpns = [r["rpn"] for r in results if r["rpn"] is not None]
        severities = [r["severity"] for r in results if r["severity"] is not None]
        tasks.append({"task_id": task, "clasificacion_tarea": state,
                      "max_rpn": max(rpns, default=None), "max_severity": max(severities, default=None),
                      "incomplete": any(r["missing_scores"] for r in results), "modes": results,
                      "requires_specialist_review": True})
    order = {"critica": 0, "pendiente": 1, "no_critica": 2}
    tasks.sort(key=lambda t: (order[t["clasificacion_tarea"]], -(t["max_rpn"] or -1),
                              -(t["max_severity"] or -1), t["task_id"]))
    return {"tasks": tasks, "unlinked_modes": unlinked, "authority": "proposal_only",
            "processing_ms": round((perf_counter() - start) * 1000, 4)}
