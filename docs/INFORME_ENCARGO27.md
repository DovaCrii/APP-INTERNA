# Informe — Encargo 27: estados tintados, «sin dato» neutro y cifras en Control

Modelo ejecutor: `claude-sonnet-5-6`. Rama local `encargo-27-estados-gestion` (worktree `APP-INTERNA-wt/e27`, desde `origin/main` en `c9ce80b`). Ficha: `docs/ux/FICHA_E27_ESTADOS_GESTION.md` (Opus, 2026-12-22); según el encargo, el usuario aprobó en chat la propuesta visual D1 a D6. **Sin push, PR ni fusión.** Pendiente: revisión de capturas por Opus.

## Estado de la verificación: `e2e-gestion` verde; `e2e-visor` en rojo sin diagnóstico

Medidas locales, Windows 11, 2026-12-22, con `origin/main` `6551f80` integrado.

| Comando | Commit | Resultado | N.º de pruebas | Observación |
|---|---|---|---|---|
| `pixi run lint` | `82284db` | verde | n/a | |
| `pixi run test` | `a3ddc5e` | verde | 1628 pytest (11 omitidas, 2 deseleccionadas) y 693 Vitest | la diferencia con 1523 llega de `main` (encargo 23) |
| `pixi run e2e` | `a3ddc5e` | verde | 2 pasan, 7 omitidas | |
| `pixi run e2e-gestion` | `82284db` | verde | 67 pasan | un pytest de AeroGeo activo |
| `pixi run build-visor` | `a3ddc5e` | verde | n/a | |
| `pixi run e2e-visor` | `a3ddc5e` | **ROJO** (2 de 2 corridas) | 388 pasan, 1 falla | `a11y-v3.spec.ts:20`, T14 oscuro (compacta la primera, cómoda la segunda): supera los 60 s al cerrar el contexto |

Después de `a3ddc5e` solo cambiaron `web-viewer/e2e-gestion/estados-e27.spec.ts` y documentación.

Línea base T0 en `c9ce80b`: 1492 / 11 / 2 pytest y 693 Vitest. No se corrió `bench`. No es una medida de CI.

### Control negativo de C2 (ficha de corrección de Opus, tarea T1, distinta de las T0 a T6 del encargo; commit `82284db`)
El negativo anterior (píxel distinto de `Canvas` al excluir `.cabecera`) no distinguía: el píxel seguía blanco aunque el fondo calculado volvía a azul. Sonda temporal no versionada con `forced-colors` emulado:

| Caso | Fondo calculado de `.cabecera` | Píxel |
|---|---|---|
| sin cambios | `rgb(255, 255, 255)` | 255,255,255 |
| `none` en `.cabecera` | `rgb(11, 61, 110)` | 255,255,255 |
| `none` en `html` | `rgb(11, 61, 110)` | 11,61,110 |

Ahora la prueba tiene dos negativos: valor calculado con la exclusión inyectada en `.cabecera`, y píxeles con la emulación apagada.

| Mutación temporal (revertida) | Resultado | Dónde falla |
|---|---|---|
| M1: comentar el primer `emulateMedia` activo | rojo | en la aserción previa de bordes contra `CanvasText` (línea 240), no en `f.forzado` |
| M1b: M1 y comentar la aserción de bordes | rojo | `f.forzado` |
| M2: M1b y comentar `f.forzado` | rojo | fondo calculado de la cabecera (`rgb(11, 61, 110)` frente a `rgb(255, 255, 255)`) |

Límite: el píxel no detecta una exclusión inyectada solo en `.cabecera`; la cubre el valor calculado. Las mutaciones solo pusieron en rojo aserciones positivas: no se mutaron los dos negativos nuevos ni se vieron en rojo las dos aserciones positivas de píxel.

### Pendiente: diagnóstico de `a11y-v3` T14 (ficha de corrección de Opus, tarea T2)
No se midió: el equipo no estuvo libre (otro worktree instalando dependencias para correr pruebas y varios pytest). Queda **sin diagnóstico**; no se subió el límite ni hubo cuarentena.

Avance, sin ejecutar pruebas:
- `6551f80..HEAD` en `web-viewer`, `pixi.toml`, `pixi.lock`, `scripts` y `contracts` solo cambia `scripts/sync_estaticos.py`, `estados-e27.spec.ts` y `medidas.ts`; el visor no los usa [H por `git diff --stat`].
- Las 25 salidas de `gen-visor-fx` tienen el mismo SHA-256 en `6551f80` y en la rama (observación local, sin log versionado).
- Quedó preparado el worktree de comparación `APP-INTERNA-wt/e27-base` (HEAD suelto en `6551f80`, con `npm ci` y fixtures). Se puede borrar después de T2.

## Correcciones de la revisión de diseño (Opus 5.6)
Modelo ejecutor: `claude-sonnet-5-6`.
- **C1** La tabla del vínculo lleva `tabla-region--una-linea`; `.estado` con `padding: var(--esp-1) var(--esp-3)`; 16 px entre tarjetas y tabla. 3 pruebas nuevas, en verde. A petición del `reviewer`, la prueba exige además desborde a 360 px y densidad compacta.
- **C2** Captura `e27-1280x1400-forced-colors-control.png` sin `fullPage` y comprobación de píxeles. Se borró la captura anterior. El negativo original quedó en rojo y lo reemplazó la ficha Opus T1 (arriba).
- **C3** `origin/main` (`6551f80`, PR 34 y 35) integrado en `9802c5e`; único conflicto `knowledge/ESTADO.md`, con ambas entradas conservadas.
- `reviewer` (antes de T1): apto con observaciones; merge correcto.
- El apilado del Resumen a 360 px (P1) no se hizo, por indicación.
- Desvío de protocolo: una sonda se lanzó con otro Playwright activo (de E24b); se detuvo durante `npm ci`, antes de abrir navegador, y se repitió con el equipo libre.
- La captura `1280x800-forced-colors-resumen.png` sigue siendo `fullPage`; si conserva los colores forzados: NV.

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

## Capturas para revisión
En `web-viewer/capturas/gestion/` del worktree (no versionadas): `{360x800,1280x800}-{light,dark}-{resumen,control}.png`, `1280x800-forced-colors-resumen.png` y `e27-1280x1400-forced-colors-control.png`.
