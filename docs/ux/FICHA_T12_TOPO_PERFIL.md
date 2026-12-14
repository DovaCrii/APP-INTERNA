> Ficha de Opus 5.5 del 2026-12-14, guardada textualmente; decisiones del usuario pendientes salvo que se indique
> Fuente: transcripción del planner a08f12697fb46d307 (copia verbatim del texto de Opus)
> Estado: borrador para ejecución; no editar el texto original

## Parte 1. Ficha T12 de Topo-0: `terreno` en el perfil (Opus 5.5 · 2026-12-14 · ramas `encargo-14-perfil` y `encargo-12-topo`)

### 1. Objetivo y fuera de alcance
- **Objetivo:** que el perfil longitudinal de una línea lleve el terreno sacado del MDT, con su procedencia, sin interpolar y sin dar nada por supuesto.
- **Fuera de alcance:**
  - el dibujo en el visor (panel Perfil, T9 de la v3.1);
  - el recubrimiento;
  - la comparación por vínculo o por mismo CRS;
  - el DXF del perfil;
  - la nube COPC.

### 2. Hechos y supuestos
- [H] `perfil.py`, `profile-view-1.schema.json` y `perfil_esperado_fx.json` no existen en ninguna copia `D:\I+D\APP-INTERNA*`. Lo busqué por nombre de archivo en todas.
- [H] `profile-view-1`, su golden y el perfil calculado en el kernel ya están **aprobados por ti** en la ficha v3.1 (U-V4 A), con `terreno: null` y motivo `SIN_DATOS` (`D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_VISOR_V3_1.md:3,6,11,16`).
- [H] Topo-0 dice que T12 «depende de v3.1 fusionado» y que el aditivo en `profile-view-1` está aprobado como dirección (D-T6) (`D:\I+D\APP-INTERNA-topo\docs\ux\FICHA_TOPO0_AEROGEO.md:17,20`).
- [H] `topo-derivative-1` ya tiene el tipo `MUESTREO` (`D:\I+D\APP-INTERNA-topo\contracts\schemas\topo-derivative-1.schema.json:13`). Todavía no hay ningún job `topo_muestreo`.
- [H] Hay un patrón que se puede reutilizar:
  - el worker lee el MDT con GDAL (`topo_mdt.leer_mdt`) y el kernel muestrea la celda que contiene el punto;
  - si los marcos son distintos, el resultado es `NO_EVALUADO` con motivo `MARCOS_DISTINTOS`, por igualdad estricta;
  - una celda sin dato da `SIN_DATO` y nunca 0.
  - Fuentes: `D:\I+D\APP-INTERNA-topo\worker\jej_worker\topo_qa.py:53-66` y `server\jej_kernel\topo_qa.py:122-144`.
- [H] Las estaciones se miden sobre la longitud 3D (`l3d_m`) y `ruta.posicion` interpola de forma lineal dentro del tramo (`server\jej_kernel\ruta.py:99-137`).
- [H] `route-model-1` tiene `georeference_id`. A su vez, `georeference-1` tiene el campo aditivo `marco_levantamiento_id` (`georeference-1.schema.json:82`).
- [H] Las unidades del levantamiento son `unidades_lineales.valor ∈ {m, mm, PENDIENTE}` (`survey-frame-1.schema.json:18-24`).
- [S] Las pruebas que usan GDAL se corren en el entorno `geo` con `importorskip` (`server\tests\topo\test_job_qa.py:7-8`). La forma exacta de invocarlas (`pixi run -e geo …`) está sin verificar: Sonnet debe confirmarla.
- NV: no sé si `linea_fx_v1.route.json` cae dentro de la extensión de `mdt_fx.tif`.

### 3. Decisiones del usuario

| ID | Opciones | Recomendación | Qué bloquea |
|---|---|---|---|
| **D-T12-1** | **(A)** Crear `profile-view-1` ahora: sacar la T8 de la v3.1 como T12a y agregar `terreno` como T12b. **(B)** Diferir T12 hasta que se ejecute la v3.1 entera; Topo-0 cerraría sin T12. **(C)** Redefinir T12 sin `profile-view-1`, guardando el muestreo en un JSON o CSV de un derivado `MUESTREO`. | **(A).** La T8 ya está aprobada, no tiene interfaz y no depende de T0–T7. Descarto (C): crearía un formato fuera de `contracts/`, que es el origen único de los formatos, y además habría que aprobarlo. | Todo T12 |
| **D-T12-2** | Aprobar el diff concreto de `contracts/` en dos gates: el esquema base (T12a-2) y el aditivo `terreno` (T12b-1). | Aprobarlos al ver cada diff. Sonnet se detiene en cada gate. | T12a-3 en adelante; T12b-2 en adelante |
| D-T12-3 (lo decide Opus; puedes vetarlo) | Cómo se muestrea: **(a)** solo en los nodos; **(b)** recorriendo celdas, con un intervalo de estación por cada celda cruzada; **(c)** con un paso declarado. | **(b).** Representa exactamente un MDT leído por celda sin interpolar, y no necesita ningún valor numérico. (a) es demasiado grueso y (c) exige un paso con fuente (D-T7). | T12b-2 |

