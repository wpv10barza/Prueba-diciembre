"""Run from the repository root, with Codespaces secrets already loaded."""
import json
import os
from pathlib import Path
import re

REQUIRED = ("GEMINI_API_KEY", "ESP32_API_TOKEN", "T26_API_TOKEN",
            "GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID")
MODEL = "gemini-3.5-flash-lite"
EXAMPLE = Path(__file__).with_name("app.with-secrets.example.yaml")


def configure(env, example=EXAMPLE):
    missing = [k for k in REQUIRED if not env.get(k, "").strip()]
    if missing:
        raise SystemExit("Faltan secretos: " + ", ".join(missing))
    try:
        block = example.read_text(encoding="utf8")
    except OSError:
        raise SystemExit("No se pudo leer la referencia de SPREADSHEET_ID")
    ids = re.findall(r"""name:\s*SPREADSHEET_ID\s+value:\s*["']?([\w-]+)""", block)
    sid = env["SPREADSHEET_ID"]
    if not ids or sid in ids or not re.fullmatch(r"[A-Za-z0-9_-]{20,}", sid):
        raise SystemExit("SPREADSHEET_ID bloqueado. Usa únicamente el ID de la copia.")
    tokens = [env["ESP32_API_TOKEN"], env["T26_API_TOKEN"]]
    if len(set(tokens)) != 2 or any(not re.fullmatch(r"[!-~]{32,}", t) for t in tokens):
        raise SystemExit("Usa dos tokens distintos de 32 o más caracteres ASCII sin espacios.")
    try:
        info = json.loads(env["GOOGLE_SERVICE_ACCOUNT_JSON"])
        if (info["type"] != "service_account" or not info["client_email"]
                or not info["private_key"] or info["token_uri"] != "https://oauth2.googleapis.com/token"):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise SystemExit("GOOGLE_SERVICE_ACCOUNT_JSON inválido o incompleto")
    env.update(ALLOW_SHEET_WRITE="true", SHEET_NAME="Data", HEADER_ROW="4",
               GEMINI_MODEL=MODEL, VOICE_GEMINI_MODEL=MODEL,
               GOOGLE_ACCESS_TOKEN="", GOOGLE_API_KEY="", ALLOW_INSECURE_DEVICE_API="false")


def check(settings, gateway, probe):
    try:
        if not gateway.verify_template()["ok"]:
            raise SystemExit("Plantilla incorrecta. Revisa Data!A4:AF4.")
    except Exception:
        raise SystemExit("Sheets inaccesible. Revisa API, JSON, copia y permisos.")
    try:
        if not probe(settings.gemini_api_key, MODEL):
            raise SystemExit("Gemini sin respuesta. Revisa el modelo y la cuota gratuita.")
    except Exception:
        raise SystemExit("Gemini falló. Revisa GEMINI_API_KEY, modelo y cuota gratuita.")


def allowed(method, path):
    if method == "GET":
        return path in {"/panel", "/panel/mobile.js"} or bool(
            re.fullmatch(r"/api/panel/row/[0-9]+", path))
    return method == "POST" and (path in {
        "/api/device/v1/voice/transcribe", "/api/extract", "/api/index/sheet/rebuild",
        "/api/index/sheet/search", "/api/review/proposals"} or bool(
            re.fullmatch(r"/api/review/proposals/[a-zA-Z0-9_-]+/(approve|apply)", path)))


def main():
    configure(os.environ)
    os.environ["T26_PANEL_ONLY"] = "1"
    from app.config import Settings
    from app.google_sheets import SheetsGateway
    from app.voice_3c import probe_gemini
    settings = Settings()
    check(settings, SheetsGateway(settings), probe_gemini)
    from app.main import app
    from fastapi.responses import Response
    import uvicorn

    @app.middleware("http")
    async def panel_only(request, call_next):
        if not allowed(request.method, request.url.path):
            return Response(status_code=404)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        if response.status_code >= 400:
            # Temporary T26 diagnostics. Never print IDs, queries or bodies.
            route = getattr(request.scope.get("route"), "path", None)
            print(f"[T26 ERROR] {request.method} {route or 'unmatched'} "
                  f"HTTP {response.status_code}", flush=True)
            return Response(status_code=response.status_code,
                            headers={"Cache-Control": "no-store"})
        return response

    print("Plantilla Data!A4:AF4 y Gemini verificados. Panel disponible en /panel.")
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
