# Ficha Encargo 21 — vuelo AeroGeo como candidato (guardada textual)

> Origen: sección 3 de `APP-INTERNA_continuidad_ficha_E21.md` (Opus 5.5, 2026-12-17). Texto sin cambios salvo este encabezado y la tabla de aprobación.
>
> **Aprobación del usuario (2026-12-17, chat, «Aprobar las cuatro»):**
> | Decisión | Resultado |
> |---|---|
> | D-A1 | Aprobada: ADR 0045 y contrato nuevo `contracts/schemas/aerogeo-flight-1.schema.json`. Vale como la aprobación humana que exige `contracts/`. |
> | D-A2 | Aprobada: salida sin entrega proyectada se acepta con estado `SIN_ENTREGA_PROYECTADA`. |
> | D-A3 | Aprobada: `vuelo.gpkg` y `fotos.geojson` solo por SHA, sin leerlos. |
> | D-A4 | Aprobada: sin modelo Django en la fase 1. |
> | D-A5 | Aprobada (usuario, 2026-12-17; confirmada 2026-12-21): calidad (control negativo 6) por patrón. Ver «Decisión D-A5» al final. |
>
> Decisión adicional del usuario (2026-12-17): el visor web de APP-INTERNA consume las salidas de AeroGeo mediante un ADR; APP-INTERNA no se construye sobre AeroGeo.

## 3. Ficha — Encargo 21: vuelo AeroGeo como candidato, fase 1 de servidor (Opus 5.5 · 2026-12-17 · rama `encargo-21-vuelo-aerogeo` [S])

### 1. Objetivo y fuera de alcance
**Objetivo:**
- APP-INTERNA ingiere una carpeta de salida de vuelo de AeroGeo (`vuelo-ppk`) como CANDIDATO verificable por SHA-256.
- Deja un documento `jej.aerogeo-flight/1` con las fotos: nombre real, E, N y H, calidad, tipo de altura y geoide.
- Decide por igualdad declarada si ese vuelo es compatible con el marco de un levantamiento (ADR 0032).

**Fuera de alcance:**
- Visor 3D: fase 2, tras G1-T10 y una ficha de diseño de Opus.
- Persistencia Django.
- Lectura de `vuelo.gpkg` con GDAL.
- Reproyección de cualquier tipo.
- Datos reales en el repositorio.
- Cambios en `geo-core`, `reglas.py` y `project-package/1`.

### 2. Hechos y supuestos
- [H] ADR 0034: AeroGeo es una herramienta externa que se integra por manifiesto y huella, nunca por código; lo ingerido no sube el estado (sigue PENDIENTE_DECLARAR).
- [H] ADR 0032: comparar por coordenadas exige el mismo marco o el mismo CRS horizontal y vertical; la plataforma no valida EPSG; ningún fixture lleva EPSG reales (los fixtures usan códigos 9900xx).
- [H] `manifiesto.schema.json` de AeroGeo:
  - `referencia.entrega_proyectada` trae `epsg`, `epsg_vertical` ∈ {3855, 5773, null}, `crs_compuesto`, `columnas = [este_m, norte_m, epsg_proyectado]` y `archivos` ⊂ {`fotos.csv`, `vuelo.gpkg:fotos`, `vuelo.gpkg:trayectoria`}.
  - E y N van con 4 decimales y punto, nunca `-0.0000`, y quedan vacías en una foto sin posición.
- [H] `tipo_altura` es una lista cerrada (`elipsoidal`, `ortométrica`, `no declarada`); `modelo_geoide` puede ir vacío.
- [H] Reutilizables de `worker/jej_worker/aerogeo_ingerir.py`: `ErrorIngesta`, `sha256_bytes`, `sha256_arbol`, `_procedencia`, `_ruta_segura`, `_requerir`.
- NV: la lista exacta y el orden de las columnas de `fotos.csv` y la lista cerrada de valores de «calidad» (fija, flotante, DGPS u otras). T1 las extrae del código y del README de AeroGeo, en solo lectura.
- [S] Número de encargo: 21. Número de ADR: 0045 (siguiente libre según `docs/adr/README.md`).

### 3. Decisiones del usuario (sin D-A1 se bloquean T3 a T8)
- **D-A1:** aprobar la dirección del ADR 0045 y el contrato nuevo `aerogeo-flight-1`. *Recomendación: aprobar.*
- **D-A2:** salida sin entrega proyectada (sin `este_m` ni `norte_m`).
  - *Recomendación:* aceptar el candidato sin E/N, con el estado `SIN_ENTREGA_PROYECTADA`.
  - *Alternativa:* rechazarla.
