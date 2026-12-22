# Informe — Encargo 27: estados tintados, «sin dato» neutro y cifras en Control

Modelo ejecutor: `claude-sonnet-5-6`. Rama local `encargo-27-estados-gestion` (worktree `APP-INTERNA-wt/e27`, desde `origin/main` en `c9ce80b`). Ficha: `docs/ux/FICHA_E27_ESTADOS_GESTION.md` (Opus, 2026-12-22); según el encargo, el usuario aprobó en chat la propuesta visual D1 a D6. **Sin push, PR ni fusión.** Pendiente: revisión de capturas por Opus.

## Estado de la verificación: NO está en verde

Medida vigente (local, Windows 11, 2026-12-22, commit `a3ddc5e`, ya con `origin/main` `6551f80` integrado; después solo cambia documentación).

| Comando | Resultado | N.º de pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | n/a | |
| `pixi run test` | verde | 1628 pytest (11 omitidas, 2 deseleccionadas) y 693 Vitest | la diferencia con 1523 llega de `main` (encargo 23) |
| `pixi run e2e` | verde | 2 pasan, 7 omitidas | |
| `pixi run e2e-gestion` | **ROJO** | 66 pasan, 1 falla | control negativo de C2 (ver abajo) |
| `pixi run build-visor` | verde | n/a | |
| `pixi run e2e-visor` | **ROJO** (2 de 2 corridas) | 388 pasan, 1 falla | `a11y-v3.spec.ts:20`, T14 oscuro (compacta la primera, cómoda la segunda): supera los 60 s al cerrar el contexto |

Sobre `e2e-visor`: la rama no modifica `web-viewer/src` ni la suite del visor, y la suite pasó 389/389 antes de la fusión (`cff9f82`). Que sea por carga del equipo (otros agentes corriendo pruebas) es una estimación [E], no está probado.

Línea base T0 en `c9ce80b`: 1492 / 11 / 2 pytest y 693 Vitest. No se corrió `bench`. No es una medida de CI.

### Pendiente de decisión: control negativo de C2
La prueba pide que con `.cabecera { forced-color-adjust: none !important; }` el píxel difiera de `Canvas`, y no difiere. Una sonda temporal (no versionada) midió en Chrome con `forced-colors` emulado:

| Caso | Fondo calculado de `.cabecera` | Píxel |
|---|---|---|
| sin cambios | `rgb(255, 255, 255)` | 255,255,255 |
| `none` en `.cabecera` | `rgb(11, 61, 110)` | 255,255,255 |
| `none` en `html` | `rgb(11, 61, 110)` | 11,61,110 |

La parte positiva de C2 pasa y la captura sale con colores forzados. La prueba quedó como se pidió, sin relajar. Opciones para el planificador [S]: aplicar el negativo sobre `html`, o medir el estilo calculado en vez del píxel.

## Correcciones de la revisión de diseño (Opus 5.6)
Modelo ejecutor: `claude-sonnet-5-6`.
- **C1** La tabla del vínculo lleva `tabla-region--una-linea`; `.estado` con `padding: var(--esp-1) var(--esp-3)`; 16 px entre tarjetas y tabla. 3 pruebas nuevas, en verde. A petición del `reviewer`, la prueba exige además desborde a 360 px y densidad compacta.
- **C2** Captura `e27-1280x1400-forced-colors-control.png` sin `fullPage` y comprobación de píxeles. Se borró la captura anterior. Control negativo en rojo (arriba).
- **C3** `origin/main` (`6551f80`, PR 34 y 35) integrado en `9802c5e`; único conflicto `knowledge/ESTADO.md`, con ambas entradas conservadas.
- `reviewer`: apto con observaciones; merge correcto y C2 sin relajar.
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
