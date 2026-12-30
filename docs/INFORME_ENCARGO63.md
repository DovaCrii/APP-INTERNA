# Informe del encargo 63 — despliegue de SOFOS Viewer con datos en disco propio (2026-12-30)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6, 2026-12-30.
- Rama `encargo-63-despliegue`, sobre `e7d6d40`; local, sin push ni PR, sin CI.
- **Nada se ejecutó en el servidor ni en el anfitrión.** Queda listo para que lo ejecute el usuario.
- Efecto en coordenadas, unidades y precisión: ninguno. Sin migraciones ni dependencias nuevas; no cambia `contracts/`, `reglas.py`, `geo-core/` ni `prod.py`.

## Qué se entregó
| Tarea | Resumen |
|---|---|
| T1 | `comprobar-montaje` (78 sin marca), usado por `con-entorno-propio` y nginx; `sofosviewer.slice`; unidades y `aislamiento.sh` ampliados. |
| T2 | `anfitrion/1-mirar.ps1` (solo lectura) y `2-crear-disco.ps1` (VHDX fijo en D:, `-WhatIf`, confirmación). |
| T3 | `instalacion/preparar-disco foto` y `formatear`. |
| T4 | `instalacion/preflight`. |
| T5 | `oficina/empaquetar.ps1`, `instalacion/instalar <fase>`, `instalacion.env.ejemplo`. |
| T6 | `oficina/enviar.ps1`, `instalacion/publicar`. |
| T7 | `instalacion/actualizar`, `revertir`, `desinstalar`. |
| T8 | Guía reordenada, `INSTALAR_VIEWER_PASOS.md`, ADR 0054 §15, `test_instalacion_viewer.py`. |

## Verificación local (Windows, sh de Git, con dobles)
| Comprobación | Resultado |
|---|---|
| pytest `server/tests/docs` | 232 pasadas, 2 omitidas (guiones POSIX que en Windows ya se omitían) |
| pytest `test_seguridad_config.py` e instalación, antes de la revisión | 160 pasadas |
| pytest del viewer (`config.settings.viewer_test`), antes de la revisión | 151 pasadas |
| `lint_schemas` | 0 hallazgos |
| `sh -n` y analizador de PowerShell | sin errores |
| Revisión de solo lectura (`reviewer`, Sonnet) | apto con observaciones; sin vía hallada para formatear un disco con datos ni borrar datos |

**NV.** `ruff` (no está en el entorno indicado; el formato de las pruebas nuevas puede fallar en CI), pytest completo, e2e, Vitest, Playwright, `pg`, CI. Del servidor: Hyper-V real, `mkfs`, `dash`, systemd (`Slice`, `RequiresMountsFor`, `systemd-run`), nginx, PostgreSQL, Tailscale, instalación de `pixi`, compilación dentro de los límites, `scp` grande, `fstab` al arranque y la ampliación del disco.

## Desviaciones e interpretaciones (para Opus)
- Parámetro `DATOS=disco|sistema` (pedido por la coordinación) y parámetro `PIXI` (no estaba en la ficha: con `sudo`, `pixi` no está en el PATH).
- `empaquetar.ps1` exige además `-Destino`.
- `/srv/sofosviewer` pasa a `root:sofosviewer` 751 (antes `sofosviewer` 750): la cuenta operadora debe llegar a `recepcion/`.
- `sofosviewer-aviso@` no lleva `RequiresMountsFor` (debe poder avisar sin disco) y sus carpetas tapadas admiten ausencia.
- El 8443 público se detecta con `tailscale serve status` y `--json` (`AllowFunnel`), sin invocar el otro subcomando.
- `publicar` no pasa `--confirmo-datos-reales`: un paquete real en entorno `PRUEBA` se publica a mano.
- Tras la revisión: `actualizar` detiene también los timers de respaldo y verificación; `revertir` compara además las migraciones de las dependencias; `desinstalar` solo quita el 8443 si apunta al visor y aborta si los servicios siguen activos; la guía corrige la vuelta atrás del disco.
- Observación no aplicada: `actualizar` respalda con la web en servicio (orden de la ficha); lo escrito entre el respaldo y la detención se perdería al restaurar.

## Pendiente del usuario
- **HSTS:** `JEJ_HSTS_SECONDS` debe ser 1 o más (`prod.py`); no admite 0 ni vacío. Si el servidor hoy no envía la cabecera, hay que decidir el valor o aprobar D4 antes de instalar.
- D1 (tamaño y reserva), D2 (`PRODUCCION`), D6 (`MEMORIA_MAX`, `CPU_MAX`), D7 (copia externa).
- `JEJ_REGISTRO_DOMINIO` la agrega otro encargo: el instalador la exige con registro 1 y la agrega vacía si el ejemplo no la trae.
- El comentario de `sofosviewer.env.ejemplo` aún dice volver el segundo factor a `1` antes de datos reales; la excepción D3 está en el ADR 0054 §15 y la guía. No se editó para no chocar con el otro encargo.
