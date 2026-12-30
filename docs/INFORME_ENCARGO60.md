# Informe del encargo 60 — seguridad y reparaciones de SOFOS Viewer (2026-12-30)

- Modelo ejecutor: `claude-sonnet-5-6`.
- Rama `encargo-60-seguridad-viewer`, local, sin push ni PR, sin CI. Integra `encargo-59-viewer-integrado` hasta `e9ed274`.
- Efecto en coordenadas, unidades y precisión: ninguno. No cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: solo FIXTURE.

## Qué cambió
| Tarea | Commit | Resumen |
|---|---|---|
| T1 | `a2c9ac4` | El servicio web del viewer queda con `/srv/sofosviewer` en solo lectura; solo el respaldo escribe. |
| T2 | `6e3caab` | Producción no inicia con una clave secreta débil. |
| T3 | `04a2955` | Comprobación al entregar (también con X-Accel) y suma SHA-256 en el visor al leer un archivo entero. |
| T4 | `0236e1e` | Se comprueba tamaño y espacio antes de copiar un paquete; `JEJ_DISCO_RESERVA_GB` obligatoria en el viewer. |
| T5 | `a1f936e`, `3f129be` | Plazos opcionales, sin valor por defecto: `JEJ_RESPALDO_PLAZO_S` y `preparar nube --plazo-s`. |
| T6 | `c4dd383` | Evento `DATOS_3D_SIN_ABRIR` cuando una sesión pide datos sin abrir la página. No bloquea. |
| T7a | `4a1bedf` | La publicación del servidor ya no depende del worker (`jej_paquete/carpeta.py`). |
| T7b | `ea5f82b` | Tipos TypeScript del manifiesto generados desde el contrato (`pixi run gen-tipos-visor`). |
| T8 | `de4fdd7` | ESTADO, continuidad, índice de informes y README. |
| Cierre | este commit | Observaciones de la revisión independiente y `JEJ_SEGUNDO_FACTOR`. |

**Segundo factor (solo viewer).** `JEJ_SEGUNDO_FACTOR` (`0` o `1`; ausente = `1`; otro valor impide iniciar). El archivo de ejemplo lo trae en `0` y el ADR 0054 §13 lo registra como temporal. Quien ya lo activó lo sigue usando; la plataforma no cambia. La decisión del dueño llegó transmitida por la coordinación: conviene confirmarla antes de instalar o publicar.

## Verificación local (Windows)
| Comprobación | Resultado |
|---|---|
| pytest sin e2e, antes del cierre | 2942 pasadas, 38 omitidas |
| pytest sin e2e, con el cierre | 2943 pasadas, 38 omitidas |
| pytest del viewer (`config.settings.viewer_test`), con el cierre | 122 pasadas |
| pytest `-m e2e` | 2 pasadas, 10 omitidas |
| Vitest | 893 pasadas (42 archivos) |
| `tsc --noEmit`, build | sin errores (aviso de tamaño de un bloque) |
| `lint_schemas` | 0 hallazgos |
| Gestión (Playwright) | 313 de 313 |
| Recorrido del viewer (Playwright, datos FIXTURE) | 1 de 1 (11 min, equipo cargado) |
| Visor completo (Playwright, 622) | 617 pasadas, 5 fallidas; las 5 pasan al repetirlas |
| `e2e-prod` | 2 pruebas fallan (ver abajo) |

**Las 5 del visor.** Tres son `a11y-v3` T14 oscuro, que superaron el plazo de 60 s con el equipo cargado (al repetir, 54 y 58 s: margen estrecho). `boceto` A11 falló una vez y pasó 20 de 20 al repetirla, sin cambios en su código; causa no diagnosticada. «Un 500 al abrir se recupera solo» pasó al repetirla (carga o prueba frágil). Ningún umbral, plazo ni aserción se cambió.

**`e2e-prod`.** `csp.spec.ts:242` (1280 px, medir distancia) falla igual con el `fuente.ts` anterior a T3: la prueba supone la herramienta por defecto y pestañas previas al visor v5. `csp.spec.ts:473` (cobertura de rutas) no incluye ni excluye la miniatura del visor. No vienen de este encargo; quedan sin corregir. La corrida completa se detiene en la primera; el resto da 13 pasadas y 1 fallida sin ella.

**Carga IFC FIXTURE** (mediana de 15 cargas, T3). Antes 1231 ms; después 1433 y 1246 ms. La diferencia está dentro de la dispersión (885 a 2980 ms). No dice nada sobre modelos grandes.

## Cambio de prueba que conviene saber
`test_ninguna_opcion_tiene_valor_por_defecto` ya no exige `--plazo-s` como obligatoria: es opcional a propósito.

## Límites y no probado
- T6: la marca de «abierto» vive en LocMemCache: vale para un solo proceso, se pierde al reiniciar y la caché puede descartarla (300 entradas por defecto). En esos casos puede quedar un evento de una página legítima.
- T3: los pedidos por rango no verifican la suma; un cambio de igual tamaño lo ven `verificar` y la lectura entera.
- T4: no se limita la anidación del JSON dentro de un GLB (fuera de la ficha).
- No ejecutados: `ruff` (no está en los entornos usados), pruebas `pg`, Linux, systemd, nginx, instalación y CI.
- La revisión de Opus de las capturas sigue pendiente.
