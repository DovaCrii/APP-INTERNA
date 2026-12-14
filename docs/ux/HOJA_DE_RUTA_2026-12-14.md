> Ficha de Opus 5.5 del 2026-12-14, guardada textualmente; decisiones del usuario pendientes salvo que se indique
> Fuente: transcripción del planner a08f12697fb46d307 (copia verbatim del texto de Opus)
> Estado: borrador para ejecución; no editar el texto original

# Planificación del 2026-12-14: T12 de Topo-0, T15 de UI-Topo y hoja de ruta

Respuesta corta:
- **T12:** no se puede ejecutar como está escrita. Recomiendo crear `profile-view-1` ahora, adelantando la T8 de la v3.1, que ya está aprobada. Necesito tu decisión D-T12-1 y que apruebes dos diffs en `contracts/`.
- **T15:** la ficha está lista y no necesita decisiones tuyas para empezar.
- **Hoja de ruta:** hay cuatro bloqueos que solo tú puedes resolver (§3.1).
- **ADR:** hoy no hay choque de numeración, pero seis ADR pendientes piden «el siguiente número libre», y eso puede chocar.

Algunas fichas que pides no están completas en el repositorio. La ficha «Entrada y navegación» no está en ninguna copia (NV). De Topo-0 y de «Movimiento y portada v2» solo está el resumen, sin los criterios medibles.

---

## Parte 3. Hoja de ruta tras la fusión de mvp-base y v3

### 3.1 Bloqueos que dependen solo de ti
1. **D-NAV.** La ficha «Entrada y navegación» (T0–T16) **no está en el repositorio** (NV). Lo confirman `FICHA_UI_TOPO_GEORREF_WIREFRAMES.md:28` y `FICHA_GESTION_VISUAL.md:32`.
   - Bloquea las tareas T3–T14 de UI-Topo y el riel de G-V1.
   - Hace falta el texto, o rehacerla con Opus.
2. **Fichas incompletas.** De Topo-0 y de «Movimiento y portada v2» solo hay resúmenes. Ellas mismas remiten a «la ficha de Opus» para los criterios (`FICHA_MOVIMIENTO_PORTADA_V2.md:35`).
   - Sin el texto completo, Sonnet no puede verificar esos criterios.
3. **D-NUM: separador de miles en las coordenadas.** Hay dos decisiones que se contradicen:
   - G-V1 G1=c: lectura con miles (`FICHA_GESTION_VISUAL.md:2,225`);
   - el pendiente U7 del visor: coordenadas E/N/EL sin miles en Propiedades, recomendado (`D:\I+D\APP-INTERNA-mvp\docs\INFORME_ENCARGO7.md:245,326`).
   - **Recomiendo:** E/N/EL sin miles en todo, porque copiar y pegar es más seguro y coincide con la entrada; las demás magnitudes, con miles.
4. **D-RUTA: prefijo de las URL.** G-V1 usa `/proyectos/<codigo>/topografia/<id>/` y los wireframes usan `/p/<proy>/…` (ambos [S]).
   - Además, la T6 de G-V1 y la T5 de UI-Topo crean **los mismos archivos**, `server/topografia/{vistas,urls}.py`.
   - **Recomiendo:** URL con nombre (`reverse`). G-V1 crea el esqueleto y UI-Topo lo extiende después.

Otras decisiones abiertas:
- C-15 y D-T8: datos por levantamiento.
- D-T7, D7 de G1 y D-U8: tolerancias y mínimos con fuente.
- La tolerancia FIXTURE `c1_tol_pos_mm`.
- `PARTIR_TRAMO`.
- D-IA-1..6.
- D4 de Movimiento: confirmar cuál es el repositorio canónico.
- D-T12-1 y D-T12-2 (Parte 1).

**Sobre el ADR 0002:**
- [H] El ADR dice «aceptado el 2026-12-10» (`D:\I+D\APP-INTERNA-mvp\docs\adr\0002-pila-servidor.md:1-3`).
- Sin embargo, `CLAUDE.md` §1 y §5 y `knowledge/ESTADO.md:22` siguen diciendo PROPUESTO.
- Modificar `CLAUDE.md` necesita tu autorización explícita.

### 3.2 Secuencia por carriles
Las olas son secuenciales; los carriles dentro de una ola van en paralelo.

