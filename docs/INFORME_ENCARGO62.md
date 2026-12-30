# Informe del encargo 62 — registro libre de cuentas en SOFOS Viewer (2026-12-30)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6, 2026-12-30.
- Rama `encargo-62-registro-libre`, sobre `878fe30`; local, sin push ni PR, sin CI.
- Efecto en coordenadas, unidades y precisión: ninguno. Sin migraciones ni dependencias nuevas; no cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: solo FIXTURE. Decisiones del dueño (chat, 2026-12-30, transmitidas por la coordinación): registro libre; servidor temporalmente sin segundo factor.

## Qué cambió
| Tarea | Commit | Resumen |
|---|---|---|
| T1 | `8a0ae09` | `JEJ_REGISTRO_LIBRE` (apagado si falta) y `JEJ_REGISTRO_MAX_PENDIENTES` (20, FIXTURE), solo viewer. |
| T2 | `c82fce6` | `accounts/registro_libre.py` y contador por origen en `bloqueo.py` (huella de la IP, nunca la IP). |
| T3 | `19c1ca6` | Pantalla «Crear cuenta» y enlace desde «Ingresar». |
| T4 | `dd87fc6` | Inicio sin proyecto con el usuario; «Cuentas por asignar»; asignar y rechazar. |
| T5 | `6aeb4b4` | `tests/viewer/test_registro_libre.py` y prueba `pg` de un solo cupo. |
| T6 | `4cb5575` | Límite en nginx, ejemplo de variables, ADR 0054 §14, guía y demostración. |
| Cierre | `f80cfa4` y este | Formato ruff e informe. |

**Cambio en una prueba de despliegue.** `test_despliegue._como_viewer` declara una sustitución: donde la plataforma limita `api/auth/login`, el viewer limita `crear-cuenta/`. Se agregó `test_viewer_crear_cuenta_tiene_limite`, con control negativo.

## Verificación local (Windows)
| Comprobación | Resultado |
|---|---|
| pytest del viewer (`config.settings.viewer_test`) | 149 pasadas (122 antes) |
| pytest `server/tests/docs` | 108 pasadas, 2 omitidas (antes del informe) |
| pytest de plataforma que toca la ficha (ingreso, invitaciones, segundo factor, cuentas, personas, rutas, apagado) | 186 pasadas, 17 omitidas |
| `lint_schemas` | 0 hallazgos |
| `ruff check` | 1 hallazgo E402 en `viewer_prod.py`, anterior a este encargo (archivo sin cambios) |
| `ruff format --check` | 2 archivos sin formato, anteriores y sin cambios (`test_visor_publicar.py`, `test_datos_sin_abrir.py`) |
| Capturas en Chrome a 1440 y 390 (un navegador a la vez) | tomadas; la comprobación automática de consola y desborde solo quedó registrada para «Ingresar», «Crear cuenta» sin enviar y «ya atendida» (sin hallazgos); el resto, revisión visual parcial |

**NV (no ejecutado).** pytest completo sin e2e (se detuvo a medias por indicación de la coordinación: el equipo corre una fotogrametría), `pytest -m e2e`, Vitest, `tsc`, build, Playwright de gestión, del visor y del recorrido del viewer, pruebas `pg` (incluida la del cupo), Linux, nginx, instalación y CI.

## Desviaciones e interpretaciones para revisar (Opus)
- La ficha pide 404 en GET y POST de toda ruta de proyecto: las de solo lectura responden 405 a POST, igual que con un código inexistente. La prueba exige la igualdad.
- «5 envíos por origen y 15 min»: el contador existente no vence solo; en el registro parte de cero si el último envío tiene más de 15 min.
- Si faltan campos, se muestran primero solo esos errores; los de formato aparecen al completar (como en la invitación).
- `viewer_vistas.py` no cambió: Inicio y Personas usan la etiqueta `cuentas_por_asignar`.
- Textos no fijados en la ficha: «Elija un proyecto», «No administra ese proyecto.», «No se asignó la cuenta.», «No se creó la cuenta.», título «Asignar cuenta».
- Tras asignar o rechazar no hay mensaje de confirmación (la ficha no lo define).
- En Inicio sin proyecto, el texto del usuario queda pegado a la frase anterior, sin separación.

## Límites
- La identidad no se verifica. No hay correo, recuperación de clave ni CAPTCHA.
- El límite por origen depende de que uvicorn reciba la IP real desde nginx (NV en el servidor); si no, todos comparten un origen. nginx además limita 10 POST por minuto.
- El tope de pendientes permite que alguien lo llene y deje el registro sin cupo hasta que un Administrador atienda.
- Una cuenta antigua sin clasificar y sin membresías también aparece «por asignar».
- Con segundo factor obligatorio la cuenta nueva pasa primero a activarlo.