Si eliges (B), T12 queda marcada «diferida a la v3.1, T8 y T9» en `FICHA_TOPO0_AEROGEO.md` y no se toca nada más.

### 4. Tareas (con la opción A)

| T | Archivos | Depende de | Criterio medible, con control negativo | Comando |
|---|---|---|---|---|
| T12a-0 | Worktree `D:\I+D\APP-INTERNA-perfil`, rama `encargo-14-perfil` desde `main` | mvp-base fusionada | La línea base de `pixi run test` queda en verde y se registra | `git worktree add ..\APP-INTERNA-perfil -b encargo-14-perfil main; pixi run test` |
| T12a-1 | `docs/adr/00NN-perfil-y-exportaciones.md` (PROPUESTO). Número reservado según D-ADR (§3.4). | — | Número no usado en ninguna rama | `git log --all --name-only --format= -- docs/adr \| Select-String "00\d\d-" \| Sort-Object -Unique` |
| T12a-2 **[gate humano]** | `contracts/schemas/profile-view-1.schema.json`, `contracts/fixtures/perfil/negativos_perfil.json`. Campos: `schema` = `jej.profile-view/1`, `es_fixture`, `linea`, `route_sha256`, `georeference_id`, `nodos[]` (id, tipo, estacion_m, e_m, n_m, el_m), `tramos[]` (estación desde/hasta, EL desde/hasta, pendiente, od_mm, sdr, material), `envolvente[]`, `componentes[]`, `soportes[]`, `terreno: null`, `terreno_motivo: "SIN_DATOS"`, `relojes`, `que_no_demuestra` | T12a-1 | `pixi run lint` en verde con los sufijos SI. Ojo: Sonnet debe confirmar en `lint_schemas` el sufijo de la pendiente ([S]). Todos los fixtures existentes siguen válidos (mismo conteo antes y después). Negativos: sin `route_sha256`, `terreno_motivo` fuera del enum, campo extra. | `pixi run lint; pixi run python -m pytest server/tests/kernel -q -k "contrato or esquema"` |
| T12a-3 | `server/jej_kernel/perfil.py`, `contracts/fixtures/linea_fx/perfil_esperado_fx.json`, `server/tests/kernel/test_perfil.py` | T12a-2 aprobado | Criterios de la T8 de la v3.1, sin cambios: EL ±1 mm; pendiente ±0,01 %; estación total = `ruta.estacion_total_m`; 3 corridas dan el mismo SHA. Negativos: cadena rota → `CADENA_ROTA` y nada parcial; +1 mm en un nodo cambia el golden. | `pixi run python -m pytest server/tests/kernel/test_perfil.py -q` |
| T12a-4 | `server/jej_paquete/visor_fx.py` (salida `perfil-v1.json`) | T12a-3 | `gen-visor-fx` sigue siendo determinista: 3 corridas dan el mismo SHA en todas sus salidas | `pixi run gen-visor-fx` (×3) y comparar SHA |
| T12a-5 | Nota en `docs/ux/FICHA_VISOR_V3_1.md`: «T8 hecha en `encargo-14-perfil`» y el terreno se dibuja **en escalones** (decisión de diseño de Opus) | T12a-4 | Una sola línea agregada | `git diff --stat` |
| T12b-0 | `encargo-12-topo` trae `main` con T12a | T12a fusionada | `pixi run test` en verde | `git merge main` |
| T12b-1 **[gate humano]** | Aditivo en `profile-view-1` (detalle abajo) | T12b-0 | Todos los documentos de T12a siguen válidos. Negativos: objeto `terreno` con motivo no nulo; `null` sin motivo; `muestreo` distinto de `CELDA_CONTENEDORA`. | `pixi run lint; pixi run python -m pytest server/tests/kernel -q -k perfil` |
| T12b-2 | `perfil.agregar_terreno(perfil, celdas, origen, ancho_celda_m, alto_celda_m, nodata, marco_mdt, marco_ruta, unidades)` en Python puro; `server/tests/kernel/test_perfil_terreno.py` con una grilla numpy sintética, sin GDAL | T12b-1 | Suma de los intervalos = estación total ±1e-9 m. La cota de cada intervalo es igual al valor de la celda (igualdad exacta). La secuencia de celdas coincide con un oráculo de 10⁵ submuestras por tramo. Un tramo vertical da un solo intervalo. La regla de borde usa `floor`, igual que `topo_qa`. Negativos: marcos distintos → `terreno` nulo con `MARCOS_DISTINTOS` y 0 cifras; ruta sin `marco_levantamiento_id` → `MARCO_RUTA_SIN_DECLARAR`; unidades distintas de m → `UNIDADES_NO_SOPORTADAS`; celda sin dato → `SIN_DATO` con cota `null`, nunca 0; ruta fuera de la grilla → `FUERA_DE_GRILLA`; +50 mm en una celda cambian solo sus intervalos, en 50 mm ±1e-9. | `pixi run python -m pytest server/tests/kernel/test_perfil_terreno.py -q` |
| T12b-3 | `worker/jej_worker/topo_perfil.py`: lee el MDT con `leer_mdt`, verifica el SHA de salida del derivado igual que `topo_qa` y emite `profile-view-1` más un `topo-derivative-1` de tipo `MUESTREO` con `salida.formato` = `jej.profile-view/1`. Prueba: `server/tests/topo/test_job_perfil.py` (con `importorskip`) | T12b-2 | Ambos contratos validan; 3 corridas dan el mismo SHA. Negativos: SHA del MDT distinto → `ParametroInvalido`; `es_fixture` distinto del derivado → error. Precondición: comprobar que la ruta de prueba cae dentro del MDT FIXTURE; si no, generar un MDT con el constructor de `server/tests/topo/constructor.py`. | `pixi run -e geo python -m pytest server/tests/topo/test_job_perfil.py -q` [S] |
| T12b-4 | Una línea en `FICHA_TOPO0_AEROGEO.md` con el estado de T12 | T12b-3 | — | `git diff --stat` |

