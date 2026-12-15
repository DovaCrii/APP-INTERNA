# Informe del encargo 19 — aceptación en bloque de los ADR propuestos (ficha O-5, T9 y T10)

Modelo ejecutor: `claude-sonnet-5-5` (Sonnet 5.5; verificado en la primera línea de la sesión). Diseño: Opus 5.5 (ficha O-5, en el worktree de fichas). Rama `docs-adr-aceptacion`, cortada de `origin/main` (`6b96b07`, PR 22), sin push ni PR.
**Efecto sobre coordenadas, unidades y precisión: ninguno.** Solo documentación y un test de documentación. No se tocaron `CLAUDE.md`, `.claude/`, `contracts/`, `server/jej_kernel`, `geo-core` ni `roles.py`.

## Aprobación del usuario (textual)
Mensaje del usuario en el chat, 2026-12-15: «Aprobar los ADR propuestos».
Alcance aplicado: los 18 ADR cuya línea `Estado` era «propuesto» en `origin/main` (verificado leyendo los archivos; no hay otro propuesto salvo la plantilla `0000`, que no es un ADR). No se aceptó nada más.

## ADR aceptados (línea `Estado`: «aceptado (2026-12-15, usuario; ficha O-5)»)
Las líneas `Estado` originales eran «propuesto» sin matiz propio, así que no había matiz que conservar en ellas; los matices viven en el cuerpo de cada ADR, que no se tocó:
| ADR | Matiz que sigue declarado en el cuerpo |
|---|---|
| 0006 almacén global con procedencia | sin matiz adicional |
| 0010 licencias | sin matiz adicional |
| 0024 tokens y marca del visor | sin matiz adicional |
| 0025 motores hidráulicos | decidido; implementado solo H1/H1b (hoja de ruta H2 en adelante pendiente) |
| 0026 fricción en la transición | sin matiz adicional |
| 0027 visor v3 | conserva las enmiendas UX-1 y U1+U6 y la nota D-NUM (§9); umbral ΔE76 y presets de dock siguen FIXTURE/[S] |
| 0028 MVP Aero* | sin matiz adicional |
| 0029 incidencias y avance C3 | sin matiz adicional |
| 0030 visibilidad del Mandante | sin matiz adicional |
| 0031 fechas de avance | sin matiz adicional |
| 0032 marcos por levantamiento | C-15 «resuelta en modelo, abierta en datos» |
| 0033 rescate ampliado Aero* | sin matiz adicional |
| 0034 topografía en el worker | aceptado con su sección «Estado de implementación» (tipos del derivado y `marco_id` pendientes; OBSOLETO no existe en código) |
| 0035 capa visual de gestión | conserva su sección «Enmiendas» (incluida la nota D-NUM) |
| 0036 perfil y exportaciones | §5 (exportaciones CSV/SVG) y dibujo del perfil en el visor pendientes (ficha v3.1, T9) |
| 0040 entrada y navegación | sin matiz adicional |
| 0042 presentación del Mandante | límite explícito: la API sigue entregando `U-nnnn`, `INC-`, versión y SHA hasta E-I |
| 0043 aislamiento y membresías | tensión API 403 / HTML 404 del Mandante miembro sigue declarada |

También se actualizaron `docs/adr/README.md` (columna de estado y cabecera) y `knowledge/ESTADO.md` (línea de ADR propuestos y menciones de 0024, 0025, 0026 y 0027; la «Línea base vigente» y los conteos no se tocaron). En `server/tests/docs/test_indice_adr.py` se ajustaron dos controles negativos que dependían del texto «- Estado: **propuesto**» de 0030; siguen comprobando lo mismo (estado alterado y línea ausente).

## Lo que NO se afirma
- «Aceptado» es decidido, NO implementado. Ningún ADR pasó a implementado por este encargo.
- C-15 (marco y CRS reales por levantamiento) sigue abierta en datos (ADR 0032).
- B17 sigue abierta en la API: `/api/v1/` entrega identificadores internos al Mandante hasta E-I (ADR 0042).
- La clave `JEJ_CLAVE_SEUDONIMO` no existe en el código; el ADR 0042 la describe como diseño.
- D3 (ADR 0043) requiere una migración de `User.tipo`; el valor de las cuentas existentes lo decide el usuario.
- `Membership.clasificacion_max` existe pero ningún código la lee ni la aplica; queda fuera del ADR 0043.
- Tampoco se afirma ausencia de regresiones del visor (ADR 0023).

## NV (no verificado)
- Erratas E1 y E3 y las fichas O-1, O-2, O-5 y E-B T3 no están en `main`: pertenecen al PR de fichas y no se verificaron aquí.
- La línea base de pruebas de `knowledge/ESTADO.md` no se recalculó; las cifras de la verificación están en el informe de cierre de la sesión.

## ADR reservados diferidos (decisión D-R, ficha O-5)
0037 (Mandante en Topografía), 0038 (visibilidad y presentación), 0039 (movimiento) y 0041 (IA-1) siguen reservados y sin archivo. Siguiente número libre: 0044.

## Verificación
`pixi run lint`, `pixi run test-py` y Vitest (`pixi run test`), `pytest server/tests/docs/test_indice_adr.py`, y `rg -n "^- Estado" docs/adr`: resultados en el informe de la sesión. Diff contra `origin/main` solo bajo `docs/adr`, `docs/INFORME_ENCARGO19.md`, `knowledge/` y `server/tests/docs`.
