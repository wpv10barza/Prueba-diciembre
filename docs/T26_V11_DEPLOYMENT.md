# T26 V11 — development candidate, not production

Origin backend: wpv10barza/asistente-de-databricks--erp at 726dc2fa11282f97c26cb44c67cc7213c9b00633.
Target: wpv10barza/Prueba-diciembre, branch t26-sandbox.
The original 55-file snapshot was verified by blob SHA before modifications. The three former workflows remain inactive in reference-workflows. Static tests now inspect these inactive copies; their assertions are unchanged.

## Local setup
Python 3.11. Install requirements.txt, run pytest and python app.py. Use synthetic input only in this public repository.
The original ESP32 endpoints remain; physical firmware and its URL are not changed.
FMECA API: POST /api/t26/fmeca/assess, /prioritize, /suggest. Header X-T26-Token; configure T26_API_TOKEN using a secret binding. Without this secret the API fails closed.
Input example (synthetic): {"mode_id":"TEST-M1","task_id":"TEST-T1","severity":9,"occurrence":1,"detection":1}.
Outputs are proposals, never approval or applied changes. A missing score remains null, even when severity independently establishes criticality. Conservative aggregation and tie-break rule require specialist review.
Read-only workbook audit: python scripts/audit_fmeca_workbook.py /private/path/file.xlsx. Do not upload original workbooks or detailed outputs to GitHub. Reconciliation requires exact unique TareaId and corroborated mode. The FMK template's missing IDs cannot be invented.

## Gemini
Existing interpreter preserved. New structured FMECA proposals use google-genai and strict local validation. Configure GEMINI_API_KEY and GEMINI_MODEL through authorized resources; simulated test generators are not API evidence. The authenticated /suggest route returns prompt and raw JSON for authorized evidence collection; never publish sensitive responses. Real model access not established by CI.

## MCP
Official Python SDK v1 maintenance line (mcp>=1.29.1,<2), selected to avoid a major-version migration.
Stdio: python -m app.fmeca_mcp. Tools assess_mode, prioritize_tasks, search_modes operate exclusively on supplied data. No direct write capability.
HTTP: set T26_MCP_HTTP_ENABLED=true, T26_API_TOKEN, T26_MCP_ALLOWED_HOSTS (exact authorized hostname, optionally host:port), T26_MCP_ALLOWED_ORIGINS if needed; mount /t26/mcp. X-T26-Token required. Keep disabled until independent Databricks proxy and host validation pass. Authenticated POST /api/t26/fmeca/suggest-mcp implements controlled Gemini tool selection and a real local stdio MCP client. Model calls cannot supply arbitrary records, identifiers, URLs or executable commands. A second structured proposal is validated independently. Model selection and final generation are simulated in CI; live Gemini and Databricks HTTP transport still require verification.
References: https://py.sdk.modelcontextprotocol.io/v1/ and https://ai.google.dev/gemini-api/docs/structured-output

## Databricks
No old workspace/app binding in databricks.yml, no default sheet ID in runtime config. app.yaml starts with no service bindings and writes disabled. Create a separate App manually after authorization and reviewed merge into new main. Configure only separate authorized secrets/identity/resources; keep ALLOW_SHEET_WRITE=false. Verify health, logs, exact Git commit, endpoints, MCP transport and Gemini model before any cutover. Do not run legacy Termux scripts or disabled workflows against prior infrastructure. Never point the physical ESP32 to the new URL without approval.
Rollback: redeploy previous verified commit on the new App or stop that App; preserve old App and its data.
No production deployment, physical device trial, real Gemini call or experimental OE1–OE3 result is implied by unit tests.
