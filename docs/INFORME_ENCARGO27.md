# Informe — Encargo 27: estados tintados, «sin dato» neutro y cifras en Control

Modelo ejecutor: `claude-sonnet-5-6`. Rama local `encargo-27-estados-gestion` (worktree `APP-INTERNA-wt/e27`, desde `origin/main` en `c9ce80b`). Ficha: `docs/ux/FICHA_E27_ESTADOS_GESTION.md` (Opus, 2026-12-22); según el encargo, el usuario aprobó en chat la propuesta visual D1 a D6. **Sin push, PR ni fusión.** Pendiente: revisión de capturas por Opus.

## Verificación (local, Windows 11, 2026-12-22, commit `cff9f82`; después solo cambia documentación)

| Comando | Resultado | N.º de pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | n/a | ruff, formato, `lint_schemas` y `tsc` |
| `pixi run test` | verde | 1523 pytest (11 omitidas, 2 deseleccionadas) y 693 Vitest | línea base T0 en `c9ce80b`: 1492 / 11 / 2 y 693 |
| `pixi run e2e` | verde | 2 pasan, 7 omitidas | |
| `pixi run e2e-gestion` | verde | 64 pasan | 56 previas y 8 nuevas; también 64/64 en la corrida previa sobre el árbol de T5 |
| `pixi run build-visor` | verde | n/a | |
| `pixi run e2e-visor` | verde | 389 pasan (20,0 min) | sin fixtures modificados después |

No se corrió `bench` (no se tocó el kernel). No es una medida de CI.

## Qué se hizo
- **T1** 4 íconos propios en `server/core/iconos_propios/`; el sprite queda con 3 Tabler y 4 propios. `test_estaticos.py` pasa de 6 a 3 + 4 símbolos (cambio previsto en la ficha).
- **T2** Nivel `sin-dato` (estado, etapas, cajetín, SHA de Derivados y datos de georreferencia).
- **T3** Fondos por estado en `gestion.css`; `test_contraste_estados.py` lee `tokens.css` en claro y oscuro.
- **T4** Siete tarjetas de cifras antes de la tabla del control con vínculo; `presentacion.resumen_comprobacion`; `templatetags/control.py`; término nuevo en el glosario.
- **T5** `estados-e27.spec.ts` y franja medida también contra el fondo del propio elemento.
- **T6** Enmienda aditiva del ADR 0035.
- `reviewer`: apto con observaciones, sin errores funcionales. Se precisaron tres frases del ADR.

## Desvíos respecto de la ficha
- `templatetags/control.py` trae, además de `resumen_comprobacion`, el filtro `cifra_mm` (cifra con unidad o «sin dato» sin unidad).
- Además de lo que pide la ficha se corrieron `e2e`, `build-visor` y `e2e-visor`, por la regla de `/verificar-cambios` sobre `scripts/` y `web-viewer/`.
- Commit adicional de formato `ruff`.

## Coordenadas, unidades y precisión
Sin efecto: solo presentación. No se tocó `contracts/`, `server/jej_kernel/`, `web-viewer/src/` ni marcos espaciales. Las cifras en mm usan el mismo `formato.milimetros`.

## Límites
- El visor conserva sus íconos hasta su propio encargo (diferencia temporal).
- En `forced-colors` el borde discontinuo de «sin dato» se ve continuo; quedan la forma y la palabra.
- El control negativo de franja prueba que una regla de mayor precedencia la quita; `paresNoTexto` omite en silencio elementos sin franja.
- Un «· sin dato» concatenado a la persona (declaración sin fecha) no recibe la clase `sin-dato`.
- «Correcto» compara con una tolerancia FIXTURE; no es aprobación de ingeniería ni cumplimiento de norma.
- No se prueba lector de pantalla ni alto contraste real; no se afirma cumplimiento WCAG ni «sin regresiones».
- `origin/main` avanzó durante el encargo a `9fa6ac0` (PR 34, encargo 23: validador de patrones). La rama no se rebasó ni se verificó sobre esa base; una fusión de prueba solo da conflicto en `knowledge/ESTADO.md`.

## Capturas para revisión
En `web-viewer/capturas/gestion/` del worktree (no versionadas): `{360x800,1280x800}-{light,dark}-{resumen,control}.png`, `1280x800-forced-colors-resumen.png` y `e27-1280x800-forced-colors-control.png`.
