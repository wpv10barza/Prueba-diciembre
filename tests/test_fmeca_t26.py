import pytest
from app.fmeca import Mode, assess, prioritize, risk_level

@pytest.mark.parametrize("rpn,level", [(1,"baja"),(99,"baja"),(100,"media"),(199,"media"),(200,"alta"),(1000,"alta"),(None,"pendiente")])
def test_boundaries(rpn, level):
    assert risk_level(rpn) == level

@pytest.mark.parametrize("bad", [0,11,-1,True,1.5,"4"])
def test_invalid_scores(bad):
    with pytest.raises(ValueError):
        assess(Mode("m", severity=bad, occurrence=1, detection=1))

@pytest.mark.parametrize("s,o,d,rpn,state", [(1,1,1,1,"no_critica"),(10,10,10,1000,"critica"),(5,4,10,200,"critica"),(9,1,1,9,"critica"),(9,None,None,None,"critica"),(8,None,1,None,"pendiente")])
def test_assess(s,o,d,rpn,state):
    x = assess(Mode("m", "t", s,o,d))
    assert x["rpn"] == rpn and x["clasificacion_tarea"] == state
    assert x["requires_specialist_review"] is True

def test_grouping_and_unlinked():
    x = prioritize([Mode("m1","A",2,2,2), Mode("m2","A",9,1,1),
                    Mode("m3","B",8,None,1), Mode("m4","C",2,2,2), Mode("m5",None,9,1,1)])
    assert [r["task_id"] for r in x["tasks"]] == ["A","B","C"]
    assert x["tasks"][0]["clasificacion_tarea"] == "critica"
    assert x["unlinked_modes"][0]["task_id"] is None
    assert x["authority"] == "proposal_only"

def test_tie_and_partial():
    x = prioritize([Mode("m1","B",5,4,10), Mode("m2","A",5,4,10),
                    Mode("m3","C",6,5,5), Mode("m4","C",None,None,None)])
    assert [t["task_id"] for t in x["tasks"]] == ["A","B","C"]
    assert x["tasks"][2]["clasificacion_tarea"] == "pendiente"

def test_duplicate():
    with pytest.raises(ValueError):
        prioritize([Mode("m"),Mode("m")])