| Ola | Carril K: kernel y contratos | Carril V: visor (`web-viewer/src`) | Carril G: Django | Carril P: portada |
|---|---|---|---|---|
| 0 | PR de mvp-base → `main`; luego PR de topo (T1–T11) → `main`; reservar los ADR (D-ADR) | — | — | — |
| 1 | **T12a** en `APP-INTERNA-perfil` | **G1 T10** (rama nueva desde `main`: `src/georef/estado.ts`, barra de estado, medir, boceto, C1) | **T15** en topo-ui; **G-V1** T1, T3, T5–T7 en gestion | **Movimiento** T0, T2–T5 (rama nueva; `tools/portada/`) |
| 2 | **T12b** en topo | **v3.1** (T0–T14 sin T8), más un apéndice de Opus para U7 y P1 (fondo oscuro del lienzo, resaltado de la selección; `INFORME_ENCARGO7.md:326`) | **F-nav** (cuando exista la ficha); G-V1 T8–T10 | Movimiento T1 (tokens), T6–T12 |
| 3 | — | **Topo-0 T13** (capas MDT y curvas; falta una ficha o wireframe de Opus; va después de la T5 Visibilidad de la v3.1) | **UI-Topo T3–T14**: incluye G1 T11 (= T11 y T12 de UI-Topo) y Topo-0 T14 | — |
| 4 | Topo-0 T15 (cierre) | **Nube COPC** (spike en `spikes/copc/`, se puede adelantar; etapa 2 según D-T5 y ADR 0034 §4; sin ficha) · **Panel hidráulico** (H3 de ADR 0025, tras la revisión integral que pediste postergar; sin ficha; va después de la T12 de la v3.1) | — | **IA-1**: espera D-IA-1..6 (`FICHA_IA1_METODOLOGIA_PENDIENTE.md:2`) |

**Conflictos de archivos que obligan a ir en serie:**
- **Barra de estado y `medir/*`:** G1 T10 va antes que la v3.1 (T2 y T4 de la v3.1).
- **Panel Capas:** la v3.1 lo reemplaza por Visibilidad, así que la T13 de Topo-0 va después.
- **`tokens.css`:** lo tocan la T1 de Movimiento, la T3 de UI-Topo y la copia por SHA de la T1 de G-V1. Un solo carril a la vez, en este orden: Movimiento T1 → UI-Topo T3, y luego `sync-estaticos`.
- **`GLOSARIO_UI.md`:** T15 → T4 de G-V1 → T13 de la v3.1.
- **`server/topografia/{vistas,urls}.py`:** T6 de G-V1 → T5 y T6 de UI-Topo.
- **F-nav y Movimiento:** podrían solaparse (portada, login, catálogo). Queda en NV hasta ver la ficha de navegación.

**Orden de fusión:** mvp-base → topo → topo-ui → gestion. Recomiendo fusionar pronto la parte de topo-ui ya hecha (T1, T2, T15) para reducir la deriva.

**Rutas de las fichas:**
- `docs\ux\` de `D:\I+D\APP-INTERNA-mvp`, `-topo`, `-topo-ui` y `-gestion`.
- Solo en topo-ui y gestion: `FICHA_UI_TOPO_GEORREF_WIREFRAMES.md`.
- Solo en gestion: `FICHA_GESTION_VISUAL.md`.

### 3.3 Qué NO afirmar
- «Sin regresiones».
- Que la plataforma valida EPSG o datum.
- Que el vínculo es una transformación geodésica rigurosa.
- Que C-15 está resuelta en datos.
- Que un RMSE «cumple» ASPRS o la norma chilena.
- Exactitud absoluta de algún levantamiento.
- Que el perfil muestra un terreno continuo o un recubrimiento.
- Que AeroGeo procesa nubes.
- Que la nube COPC o el panel hidráulico estén diseñados.
- «Cumple WCAG 2.2 AA».
- Que las medidas del shell o el contenido de «Entrada y navegación» sean definitivos.
- Que la identidad «Taller + Terreno» esté adoptada.

### 3.4 Numeración de los ADR
- [H] **Hoy no hay conflicto:**
  - 0033 (rescate de Aero*) tiene el mismo título en mvp, topo, topo-ui y gestion;
  - 0034 (Topografía) tiene el mismo título en topo, topo-ui y gestion;
  - 0035 (capa visual de gestión) solo existe en gestion;
  - mvp llega hasta 0033.
- [H] **El riesgo es real:** seis ADR pendientes dicen «siguiente número libre»:
  - D-U4, Mandante en Topografía (`FICHA_UI_TOPO_GEORREF_WIREFRAMES.md:38`);
  - Movimiento (`FICHA_MOVIMIENTO_PORTADA_V2.md:32`, que además ya está desactualizada: el siguiente libre es 0036, no 0033);
  - dos de la v3.1 (`FICHA_VISOR_V3_1.md:16`);
  - IA-1;
  - [S] Entrada y navegación.
- **D-ADR: recomiendo reservar** los números en `knowledge/ESTADO.md` de `main`:

  | Número | ADR |
  |---|---|
  | 0036 | Perfil y exportaciones (T12a) |
  | 0037 | Mandante en Topografía |
  | 0038 | Visibilidad y presentación |
  | 0039 | Movimiento |
  | 0040 | Entrada y navegación |
  | 0041 | IA-1 |

  - La alternativa es numerar al momento de fusionar; tiene más riesgo.
- **Otro aviso:** las ramas `encargo-12-topo` y `encargo-12-topo-ui` comparten el número de encargo. Conviene fijar ahora el `<n>` de cada `INFORME_ENCARGO<n>.md` para que no se repita.

**Archivos clave:**
- `D:\I+D\APP-INTERNA-topo\docs\ux\FICHA_TOPO0_AEROGEO.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_VISOR_V3_1.md`
- `D:\I+D\APP-INTERNA-topo-ui\docs\ux\FICHA_UI_TOPO_GEORREF_WIREFRAMES.md`
- `D:\I+D\APP-INTERNA-topo-ui\server\topografia\textos.py`
- `D:\I+D\APP-INTERNA-topo-ui\web-viewer\test\glosario.test.ts`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\GLOSARIO_UI.md`
- `D:\I+D\APP-INTERNA-gestion\docs\ux\FICHA_GESTION_VISUAL.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_MOVIMIENTO_PORTADA_V2.md`
- `D:\I+D\APP-INTERNA-topo\worker\jej_worker\topo_qa.py`
- `D:\I+D\APP-INTERNA-topo\server\jej_kernel\topo_qa.py`

