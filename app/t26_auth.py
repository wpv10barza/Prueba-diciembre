"""Operator credential, independent of the Databricks proxy and device token."""
import hmac
import os
from typing import Annotated

from fastapi import HTTPException, Request, Security
from fastapi.security import APIKeyHeader

operator_header = APIKeyHeader(
    name="X-T26-Token", scheme_name="T26OperatorToken", auto_error=False,
)


def require_token(
    request: Request,
    token: Annotated[str | None, Security(operator_header)],
) -> None:
    configured = os.getenv("T26_API_TOKEN", "")
    if not configured.strip():
        raise HTTPException(503, "T26 API no configurada")
    # Reject ambiguous duplicate headers. Do not trust incoming identity headers,
    # proxy bearer tokens or ESP32 credentials as operator authorization.
    if (len(request.headers.getlist("x-t26-token")) != 1 or not token
            or not hmac.compare_digest(configured.encode(), token.encode())):
        raise HTTPException(401, "Credencial T26 inválida")