**Aditivo `terreno` propuesto para T12b-1** (lo apruebas tú antes de la fusión):
- `terreno` es `null` o un objeto con:
  - `derivado_id` y `derivado_sha256` (SHA de salida del MDT);
  - `marco_id`;
  - `muestreo` con valor fijo `CELDA_CONTENEDORA`;
  - `es_fixture`;
  - `intervalos[]` con `{estacion_desde_m, estacion_hasta_m, cota_m: número o null, estado: EVALUADO | SIN_DATO | FUERA_DE_GRILLA}`;
  - `nodos[]` con `{nodo_id, cota_m, estado}`;
  - `que_no_demuestra[]`.
- El enum de `terreno_motivo` se amplía con `MARCOS_DISTINTOS`, `MARCO_RUTA_SIN_DECLARAR` y `UNIDADES_NO_SOPORTADAS`.
- Regla condicional: si `terreno` es un objeto, el motivo es `null`; si `terreno` es `null`, el motivo es obligatorio.
- Solo se acepta el mismo marco. El vínculo o el mismo CRS quedan para más adelante, porque exigirían transformar coordenadas.

### 5. Efecto sobre coordenadas, unidades y precisión
- No cambia ningún marco (ADR 0004 y 0032). Se lee E/N/EL en metros desde la ruta, en float64, sin transformar CRS.
- La estación es la longitud 3D. El cruce de celdas se calcula en el plano E/N y se lleva a estación por proporción lineal dentro del tramo recto.
- Lo cubren el golden `perfil_esperado_fx.json` y el oráculo de celdas de T12b-2.

### 6. Contratos tocados
- `contracts/schemas/profile-view-1.schema.json` (nuevo) y su golden. Su aprobación como dirección ya existe (U-V4); **falta que apruebes el diff**.
- El aditivo `terreno`. Su aprobación como dirección ya existe (D-T6); **falta que apruebes el diff**.
- No se tocan `reglas.py` ni `geo-core`.

### 7. Riesgos
- El panel de la v3.1 podría dibujar el terreno como una línea continua. Mitigación: la nota de T12a-5 (se dibuja en escalones).
- Las ramas podrían divergir si T12a no se fusiona antes de T12b.
- Que un MDT en mm se lea como si fuera en m. Lo frena el negativo `UNIDADES_NO_SOPORTADAS`.

### 8. Verificación final
`/verificar-cambios` y el subagente `reviewer` en cada rama.

### 9. Cierre
- T12a: un informe corto del encargo 14.
- T12b: se incluye en el informe de cierre de Topo-0 (T15).
- En ambos casos se actualiza `knowledge/ESTADO.md`.

---
