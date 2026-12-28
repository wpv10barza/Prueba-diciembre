# Preparación del despliegue T26 — Databricks Apps

**Fecha:** 20/12/2026, Lima. **Estado:** código LISTO para preparar un despliegue de ensayo en App nueva e independiente. **NO LISTO para ejecutar el despliegue todavía** hasta confirmar los recursos, permisos e identidad de la App en el workspace autorizado. **NO LISTO para producción.** No se creó, inició, actualizó ni desplegó ninguna App; no se ejecutaron los comandos cloud siguientes.

## 1. Trazabilidad y verificación

- Repositorio: `wpv10barza/Prueba-diciembre`.
- La rama preferida `evidencia/t26-windows` no se encontró. Base alternativa: `test/t26-interaccion-coordinacion-20261220`, SHA [d1faec92970010324ae801b793edf685d97b225f](https://github.com/wpv10barza/Prueba-diciembre/commit/d1faec92970010324ae801b793edf685d97b225f).
- Rama preparada: `prep/t26-databricks-20261220`. PR hacia `t26-sandbox`, no hacia main. Incluye los dos commits del PR de pruebas anterior por elección de la base alternativa.
- Commit de código y pruebas verificado a partir del árbol remoto: [7b7d68ce4898aab0c3dc423639b2e9097a266035](https://github.com/wpv10barza/Prueba-diciembre/commit/7b7d68ce4898aab0c3dc423639b2e9097a266035). El commit posterior agrega solo documentación y registros.
- Entorno local Linux, Python 3.12.16, pytest 8.4.2; dependencias resueltas en el registro. Sin credenciales reales, sin conexiones IP de los tests Python, sin acceso a Sheets, sin interacción con el workspace. Las pruebas previas de lectura posterior simulan la escritura en memoria, no modifican Google Sheets.

| Verificación | Obtenido |
|---|---|
| pytest base | 152 aprobadas, 0 fallidas, 1 advertencia (5.19 s) |
| pytest ampliado | 239 aprobadas, 0 fallidas, 1 advertencia (5.48 s) |
| Regresiones añadidas | 87 (85 denegaciones HTTP sobre 17 rutas, flujo autorizado sin Sheets y configuración YAML) |
| check_repo_security.py | PUBLIC_REPO_SECURITY_OK |
| validate_migration.py | MIGRATION_VALIDATED; runtime Databricks-only, 360 registros locales, entrada python app.py |
| Advertencia | Starlette TestClient usa el alias obsoleto anyio.abc.BlockingPortal; no causa fallo |
| Databricks real / Gemini real / App creada | PENDIENTE; no ejecutado |

Registros íntegros: [base](evidencias/despliegue_t26_base.txt), [ejecución y verificaciones](evidencias/despliegue_t26_verificacion.txt). En el desarrollo de las pruebas se corrigió un caso de alias que reutilizaba una propuesta en la misma fila (409 por conflicto de negocio); el caso ahora utiliza filas distintas. No se modificó esa regla funcional.

## 2. Configuración que se desplegaría

La entrada efectiva es `app.yaml`, no `app.with-secrets.example.yaml` (referencia histórica con datos de otra configuración). No usar enlaces, scripts de control cloud, nombres de Apps ni workflows de otros proyectos; se retiró el enlace de control cloud anterior de la página inicial del sandbox.

| Variable | Tipo | Valor / clave de recurso |
|---|---|---|
| GEMINI_API_KEY | recurso Secret | `valueFrom: gemini_api_key` |
| T26_API_TOKEN | recurso Secret | `valueFrom: t26_api_token` |
| ALLOW_SHEET_WRITE | literal | false |
| ALLOW_INSECURE_DEVICE_API | literal | false |
| T26_MCP_HTTP_ENABLED | literal | false |
| GEMINI_MODEL / VOICE_GEMINI_MODEL | literal | gemini-3.8-flash (configuración conservada; disponibilidad real no confirmada) |

No hay valor secreto declarado en YAML; no se configura SPREADSHEET_ID ni credenciales Google. No se agregó ESP32_API_TOKEN: su vinculación como recurso independiente debe autorizarse más adelante, y el endpoint Device API devolverá 503 mientras falte. No reutilizar T26_API_TOKEN como token de dispositivo. MCP HTTP sigue deshabilitado; esto no deshabilita por sí solo las herramientas MCP locales/stdio existentes. La CLI de Databricks y la disponibilidad del modelo no se probaron en el workspace.

## 3. Autorización y seguridad

### 3.1 Hallazgo confirmado

En el commit base, el módulo `app/main.py` protegía las rutas individuales de dispositivo, pero no las de creación, lectura, aprobación, rechazo y aplicación de propuestas; tampoco la consulta global de comandos pendientes ni los alias. El acceso SSO/OAuth y permisos de Databricks Apps pueden controlar quién entra a la App, pero no distinguen automáticamente las operaciones internas de mantenimiento de cada usuario o principal. La App futura no existe, por lo que no se certifican sus ACL reales.

### 3.2 Corrección aplicada

`app/t26_auth.py` centraliza la credencial del operador en la cabecera `X-T26-Token` (compartida con la API FMECA existente). La entrada de OpenAPI usa el esquema T26OperatorToken. Una configuración ausente o en blanco bloquea con 503; cabecera ausente, incorrecta o duplicada bloquea con 401. Se usa comparación de tiempo constante. No se acepta como sustituto el Bearer OAuth del proxy, cabeceras de identidad reenviadas ni el token del ESP32. Todas las rutas de revisión se protegen antes de entrar en su lógica. El error no contiene el valor presentado.

| Grupo | Métodos y rutas protegidas |
|---|---|
| Propuestas | POST /api/review/proposals; GET /api/review/proposals/{id}; POST .../{id}/approve, .../{id}/reject y .../{id}/apply |
| Alias | POST /api/proposal, /proposal, /api/apply y /apply |
| Cola global | GET /api/device/v1/commands/pending |
| Datos/proveedor | GET /api/config, /api/index/sheet/status, /api/sheet/verify, /sheet/verify; POST /api/index/sheet/rebuild, /api/index/sheet/search, /api/extract |
| FMECA | /api/t26/fmeca/* continúa usando el mismo control común |

Se ampliaron las protecciones a consulta de datos reales y consumo de Gemini porque la configuración nueva introduce una credencial del proveedor. Se mantienen los endpoints de salud, el índice determinístico local y el protocolo de autenticación del dispositivo sin cambios. Además, con ALLOW_SHEET_WRITE=false, una aplicación ya aprobada retorna 502 (compatible con el contrato previo de bloqueo) **antes de cualquier llamada a Sheets**, registra el intento bloqueado y conserva approved_not_applied.

Las pruebas deniegan las cinco situaciones de autorización en cada una de las 17 rutas: servidor sin secreto, sin cabecera, credencial incorrecta, token de dispositivo/identidad de proxy sin credencial T26 y cabecera duplicada. Verifican también acceso autorizado y bloqueo real de todas las rutas de aplicación sin invocar el gateway. Los casos anteriores de solo escritura simulada se mantienen con autenticación explícita.

**Límite importante:** este secreto de operador no identifica individualmente al especialista ni implementa RBAC por rol. Debe mantenerse exclusivamente en manos del operador autorizado, no del panel ni del modelo Gemini. Si un cliente externo invocaba las rutas con solo OAuth o token Device API, necesitará adaptación autorizada; ningún repositorio de clientes se modificó. No se ha probado que un cliente existente envíe la cabecera nueva. Para producción, separar permisos de consulta/propuesta y aprobación/aplicación con identidad y auditoría del especialista; no compartir una credencial de aprobación con agentes o participantes generales.

## 4. Requisitos para una futura App nueva (no ejecutar sin autorización)

1. Confirmar workspace correcto, capacidad disponible, nombre de App nuevo e independiente, permisos administrativos mínimos y responsable de costos. Proponer un nombre de ensayo; no asumir que está disponible. No usar la App previa.
2. CLI oficial actual compatible con Databricks Apps (para Git-backed CLI, 1.14.0 o posterior según documentación), Git, PowerShell 7, Python 3.12 para reproducción local y Bash disponible para las pruebas de scripts. No se requiere WSL ni Docker para el runtime.
3. Crear **después de aprobación explícita** un scope dedicado a esta App, sin secretos de otros proyectos. Usar el gestor de secretos Databricks; introducir valores privados mediante el método seguro aprobado por el administrador (p. ej. entrada interactiva). No poner valores en argumentos CLI, YAML, código, historial de consola, capturas ni mensajes. No activar transcripción, Debug/Verbose ni registrar cabeceras. Si se gira un secreto, hacer rotación controlada.
4. Solo cuando se autorice crear la App, vincular su repositorio Git público y desactivar despliegues automáticos. En Settings > Resources > Add resource > Secret, seleccionar los dos secretos y asignar exactamente las claves de recurso `gemini_api_key` y `t26_api_token`. Dar al principal de servicio de la nueva App permiso **Can read** sobre su scope aislado; los permisos se aplican a todo el scope, no a cada secreto. No otorgar Can write ni Can manage al principal para secretos.
5. Configurar permisos App: administrador(es) autorizados con CAN_MANAGE; usuarios/grupo de ensayo expresamente autorizado con CAN_USE; revisar herencias y eliminar acceso amplio no previsto. No sustituir las ACL completas con set-permissions sin revisar qué se conserva. El operador/especialista es quien custodia T26_API_TOKEN; no derivarlo de Gemini ni del token de dispositivo. No publicar el URL a terceros.
6. No configurar datos, credenciales ni recursos reales de Google Sheets; conservar la escritura deshabilitada. No cambiar firmware ni su URL. Mantener MCP HTTP desactivado. No copiar un ID de Sheets de archivos de ejemplo. Revisar presupuesto/cuota y modelo disponible de Gemini privado en el proyecto autorizado.

## 5. PowerShell: preparación y verificación

### 5.1 Reproducir localmente, sin tocar Databricks

Estos comandos son una guía para Windows. La evidencia adjunta se ejecutó en Linux, no se certificó PowerShell en este turno. Ejecutar en un entorno de prueba aislado, sin perfiles o variables con credenciales:

```powershell
git clone --branch prep/t26-databricks-20261220 --single-branch https://github.com/wpv10barza/Prueba-diciembre.git t26-app-prep
Set-Location t26-app-prep
git checkout --detach 7b7d68ce4898aab0c3dc423639b2e9097a266035
git rev-parse HEAD
python -m venv .venv
$Py = Join-Path $PWD '.venv\Scripts\python.exe'
& $Py -m pip install -r requirements.txt
# Eliminar credenciales del entorno de este proceso de prueba.
'GEMINI_API_KEY','T26_API_TOKEN','ESP32_API_TOKEN','GOOGLE_API_KEY',
'GOOGLE_ACCESS_TOKEN','GOOGLE_SERVICE_ACCOUNT_JSON','SPREADSHEET_ID',
'DATABRICKS_TOKEN','DATABRICKS_CLIENT_SECRET','DATABRICKS_APP_PORT',
'DATABRICKS_RUNTIME_VERSION','HISTORY_LOG_PATH','VOICE_DRAFT_STORE_PATH',
'OTA_VOLUME_PATH' | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
$env:ALLOW_SHEET_WRITE = 'false'
$env:ALLOW_INSECURE_DEVICE_API = 'false'
$env:T26_MCP_HTTP_ENABLED = 'false'
$env:PYTHONPATH = (Join-Path $PWD 'docs\evidencias')
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& $Py -m pytest -p offline_guard -o addopts='' -ra
if ($LASTEXITCODE -ne 0) { throw 'pytest no aprobado' }
& $Py scripts/check_repo_security.py
if ($LASTEXITCODE -ne 0) { throw 'auditoria de repositorio no aprobada' }
& $Py scripts/validate_migration.py
if ($LASTEXITCODE -ne 0) { throw 'migracion no aprobada' }
```

Para igualar versiones indirectas, consultar `docs/evidencias/despliegue_t26_verificacion.txt` en la rama de preparación, no en la copia separada del commit de código anterior. La instalación usa red antes del ensayo; no usar credenciales de Databricks o Google para las pruebas.

### 5.2 Preflight cloud (futuro, solo lectura)

Después de autorizar el acceso al workspace e identificar la App nueva:

```powershell
$WorkspaceHost = Read-Host 'URL del workspace autorizado (no la URL del ESP32)'
$Profile = 't26-ensayo'
$AppName = Read-Host 'Nombre verificado de la App nueva T26'
databricks --version
databricks auth login --host $WorkspaceHost --profile $Profile
databricks apps get $AppName --profile $Profile
databricks apps get-permissions $AppName --profile $Profile
```

El inicio OAuth abre el navegador y gestiona su caché de sesión; nunca mostrar/copiar esa caché. Revisar la salida local y no publicarla si contiene identificadores privados. Si la App no existe, detenerse: su creación queda fuera de la entrega. Comprobar en UI las asociaciones de recursos y ACL, sin mostrar valores.

### 5.3 Despliegue manual (futuro, NO EJECUTAR AHORA)

Únicamente tras autorización explícita, recursos vinculados y preflight aprobado. Seleccionar la App nueva, verificar que está asociada al repositorio correcto, sin auto-deploy y con el código del commit auditado. Para App Git-backed, fijar SHA, no usar main:

```powershell
$ApprovedSha = '7b7d68ce4898aab0c3dc423639b2e9097a266035'
# Verificar nombre, workspace, permisos y recursos de App antes de ejecutar.
# SOLO CON AUTORIZACION:
# databricks apps deploy $AppName --git-commit $ApprovedSha --profile $Profile
# databricks apps get $AppName --profile $Profile
# databricks apps list-deployments $AppName --profile $Profile
```

Si el workspace no admite Git-backed Apps, alternativa autorizada: preparar un directorio que solo contenga archivos del commit aprobado, sin .git, .venv, secretos ni datos. Revisar destino independiente bajo /Users; primero ejecutar `databricks sync --dry-run <directorio-revisado> <destino-workspace> --profile t26-ensayo`. Solo después de autorizar la subida y el despliegue, usar `databricks sync --full` al mismo destino seguido de `databricks apps deploy <app-nueva> --source-code-path <destino-workspace> --profile t26-ensayo`. No usar una carpeta ya asociada a producción.

### 5.4 Verificación posterior (futura, PENDIENTE)

Desde un usuario autorizado por SSO, abrir el URL que devuelve Databricks para la App nueva (no cambiar el URL del ESP32). En `/docs` se puede introducir privadamente la credencial de operador mediante Authorize del esquema T26OperatorToken; no guardarla en navegador compartido ni capturar pantalla del cuadro de autenticación. Para comprobaciones anónimas y credencial incorrecta usar una ventana privada sin sesión y confirmar el control de la plataforma (puede responder 401/403 o redirigir a login). Una vez autenticado en el proxy:

| Verificación de ensayo | Criterio de aceptación (no ejecutado en cloud) |
|---|---|
| GET /api/health | 200, runtime=databricks, ok=true, sheet_write_enabled=false, gemini_configured=true (configurado, no inferencia) |
| Rutas protegidas sin token / token incorrecto | 401; 503 si falta recurso T26 en el servidor (corregir configuración antes de seguir) |
| GET /api/device/v1/commands/pending con token operador | 200; cola vacía o únicamente comandos sintéticos del ensayo |
| POST /api/t26/fmeca/assess con token operador | 200; entrada sintética mode_id=TEST-M1, severity=9, occurrence=1, detection=1; RPN=9 (esperado, no medición) |
| /t26/mcp | No montado; 404 en backend, sujeto al proxy |
| Device API | 503 para operaciones autenticadas sin secret de dispositivo aún; no configurar modo inseguro |
| Gemini | Con aprobación de uso/cuota, un ensayo sintético no sensible de suggest; verificar modelo y respuesta real por separado; solo propuesta pendiente de revisión |
| Sheets | Sin configuración real; verificar flag false, no ejecutar actualización ni lectura de un documento real |
| Permisos | Comprobar que cuenta no autorizada no entra, principal del panel no puede aprobar, y operador solo autorizado accede; registrar resultados sin claves |

Evitar pruebas de aplicación en nube mientras no se apruebe una instancia controlada. No confundir el resultado de un mock con evidencia de lectura o escritura en Google Sheets. No registrar cabeceras ni cuerpos sensibles, no ejecutar `databricks auth token` sin capturar privadamente su salida, no copiar tokens desde el navegador. Para una futura comprobación de Gemini, documentar ID del modelo realmente accesible, éxito/fallo y propio dato sintético, sin claves.

## 6. Reversión (solo guía; no ejecutada)

- Si falla preflight o cualquier verificación: detener procedimiento, mantener escritura false y MCP HTTP desactivado, no cambiar la URL del panel.
- Si después de un despliegue autorizado falla la App nueva, el operador con CAN_MANAGE verifica nombre y workspace y usa `databricks apps stop <app-nueva> --profile t26-ensayo` previa autorización; no detiene otras Apps. Revisar estado STOPPED.
- Al tratarse de una App nueva, podría no existir una versión anterior segura. No redeplegar automáticamente la base previa sin corrección de autorización. Solo redeplegar SHA anterior auditado y aprobado con los mismos recursos/ACL y escritura false; si no existe, dejarla detenida.
- Revocar acceso del principal al scope dedicado si se abandona el ensayo; rotar credenciales expuestas con autorización. No borrar scopes ni recursos compartidos. El PR permanece sin fusionar; la reversión en Git se haría por otro PR, no por force-push a main o t26-sandbox.

## 7. Pendientes para producción

| Pendiente | Evidencia necesaria |
|---|---|
| ESP32 físico | Confirmar versión/commit instalado, credenciales de dispositivo independientes, conexión y URL autorizada, recepción/confirmación/rechazo, visualización y desconexión/reconexión mediante fotos y logs anonimizados. Adaptar cliente externo al contrato de operador si corresponde. |
| TareaId | Conciliar identificadores reales FMECA/Data por coincidencia unívoca y modo de falla; casos sin ID, fórmulas no verificadas o duplicados requieren revisión. No inventar IDs ni mapear por nombre solamente. |
| Especialista | Identificar responsable autorizado; separar poder de aprobar/aplicar de propuesta/consulta mediante identidad individual, roles y trazabilidad; definir reglas y límites. Gemini no aprueba ni escribe. |
| Google Sheets real | Autorización formal, hoja aislada de ensayo, permisos mínimos, encabezados, mapeo y TareaId comprobados, lectura posterior, política de errores sin exponer datos/credenciales y evidencia verificable. Mantener ALLOW_SHEET_WRITE=false hasta autorización separada. |
| Databricks / Gemini | App nueva, recursos Secret, ACL reales, prueba de acceso con distintos perfiles, disponibilidad del modelo y cuotas, ejecución real autorizada, captura de logs anonimizados; verificar que no hay secretos en logs de proveedores. |
| Persistencia/auditoría | Los almacenes de comandos y propuestas en memoria no garantizan recuperación tras reinicio; definir persistencia y trazabilidad apropiadas antes de uso productivo. |

## 8. Referencias oficiales consultadas

Documentación oficial Databricks (AWS; confirmar equivalentes del proveedor cloud concreto del workspace):

- [Conceptos de identidad y acceso](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/key-concepts).
- [Autorización](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/auth).
- [Permisos App](https://docs.databricks.com/gcp/en/dev-tools/databricks-apps/permissions).
- [Recursos Secret y valueFrom](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/secrets).
- [Despliegue y reversión](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/deploy).
- [CLI Apps](https://docs.databricks.com/aws/en/dev-tools/cli/reference/apps-commands).
- [CLI sync](https://docs.databricks.com/aws/en/dev-tools/cli/reference/sync-commands).
- [OAuth U2M](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-u2m).

**Decisión final:** preparación local aprobada; ejecución del despliegue NO LISTA hasta aprobación y comprobación de recursos/ACL de la nueva App. Producción NO LISTA por los pendientes indicados. Ningún dato experimental ni ejecución cloud se presupone.
