"""Additive API: authenticated, proposal-only T26 services."""
import os
import hmac
from typing import Annotated
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr
from .fmeca import Mode, assess, prioritize
from .fmeca_gemini import suggest

def require_token(x_t26_token: Annotated[str | None, Header()] = None):
    configured = os.getenv("T26_API_TOKEN", "")
    if not configured:
        raise HTTPException(503, "T26 API no configurada")
    if not x_t26_token or not hmac.compare_digest(configured.encode(), x_t26_token.encode()):
        raise HTTPException(401, "Credencial T26 inválida")

class ModeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode_id: Annotated[StrictStr, Field(min_length=1,max_length=120)]
    task_id: Annotated[StrictStr, Field(max_length=120)] | None = None
    severity: Annotated[StrictInt,Field(ge=1,le=10)] | None = None
    occurrence: Annotated[StrictInt,Field(ge=1,le=10)] | None = None
    detection: Annotated[StrictInt,Field(ge=1,le=10)] | None = None
    function: str = Field("",max_length=2000)
    functional_failure: str = Field("",max_length=2000)
    failure_mode: str = Field("",max_length=2000)
    cause: str = Field("",max_length=2000)
    effect: str = Field("",max_length=2000)
    detection_control: str = Field("",max_length=2000)
    def as_mode(self):
        return Mode(**self.model_dump())

class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    modes: list[ModeInput] = Field(min_length=1,max_length=200)

class SuggestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=1,max_length=2000)
    modes: list[ModeInput] = Field(min_length=1,max_length=10)

router = APIRouter(prefix="/api/t26/fmeca",tags=["T26 FMECA"],dependencies=[Depends(require_token)])
@router.post("/assess")
def assessment(item: ModeInput):
    try:
        return assess(item.as_mode())
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

@router.post("/prioritize")
def ranking(item: Batch):
    try:
        return prioritize([m.as_mode() for m in item.modes])
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

@router.post("/suggest")
def proposal(item: SuggestInput):
    try:
        return suggest(item.instruction,[m.model_dump() for m in item.modes])
    except ValueError as exc:
        raise HTTPException(422,"Entrada o respuesta Gemini no válida") from exc
    except RuntimeError as exc:
        raise HTTPException(503,"Gemini no disponible o no configurado") from exc

@router.post("/suggest-mcp")
async def proposal_mcp(item: SuggestInput):
    from .fmeca_gemini_mcp import orchestrate
    try:
        return await orchestrate(item.instruction,[m.model_dump() for m in item.modes])
    except ValueError as exc:
        raise HTTPException(422,"Entrada, herramienta o respuesta no válida") from exc
    except Exception as exc:
        raise HTTPException(503,"Gemini o MCP no disponible") from exc
