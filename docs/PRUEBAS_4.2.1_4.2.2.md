# Pruebas de interacción ESP32-S3 y coordinación API Backend

**Tesis T26 — 3.3.1 / 4.2.1 y 3.3.2 / 4.2.2**  
Autor: William Alexander Polo Valerio | Fecha de ejecución: 20/12/2026 (Lima).

## 1. Alcance, versiones y condiciones

- Backend: `wpv10barza/Prueba-diciembre`, base `t26-sandbox` en [0621b96b2eb78352aa384da2c6025587b5c0e6ee](https://github.com/wpv10barza/Prueba-diciembre/commit/0621b96b2eb78352aa384da2c6025587b5c0e6ee).
- Commit probado con los casos adicionales: [86258168e5cde256ffb8d54dc873892f80c85db8](https://github.com/wpv10barza/Prueba-diciembre/commit/86258168e5cde256ffb8d54dc873892f80c85db8). Los archivos de documentación y evidencia se agregan posteriormente; no alteran el código probado.
- Firmware de referencia, en solo lectura: `wpv10barza/erp-mantto-esp32`, [59073909f073d71c8b9a05c3f288f47056985fa2](https://github.com/wpv10barza/erp-mantto-esp32/commit/59073909f073d71c8b9a05c3f288f47056985fa2), versión declarada 2.7.9. El sandbox del backend no contiene el firmware ejecutable del panel.
- Linux, Python 3.12.16, pytest 8.4.2, FastAPI 0.116.1, HTTPX 0.28.1, Starlette 0.47.3, AnyIO 4.16.0. Dependencias completas en el registro final.
- Pruebas de software en proceso mediante `TestClient`, almacenes en memoria/temporales, datos de prueba, tokens ficticios, escritura deshabilitada, sin credenciales de servicios y con bloqueo de conexiones IP mediante el plugin de evidencia `offline_guard.py`.
- Sin despliegue, sin acceso a Sheets real, sin cambio de URL del panel, sin actualización OTA, sin compilación ni conexión a un ESP32 físico. Las pruebas de voz, Sheets y Gemini de las suites usan sustitutos cuando corresponde; sus nombres no acreditan llamadas reales.
- El flujo técnico diferencia confirmación local (enviar una instrucción) de aprobación de un especialista (revisión web). Ninguna de las dos implica por sí sola una escritura efectiva.

## 2. Verificación del código

### 2.1 Sistema 1 — Interacción

| Componente | Ubicación verificable | Estado y alcance |
|---|---|---|
| Hardware y pantalla | Firmware: `platformio.ini`, `include/panel_gpio.h`, `src/main.cpp`, `platformio/src/panel_4848s040/main.cpp` | Código de Arduino-GFX 1.5.9, pantalla RGB 480 × 480 con secuencia ST7701 type9, sondeo GT911 por I²C y definición PSRAM/Flash 16 MB en configuración de compilación. No se midieron memoria, pantalla ni tacto físicamente. No se atribuye LVGL al firmware C++ examinado. |
| Borrador y edición | `pollVoiceDraft`, `openReceivedVoiceInEditor`, `handleTouch`, `include/editor_components.h` y `virtual_keyboard.h` | Recepción de texto, presentación y ACK de entrega al editor; Enter encola el envío explícito. No se envía automáticamente el borrador de voz; el editor permite limpiar y editar antes del envío. |
| Envío y espera | `send3CCommand`, `pollCommandStatus` | POST JSON al backend; exige identificador de comando; muestra revisión web pendiente. Consulta los estados y diferencia aprobado sin aplicar, rechazo, error y aplicación. |
| Conectividad | `networkWorker`, `loop`, `send3CCommand`, `include/app_config.h` | Si no hay Wi-Fi, envío retorna 503 internamente y muestra falta de Internet; el worker suspende consultas mientras está desconectado y el bucle reintenta Wi-Fi. Sondeo configurado 2500 ms inicialmente y 10000 ms en reposo, reintento Wi-Fi 10000 ms. Son parámetros, no latencias medidas. |
| OTA | Backend `app/firmware_ota.py` / `app/main.py`; firmware rutas FOTA | Se comprobaron contratos del catálogo y autenticación con binarios de prueba. No se instaló firmware ni se efectuó FOTA. |
| Pendientes | Equipo físico y servicio autorizado aislado | Arranque, tacto, aprobación/rechazo visual, desconexión/reconexión real, conservación del editor, latencias y ejecución del firmware instalado: PENDIENTE. |

### 2.2 Sistema 2 — Coordinación

| Componente | Ubicación | Estado y alcance |
|---|---|---|
| Salud | `app/main.py::health`, `device_health` | Disponibles y probados localmente. Índice de 360 registros de la fuente local incluida; no prueba una planta real. |
| Autenticación | `app/main.py::_device_authorization`, `app/device_store.py::verify_device_token` | Sin configuración segura: 503; token no proporcionado o incorrecto con configuración: 401; validación del token con comparación segura. |
| Recepción y duplicados | `enqueue_device_command`, `normalize_device_command`, `DeviceCommandStore.enqueue` | Aceptación HTTP 200 y estado `pending_confirmation`; idempotencia por par dispositivo/request_id, limitada a la memoria y al TTL de 15 min (50 comandos de capacidad). No persiste la cola de comandos tras reinicio. |
| Propuesta y consulta | `get_device_command`, `create_review_proposal`, `approve_review_proposal`, `reject_review_proposal` | Ruta autenticada de consulta individual; transición a `pending_review`, `approved_not_applied` o `rejected`. El flujo de aprobación no implica aplicación. |
| Configuración cloud | `app.yaml`, `databricks.yml`, `app/config.py` | Arquitectura preparada para Databricks Apps; no se verificó un runtime desplegado en esta ejecución. |
| Observación de seguridad | `pending_device_command`, rutas web de revisión | La consulta global de pendientes y las rutas web de revisión no invocan `_device_authorization` en el código local; no se ha verificado el control SSO/ACL externo en Databricks. No se modificó este comportamiento para no ampliar el alcance. Antes de pruebas conectadas verificar aislamiento y autorización de la instancia. |

## 3. Matriz del sistema 1 (3.3.1 y 4.2.1)

**Prueba técnica:** recepción, confirmación, rechazo, visualización de estado y pérdida de conectividad del sistema de interacción.  
Los resultados de software corresponden al contrato ASGI o al código fuente; no al dispositivo físico.

| ID | Objetivo | Precondiciones | Pasos | Entrada | Esperado (código) | Obtenido | Cumple | Evidencia |
|---|---|---|---|---|---|---|---|---|
| I-S01 | Recibir borrador | Almacén de voz vacío, token ficticio | POST draft, GET inbox/panel, ACK; consultar estado | Texto sintético + dispositivo/request_id | HTTP 202, revisión local requerida, texto y ACK 200, `delivered_to_editor`, `sheets_modified=false` | Aserciones satisfechas en ASGI; entrega al editor representada por ACK simulado | Sí, contrato | test_voice_3c.py::test_voice_drafts_are_for_editor_not_sheets; registro pytest |
| I-S02 | Confirmar localmente | Código fuente del firmware de referencia | Ejecutar verificaciones de editor y buffer | Instrucción editable; Enter | `handleTouch` utiliza el buffer y encola Send3C; el borrador no autoenvía | Contratos estáticos PASS; POST en contrato de API 200 `pending_confirmation` | Sí, estático/ASGI; tacto PENDIENTE | test_command_editor_integration.py, command_buffer_regression.py, test_voice_cloud_contract.py; test_command_submission_retry_and_authenticated_status |
| I-S03 | Recibir rechazo | Comando sintético vinculado a propuesta local | POST, crear propuesta, rechazar y GET estado | ID devuelto; fila 7 ficticia | HTTP 200 y `rejected`, motivo humano; firmware muestra «RECHAZADO: SIN CAMBIOS» | Estado y motivo comprobados; rama de pantalla verificada estáticamente | Sí, contrato; pantalla PENDIENTE | test_device_status_poll_observes_human_rejection; test_panel_state_contract.py |
| I-S04 | Mostrar estados sin confundir aprobación y aplicación | Comando y propuesta local | Consultar tras registro, revisión y aprobación | ID de comando | `pending_confirmation` / `pending_review` / `approved_not_applied`; firmware mantiene pendiente y «APROBADO: SIN APLICAR» | Aserciones y contratos estáticos satisfechos; no se afirmó aplicación | Sí, contrato; pantalla PENDIENTE | test_command_submission_retry_and_authenticated_status; test_device_status_poll_observes_human_rejection; test_device_status_poll_distinguishes_approval_from_application; test_command_flow_contract.py |
| I-S05 | Pérdida de conexión | Código fuente del firmware | Inspeccionar guardas Wi-Fi y ejecutar contrato de red | Wi-Fi no conectado (condición de código) | `send3CCommand`: 503 interno, modo Offline; worker omite consultas y reconecta | Contrato de red PASS y guardas localizadas; no se provocó pérdida física ni se ejecutó el C++ de este flujo | Parcial (estático); ejecución PENDIENTE | test_wifi_source.py, test_async_white_ui_contract.py, src/main.cpp::send3CCommand/networkWorker/loop |
| I-S06 | Catálogo OTA seguro | Manifiestos/bytes temporales | Consultar rutas status/latest y by-commit, provocar datos inválidos | Versiones y binarios sintéticos | Rechazo de versiones/integridad incorrectas; 401 sin token, 503 sin manifiesto, HTTP 200 con manifiesto válido | 9 pruebas OTA aprobadas | Sí, contrato; no se instaló nada | test_firmware_ota.py; registro pytest |
| I-F01 | Encendido/pantalla/tacto | Panel físico; red bloqueada | Arranque y editar texto | Texto sintético sin envío | Pantalla inicial y editor operativos; diagnóstico serial | PENDIENTE | PENDIENTE | Capturas P01–P02 |
| I-F02 | Recibir borrador | Sandbox aislado ya autorizado | Enviar borrador sintético y observar editor | Texto de prueba | Editor muestra borrador sin envío; ACK | PENDIENTE | PENDIENTE | P03 |
| I-F03 | Confirmar envío local | P03 realizada; sandbox comprobado | Pulsar Enter y observar estado | Texto confirmado | Solicitud posterior a Enter; espera de revisión web, no escritura | PENDIENTE | PENDIENTE | P04 |
| I-F04 | Mostrar rechazo/aprobación | Propuesta sintética, sin aplicar | Rechazar primera; aprobar segunda sin aplicar; observar ambos | Dos comandos sintéticos diferentes | Rechazo terminal; aprobación pendiente sin aplicar | PENDIENTE | PENDIENTE | P05–P06 |
| I-F05 | Desconexión y recuperación | Conexión al sandbox controlada | Deshabilitar red de prueba y restaurarla; observar envío y sondeo | Interrupción real del enlace | Indicación offline/reconexión, sin éxito ficticio; registrar resultado | PENDIENTE | PENDIENTE | P07 |

## 4. Matriz del sistema 2 (3.3.2 y 4.2.2)

**Prueba técnica:** funcionamiento de los endpoints de coordinación, autenticación, idempotencia y consulta de estados del backend. Todos los casos de esta tabla son de software local; la integración con Databricks desplegado es PENDIENTE.

| ID | Objetivo | Precondiciones | Pasos | Entrada | Esperado (código) | Obtenido | Cumple | Evidencia |
|---|---|---|---|---|---|---|---|---|
| C-S01 | Salud | ASGI local seguro | GET /api/health | Sin cuerpo | 200, ok=true, 360 registros, escritura=false, confirmación humana=true | Aserciones satisfechas | Sí, local | test_core.py::test_health_is_cloud_safe_by_default |
| C-S02 | Sin configuración de token | Token del servidor vacío, modo inseguro=false | POST /api/device/v1/commands | JSON válido | HTTP 503; no habilitar API sin token | HTTP 503 comprobado | Sí, local | test_device_api.py::test_device_api_fails_closed_without_token |
| C-S03 | Sin token del cliente | Token ficticio configurado | POST comandos sin cabecera | JSON válido | HTTP 401, «Token del dispositivo inválido.»; cola vacía | Aserciones satisfechas | Sí, local | test_command_endpoint_rejects_missing_or_bad_token[missing] |
| C-S04 | Token incorrecto | Token ficticio configurado | POST con cabecera incorrecta | Token ficticio erróneo | HTTP 401, mismo mensaje y cola vacía | Aserciones satisfechas | Sí, local | test_command_endpoint_rejects_missing_or_bad_token[incorrect] |
| C-S05 | Comando válido | Cola vacía y token ficticio válido | POST comandos | device_id=test-panel; request_id=test-request-001; texto sintético | 200, command_id, `pending_confirmation`, duplicate=false y requires_human_confirmation=true | Aserciones satisfechas | Sí, local | test_command_submission_retry_and_authenticated_status |
| C-S06 | Comando repetido | C-S05 | Repetir POST idéntico | Mismo device_id y request_id | 200, mismo command_id, duplicate=true | Aserciones satisfechas | Sí, local | test_command_submission_retry_and_authenticated_status; test_device_store_is_idempotent |
| C-S07 | Comando inválido | Cola vacía, token válido | POST con texto vacío, ID no permitido y sin texto | Espacios; «bad device»; ausencia de text | 400, «text es obligatorio.»; 400, «device_id contiene caracteres no permitidos.»; 422 por esquema; sin alta en cola | Los tres casos pasaron | Sí, local | test_invalid_command_does_not_enter_queue[blank-text/bad-device/missing-text] |
| C-S08 | Consulta de estado | Comando registrado | GET status_path con/sin token y GET ID inexistente | ID devuelto / no existente | 200 y objeto command; 401 sin token; 404 «Comando no encontrado o vencido.» | Aserciones satisfechas | Sí, local | test_command_submission_retry_and_authenticated_status |
| C-S09 | Propagación de rechazo | Comando vinculado a propuesta | POST propuesta, GET, POST reject, GET | Fila/operación ficticias; no aplicar | 201 propuesta, `pending_review`, 200 rechazo y `rejected` | Aserciones satisfechas; no cambios Sheets | Sí, local | test_device_status_poll_observes_human_rejection |
| C-S10 | Aprobación sin escritura | Propuesta sintética | POST approve; GET estado | ID de propuesta | 200, `approved_not_applied`, texto de no modificación | Aserciones satisfechas; no cambios Sheets | Sí, local | test_device_status_poll_distinguishes_approval_from_application; test_linked_proposal_updates_status_without_sheet_write |
| C-F01 | Runtime externo | Instancia de ensayo aislada ya autorizada; no desplegar | Repetir contratos desde panel/cliente y verificar logs | Datos sintéticos, sin aplicar cambios | Coincidencia con contrato local y control de permisos | PENDIENTE: no se contactó el servicio externo | PENDIENTE | Registro autenticado del entorno controlado y logs |

Los identificadores de pruebas nuevos sin prefijo de archivo pertenecen a `tests/test_interaccion_coordinacion_t26.py`. Los resultados «Sí» significan que pasaron las aserciones del alcance indicado, no que una captura de hardware o evaluación industrial exista. Algunas pruebas cubren varias filas; no sumar las filas como si fueran ejecuciones independientes.

## 5. Resultado de ejecución y advertencia

| Suite solicitada | Base aprobadas / total | Con ampliación aprobadas / total |
|---|---:|---:|
| tests/test_voice_3c.py | 19 / 19 | 19 / 19 |
| tests/test_firmware_ota.py | 9 / 9 | 9 / 9 |
| tests/test_core.py | 6 / 6 | 6 / 6 |
| tests/test_device_api.py | 7 / 7 | 7 / 7 |
| tests/test_interaccion_coordinacion_t26.py | No existía | 8 / 8 |
| **Total pytest** | **41 / 41** | **49 / 49** |

- Base: 41 aprobadas, 0 fallidas, 1 advertencia, 0.84 s.
- Ampliación: 49 aprobadas, 0 fallidas, 1 advertencia, 0.84 s.
- Advertencia exacta: `DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.` Procede de Starlette testclient.py:51. No constituye un fallo de prueba y no se modificaron versiones ni lógica de producción para ocultarla.
- Firmware: 7 scripts de comprobación del código fuente ejecutados satisfactoriamente. No se contabilizan como pytest ni como pruebas físicas.
- Los tiempos son los que reportó pytest, no tiempos de interacción con el ESP32 ni resultados de mantenimiento.

**Registros completos:** [pytest base](evidencias/pytest_base_4.2.1_4.2.2.txt), [pytest ampliación](evidencias/pytest_4.2.1_4.2.2.txt), [contratos estáticos del firmware](evidencias/firmware_contratos_4.2.1.txt). No se ejecutó un workflow de CI; el workflow de la rama base solo selecciona push a t26-sandbox, PR a main y ejecución manual. El PR se dirige a t26-sandbox.

### Reproducción local (Linux)

Desde una copia de la rama de pruebas, sin secretos ni servicios reales:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
root="$PWD"
tmp_home="$(mktemp -d)"
env -i PATH="$root/.venv/bin:/usr/bin:/bin" HOME="$tmp_home" LANG=C.UTF-8 \
  TZ=America/Lima PYTHONPATH="$root/docs/evidencias" \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ALLOW_SHEET_WRITE=false \
  ALLOW_INSECURE_DEVICE_API=false T26_MCP_HTTP_ENABLED=false \
  "$root/.venv/bin/python" -m pytest -p offline_guard -o addopts='' -vv -ra -W default \
    tests/test_voice_3c.py tests/test_firmware_ota.py tests/test_core.py \
    tests/test_device_api.py tests/test_interaccion_coordinacion_t26.py
```

El marcador temporal HOME y el entorno vacío evitan utilizar credenciales ambientales; el plugin impide conexiones IP por sockets Python y el fixture bloquea el gateway Sheets en los casos añadidos. La instalación de dependencias es previa al ensayo; las versiones resueltas están en la salida adjunta.

## 6. Guía de prueba física ESP32-S3 (PENDIENTE)

**Requisito de seguridad:** no cambiar URL, credenciales, NVS ni firmware; no hacer OTA, no ejecutar scripts de despliegue, no pulsar Aplicar. Si el panel apunta a producción o no existe un sandbox previamente autorizado con datos y tokens exclusivamente de prueba y sin Sheets real, **no conectar al backend**; realizar solo arranque/edición sin red. Cualquier cambio de URL queda sujeto a autorización del autor. El backend local de pytest no es automáticamente accesible desde el panel.

### Preparación

1. Identificar el panel Guition ESP32-S3-4848S040, cable USB de datos y alimentación compatible. Registrar fecha, hora, operador, referencia de placa y versión de firmware realmente instalada en el arranque; no asumir que coincide con el SHA de referencia.
2. Con el punto de acceso de prueba apagado, conectar solo USB y abrir un monitor serie a **115200 baud** (según `platformio.ini`); si PlatformIO ya está instalado, `pio device monitor --port <PUERTO> --baud 115200` (solo monitor, sin upload). Se puede guardar texto desde el terminal local; mantener la red bloqueada.
3. Guardar fotos y logs originales localmente, con nombres de caso y fecha. Crear copias anonimizadas antes de compartir. No revelar SSID, IP privadas, URL de instancia, credenciales, tokens, identificadores personales ni información de planta. No publicar secretos aun cuando aparezcan en un log de error.
4. Si hay una instancia **ya existente** y autorizada para ensayo, comprobar por un medio de solo lectura que la URL actual corresponde a esa instancia, escritura deshabilitada, servicios externos sustituidos y permisos del especialista de prueba. No usar claves reales. Si esto no es verificable, dejar P03–P07 pendientes.

### Evidencias a capturar

| Evidencia | Prueba / acción | Foto o video exacto | Registro esperado según código (no resultado real) |
|---|---|---|---|
| P01 | Arranque sin red | Foto frontal del dispositivo encendido, cable y pantalla inicial; foto posterior de referencia sin números sensibles | `physical-boot.log`: PSRAM, `DISPLAY: display->begin() OK`, `GT911 I2C probe`, `FIRMWARE INSTALLED git_commit=...` |
| P02 | Tacto/editor | Video corto de escritura de texto «Revisar tarea de prueba», retroceso, limpieza; no pulsar Enter | `physical-editor.log`: arranque y toques si se emiten, fotos antes/después; no afirmar contacto si el log no lo registra |
| P03 | Borrador de voz sin voz real (solo sandbox) | Captura de respuesta API del borrador y fotografía del editor antes de confirmar | `physical-draft.log`: `VOICE ... RECEIVED draft=...`, entrada en editor, ACK 200; correlacionar draft ID, no tokens |
| P04 | Confirmación local | Video antes/durante/después de Enter; pantalla «CONFIRMACIÓN REQUERIDA EN WEB» | `physical-send.log`: POST 200/202 con ID si ocurre, `pending_confirmation` y sondeo; registrar ID sintético en ambos lados |
| P05 | Rechazo humano | Captura de revisión web sintética y pantalla «RECHAZADO: SIN CAMBIOS» | `physical-reject.log`: estado `rejected`, resultado, ID. No aplicar. |
| P06 | Aprobación sin aplicación | Segundo comando sintético; pantalla «APROBADO: SIN APLICAR» | `physical-approve.log`: `approved_not_applied`, sin evento de aplicación. No pulsar Aplicar. |
| P07 | Desconexión | Video de cortar Wi-Fi de laboratorio y restaurarlo; fotografía del aviso y recuperación | `physical-offline.log`: `Red sin acceso: ... reintentando enlace`, `Reconectando Internet`, `Red con Internet lista...` si ocurre. Si se intenta envío desconectado, documentar «Sin acceso a Internet»/503 interno, no asumir que hay respuesta HTTP remota. |

Registrar en cada caso: hora de inicio/fin real; entrada original; resultado observado literalmente; cumple/no cumple/PENDIENTE; motivo; referencia de foto/log. Si se mide tiempo, registrar método y reloj; no sustituirlo por el sondeo configurado. No simular una captura o un resultado que no se obtuvo.

## 7. Uso académico

- **3.3.1:** describir diseño, protocolo de prueba de interacción y resultados locales/estáticos; incorporar fotografías y registros del dispositivo únicamente tras ejecutar P01–P07 y verificar su procedencia.
- **4.2.1:** reportar como resultado de verificación técnica los contratos de interacción y el estado PENDIENTE del ensayo físico.
- **3.3.2:** describir diseño de coordinación y procedimiento de validación de endpoints.
- **4.2.2:** reportar autenticación, idempotencia y estados del backend según la matriz. Mantener separado el resultado de software del entorno Databricks real aún sin evaluar.
- El conjunto de 49 pruebas corresponde a las cuatro suites indicadas más los ocho casos complementarios; no representa la totalidad del proyecto, una prueba de efectividad industrial ni una medición experimental de FMECA.