- **D-A3:** `vuelo.gpkg` y `fotos.geojson`.
  - *Recomendación:* registrarlos solo por SHA, sin leerlos; la fuente de E, N y H es `fotos.csv`.
  - *Alternativa:* leerlos con GDAL en el entorno `geo`.
- **D-A4:** persistencia.
  - *Recomendación:* sin modelo Django en la fase 1, como en el encargo 20.
  - *Alternativa:* modelo `VueloAerogeo` ligado al levantamiento.

### 4. Tareas
| T | Archivos | Criterio de aceptación medible | Verificación |
|---|---|---|---|
| T1 | `docs/topo/VUELO_AEROGEO_COLUMNAS.md` (nuevo, solo descriptivo) | Lista de columnas de `fotos.csv` y valores de calidad, cada uno con su cita (archivo y línea de AeroGeo); 0 valores inventados | Revisión de Opus |
| T2 | `docs/adr/0045-vuelo-aerogeo-como-candidato.md`, `docs/adr/README.md` | ADR «propuesto» con las reglas V1 a V6 (abajo); siguiente libre = 0046 | `pytest server/tests/docs/test_indice_adr.py` verde |
| T3 (aprobación humana) | `contracts/schemas/aerogeo-flight-1.schema.json`, `contracts/fixtures/aerogeo_flight/{valido,sin_proyectada}.json` | Esquema con sufijos SI (`_m`); `estado` fijo `CANDIDATO`; `georref_estado` fijo `PENDIENTE_DECLARAR`; `que_no_demuestra` obligatorio; procedencia (versión y SHA del árbol) y `archivos[]` con SHA | `pixi run lint` (`lint_schemas` con 0 hallazgos; actualizar el conteo de esquemas si una prueba lo fija) |
| T4 | `scripts/datos_fx/aerogeo/vuelo_fx/` (`manifiesto.json`, `hallazgos.json`, `fotos.csv`, `fotos.geojson`) | Datos sintéticos con EPSG 9900xx, marcados FIXTURE; nada de los 6 vuelos reales | Prueba de que ningún fixture contiene EPSG fuera de 9900xx |
| T5 | `worker/jej_worker/aerogeo_vuelo.py` (nuevo; importa de `aerogeo_ingerir`, no copia); CLI `python -m jej_worker.aerogeo_vuelo` | Ingiere el fixture y valida contra `aerogeo-flight-1`; lee las columnas por nombre; la vuelta texto → float64 → texto con 4 decimales reproduce el CSV byte a byte en el 100 % de las filas | `pixi run test` |
| T6 | `server/jej_topo/vuelo_marco.py` (Python puro) | `compatibilidad(candidato, survey_frame)` devuelve `COMPATIBLE`, `INCOMPATIBLE` o `NO_VERIFICABLE`, solo por igualdad de EPSG horizontal y vertical. No transforma ni sube el estado. | `pixi run test` |
| T7 | `server/tests/topo/test_aerogeo_vuelo.py`, `server/tests/topo/test_vuelo_marco.py` | Todos los controles negativos de la sección 7 en verde | `pixi run test` |
| T8 | `docs/INFORME_ENCARGO21.md`, `knowledge/ESTADO.md`, `knowledge/CONTINUIDAD.md`, `docs/PROCEDENCIA.md` (si aplica) | Informe con el formato habitual; ESTADO al día | `/verificar-cambios` en verde y subagente `reviewer` |

**Reglas del ADR 0045:**
- **V1.** Se ingiere solo por manifiesto y SHA-256 de cada archivo listado; nunca se importa código de AeroGeo.
- **V2.** Estado fijo `CANDIDATO` y georreferencia `PENDIENTE_DECLARAR` (ADR 0032 R1).
- **V3.** No se reproyecta ni se convierte la altura: E, N y H se copian en metros float64, con su EPSG y su `tipo_altura` como texto declarado.
- **V4.** La compatibilidad con un marco se decide solo por igualdad declarada (ADR 0032 R4); si no hay igualdad, no hay coordenadas absolutas en la plataforma.
- **V5.** El visor (fase 2) recibe las posiciones ya en proyectado E/N/EL m del marco y las lleva a la escena con el `MarcoEscena` existente (`web-viewer/src/geo-core/marco-escena.ts`), sin cambiar `geo-core`.
- **V6.** Ningún dato real en el repositorio.

