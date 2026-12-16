"""Official MCP SDK v1: stdio and optional authenticated Streamable HTTP.
All tools operate on caller-supplied records and cannot write to external systems.
"""
import os
import hmac
from contextlib import asynccontextmanager
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from .fmeca_api import ModeInput, Batch
from .fmeca import assess, prioritize

def create_server(http=False):
    options = {}
    if http:
        hosts = [s.strip() for s in os.getenv("T26_MCP_ALLOWED_HOSTS","").split(",") if s.strip()]
        if not hosts:
            raise RuntimeError("T26_MCP_ALLOWED_HOSTS requerido para HTTP")
        origins = [s.strip() for s in os.getenv("T26_MCP_ALLOWED_ORIGINS","").split(",") if s.strip()]
        options = dict(stateless_http=True,json_response=True,streamable_http_path="/mcp",
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
                allowed_hosts=hosts,allowed_origins=origins))
    server = FastMCP("T26 FMECA", **options)

    @server.tool()
    def assess_mode(record: ModeInput) -> dict:
        """Calculate RPN and preliminary criticidad. No approval or persistence."""
        return assess(record.as_mode())

    @server.tool()
    def prioritize_tasks(records: Batch) -> dict:
        """Group caller-supplied modes by task; preserve missing IDs and scores."""
        return prioritize([m.as_mode() for m in records.modes])

    @server.tool()
    def search_modes(records: Batch, query: str) -> dict:
        """Search supplied records only, no access to Sheets or files."""
        q = query.strip().casefold()
        if not q or len(q)>200:
            raise ValueError("Consulta inválida")
        return {"matches":[m.model_dump() for m in records.modes if q in
            " ".join(str(v or "") for v in m.model_dump().values()).casefold()][:20],
            "authority":"retrieval_only"}
    return server

class TokenGate:
    def __init__(self, app):
        self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope,receive,send)
            return
        secret = os.getenv("T26_API_TOKEN","").encode()
        values = [v for k,v in scope["headers"] if k.lower()==b"x-t26-token"]
        if not secret or len(values)!=1 or not hmac.compare_digest(secret,values[0]):
            await JSONResponse({"detail":"MCP no autorizado"},status_code=401)(scope,receive,send)
            return
        await self.app(scope,receive,send)

def install_mcp(app):
    if os.getenv("T26_MCP_HTTP_ENABLED","false").lower() != "true":
        return
    if not os.getenv("T26_API_TOKEN"):
        raise RuntimeError("T26_API_TOKEN requerido para MCP HTTP")
    server = create_server(http=True)
    sub = server.streamable_http_app()
    original = app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(application):
        async with original(application):
            async with server.session_manager.run():
                yield
    app.router.lifespan_context = lifespan
    app.mount("/t26",TokenGate(sub))

if __name__ == "__main__":
    create_server().run(transport="stdio")