---

## Decisiones del usuario registradas el 2026-12-14 (después de esta hoja de ruta)
- D-T12-1 = (A): crear `profile-view-1` ahora (T12a adelanta la T8 de la v3.1); los dos diffs de `contracts/` los aprueba el usuario en sus gates.
- D-NUM = E/N/EL sin separador de miles en toda la plataforma (gestión y, después, visor/Propiedades; cierra U7); las demás magnitudes mantienen miles. Enmienda G1=c de G-V1.
- D-ADR = reservar 0036 perfil y exportaciones · 0037 Mandante en Topografía · 0038 visibilidad y presentación (v3.1) · 0039 movimiento · 0040 entrada y navegación · 0041 IA-1.
- D-NAV = rehacer con Opus la ficha «Entrada y navegación» (intento previo de recuperar el texto original en las transcripciones).
- Contratos `progress-cut-1`, `project-parameters-1` y `schedule-csv-1` (cambio rompiente): decisión del usuario pendiente al momento de escribir esto.

## Decisiones adicionales 2026-12-14 (tarde)
- Contratos `progress-cut-1`, `project-parameters-1` y `schedule-csv-1` (rompiente): aprobados.
- Contrato `profile-view-1`: aprobado con los cambios C1–C10.
- Navegación v2 aprobada: D-RUTA (a) prefijo /proyectos/<codigo>/ con rutas con nombre; D-N1 404 para el Mandante (enmienda G7 de G-V1); D-N2 ocultar lo que no existe; D-N3 portada Django con escena v2 incrustada; D-N4 Topografía visible tras su lista; D-N5 trato de usted; ADR 0040.
- D1: 404 uniforme para no miembro.
- D2: solo superusuario o Dirección global otorga ADMIN, con protección del último ADMIN.
- D3: el usuario externo solo recibe CLIENTE_OBSERVADOR.
- D5: almacén global con procedencia por proyecto (ADR 0006).
- D6: piloto LAN con registro y seguimiento sin visor integrado (C-12 parcial).
- D8: un PR por ficha (≈20 commits máx.) y fichas versionadas antes de implementar.
- D9: revisar los ADR propuestos en bloque (aceptar al menos 0030 y 0032 antes del piloto).
- Autorización de actualizar CLAUDE.md en las líneas desactualizadas.

## Requisito nuevo 2026-12-14: vistas de cámara E57
- Requisito: ver desde los E57 las vistas de cámara (panorama/pinhole) en el visor de topografía.
- Ficha: `docs/ux/FICHA_VISTAS_CAMARA_E57.md` (Opus 5.5, guardada textualmente).
- Orden: tras la fusión de topo; T0–T5 (worker/contrato) no dependen del visor; T7–T11 esperan el wireframe de Opus (T6) y la ficha v3.1; T12 (superposición) diferida a la nube COPC.
- Gate de contrato: `camera-views-1` y el valor aditivo VISTAS_CAMARA en `topo-derivative-1` requieren aprobación humana del diff al llegar a T1.
- D-E4 pendiente del usuario: escáneres y E57 reales de J.E.J. (muestra fuera del repo).
- Límites D-E5 como FIXTURE rotulados: textura 8192 px, miniatura 256 px, |q| 1e-6, superposición 200.000 puntos.