### 5. Efecto sobre coordenadas, unidades y precisión
- **Coordenadas:** sin transformación. E, N y H quedan en el CRS declarado por AeroGeo (p. ej. EPSG:20049 + EGM2008 en los datos reales, que no entran al repositorio).
- **Unidades:** metros, con sufijo `_m`. Las alturas no se mezclan: un `tipo_altura` por documento, igual al de `referencia`.
- **Precisión:** float64 en la CPU. La prueba dorada de vuelta textual (T5) fija 0,1 mm de resolución de entrada sin pérdida.
- **Marcos (ADR 0004):** no cambian. La fase 1 no produce escena ni GLB.
- **Cobertura:** golden en `server/tests/topo/test_aerogeo_vuelo.py`.

### 6. Contratos tocados
- `contracts/schemas/aerogeo-flight-1.schema.json` (nuevo): **requiere aprobación humana antes de T3.**
- Sin cambios en `reglas.py`, `geo-core` ni `project-package/1`. La fase 2 sumará un campo aditivo al paquete, con aprobación aparte.

### 7. Riesgos y controles negativos (cada uno, una prueba)
1. `esquema` distinto de `aerogeo/manifiesto@1`, o `herramienta` distinta de `vuelo-ppk` → `ErrorIngesta` con código estable.
2. Un archivo listado con SHA distinto del real → rechazo `sha-no-coincide`; sin candidato parcial (todo o nada).
3. `epsg_proyectado` de una fila distinto del de `referencia.entrega_proyectada.epsg` → rechazo.
4. `tipo_altura` o `modelo_geoide` de una fila distinto del de `referencia` → rechazo (nunca se mezclan alturas).
5. E o N con coma decimal, separador de miles, `-0.0000` o texto → rechazo. Celda vacía en una foto sin posición → foto sin E/N, sin valor inventado.
6. Calidad fuera de la lista cerrada de T1 → rechazo.
7. Ruta con `..` o absoluta en el manifiesto → rechazo (`_ruta_segura`).
8. Control positivo: columnas reordenadas o columna aditiva nueva al final → mismo resultado (lectura por nombre).
9. Marco con EPSG horizontal o vertical distinto → `INCOMPATIBLE`; además, `georref_estado` sigue `PENDIENTE_DECLARAR` en todos los casos.
10. Salida sin entrega proyectada → según D-A2 (`SIN_ENTREGA_PROYECTADA` o rechazo).
11. Fixture con un EPSG real → la prueba de T4 falla.

**Riesgos:**
- AeroGeo sin `.git`: la versión citable es el SHA del árbol (`sha256_arbol`).
- Cambios aditivos en AeroGeo: se toleran por nombre de columna; un cambio rompiente de AeroGeo (@2) se rechaza.

### 8. Verificación final
`/verificar-cambios`:
- `pixi run lint`;
- `pixi run test`;
- e2e del visor no requerido, porque no se toca el visor; declararlo en el informe.

Revisión con el subagente `reviewer` contra esta ficha. Prueba local opcional con un vuelo real **fuera del repositorio** (carpeta en `D:\I+D\AeroGeo`); solo se informa el resultado agregado, sin datos.

### 9. Cierre (Sonnet)
- `docs/INFORME_ENCARGO21.md`: modelo ejecutor, archivos tocados, pruebas, criterios, límites.
- Actualizar `knowledge/ESTADO.md` y `knowledge/CONTINUIDAD.md`.
- Un PR, y solo con autorización explícita en el chat.
- Si el usuario aprueba, Sonnet guarda esta ficha en `docs/ux/FICHA_E21_VUELO_AEROGEO.md`, la convención de las fichas existentes [S].

## Decisión D-A5 (agregada tras T1; usuario, 2026-12-17, confirmada el 2026-12-21)
La «lista cerrada» de calidad de la sección 7, control 6, resultó no ser cerrada en AeroGeo (`docs/topo/VUELO_AEROGEO_COLUMNAS.md` §3). Decisión:
1. Aceptar los 9 textos fijos de AeroGeo tal cual.
2. Aceptar las 2 formas abiertas solo por patrón exacto: `^código (0|[1-9][0-9]*)$` y `^no reconocida \(código (0|[1-9][0-9]*)\)$`.
3. Rechazar cualquier otro texto.
4. Celda vacía: rechazada en una foto con posición; aceptada en una foto sin posición.
5. Campo nuevo `calidad_listada` (booleano, obligatorio) en cada foto de `aerogeo-flight-1`: `true` solo para los 9 textos fijos. Va dentro del contrato aprobado en D-A1.
6. Pruebas: positivas con «código 7» y «no reconocida (código 3)»; negativas con «código -1», «código 7a», «Fija», «código  7» (doble espacio) y vacía con posición.
