> Ficha de Opus 5.5 del 2026-12-14, guardada textualmente; decisiones del usuario pendientes salvo que se indique
> Fuente: transcripción del planner a08f12697fb46d307 (copia verbatim del texto de Opus)
> Estado: borrador para ejecución; no editar el texto original

## Parte 2. Ficha T15 de UI-Topo: glosario de Topografía y su prueba (Opus 5.5 · 2026-12-14 · `encargo-12-topo-ui`)

### 1. Objetivo
Agregar a `docs/ux/GLOSARIO_UI.md` dos secciones de Topografía y una prueba en Python que compruebe dos cosas:
- que las cadenas de `textos.py` y las del glosario coinciden en ambos sentidos;
- que no aparece ningún término de la columna «No usar».

Fuera de alcance: cambiar `textos.py` o `servicios.py`. Los hallazgos H1–H5 se derivan a otras tareas.

### 2. Hechos
- [H] `textos.py` tiene 7 constantes `MSJ_*`, 2 `FRASE_*`, 2 tuplas `QUE_NO_DEMUESTRA*` y 2 funciones con plantilla f-string (`D:\I+D\APP-INTERNA-topo-ui\server\topografia\textos.py:18-38,78-86`). En total son **13 cadenas únicas**.
- [H] La prueba del glosario del visor tiene dos reglas que importan aquí:
  - toma la primera columna de cualquier fila de tabla como término;
  - trata la tercera columna de **toda tabla de 3 columnas** como lista de términos prohibidos (`D:\I+D\APP-INTERNA-topo-ui\web-viewer\test\glosario.test.ts:12-31`).
  - Por eso **las tablas nuevas deben tener 4 columnas**. Si no, sus «No usar» se aplicarían a las etiquetas del visor.
- [H] El glosario de `main` (copia mvp) tiene 4 secciones solo del visor (`D:\I+D\APP-INTERNA-mvp\docs\ux\GLOSARIO_UI.md`).
- [S] El glosario de topo-ui es igual al de `main`. Se comprueba con `git diff main -- docs/ux/GLOSARIO_UI.md`, que debe salir vacío.

### 3. Decisiones
- Ninguna bloquea T15.
- D-NUM (§3.1) solo cambia una línea de convención.

### 4. Tareas

**T15.1** (`docs/ux/GLOSARIO_UI.md`): agregar al final las dos secciones siguientes, con el texto exacto.

`## Topografía · cadenas del servidor`

Línea de introducción: «Fuente: `server/topografia/textos.py`. Texto exacto; las plantillas llevan `{marcador}`. Lo comprueba `server/tests/django/test_glosario_topografia.py` en ambos sentidos.»

| Término | Constante | Tipo | Cuándo se muestra |
|---|---|---|---|
| Use un solo separador decimal, sin separador de miles. | MSJ_SEPARADOR | Error | Entrada con más de un separador |
| Valor numérico no válido. | MSJ_NUMERO_INVALIDO | Error | Entrada no numérica o no finita |
| Falta la confirmación explícita de una persona: el estado no cambia. | MSJ_CONFIRMAR | Error | Declarar o confirmar sin confirmación |
| El estado de georreferencia no puede subir sin una acción humana declarada. | MSJ_ESTADO_NO_SUBE | Error | Un recálculo que subiría el estado |
| El validador debe ser una persona distinta de quien declaró. | MSJ_VALIDADOR_IGUAL | Error | Validación hecha por el declarante |
| Todo valor de ingeniería exige una fuente citada. | MSJ_SIN_FUENTE | Error | Parámetro o tolerancia sin fuente ni FIXTURE |
| Archivar exige un motivo; no se elimina. | MSJ_MOTIVO_ARCHIVO | Error | Archivar sin motivo |
| Georreferencia NO validada: la plataforma no valida EPSG ni datum, solo exige declararlos y los compara por igualdad. | FRASE_NO_VALIDADA | Advertencia | Todo estado distinto de EPSG_VALIDADO |
| Un PTL o un vínculo no es una transformación geodésica rigurosa; la exactitud absoluta no está demostrada. | FRASE_VINCULO_NO_RIGUROSO | Información | «Qué no demuestra» del marco |
| Un vínculo no es una transformación geodésica rigurosa: un PTL no es una similitud exacta. | QUE_NO_DEMUESTRA_VINCULO[0] | Información | «Qué no demuestra» del vínculo |
| Que los residuos sean pequeños no prueba la exactitud absoluta de ningún levantamiento. | QUE_NO_DEMUESTRA_VINCULO[1] | Información | «Qué no demuestra» del vínculo |
| El estado de georreferencia bajó de {anterior} a {nuevo}: {motivo}. | anuncio_baja() | Advertencia | Aviso `role=status` cuando baja el estado |
| Residuo en {punto_id} supera la tolerancia ({valor_mm} mm > {tolerancia_mm} mm) | aviso_residuo() | Advertencia | Alerta del vínculo o de la validación |

`## Topografía · términos`

| Término | Qué es | Origen | No usar |
|---|---|---|---|
| Topografía | Sección del proyecto: levantamientos, georreferencia y derivados | Wireframe A.0 | Topo |
| Levantamiento | Archivo de captura (LAS, LAZ, COPC, GeoTIFF o manifiesto AeroGeo) con SHA-256 inmutable | A.1 | Escaneo, Relevamiento, Survey |
| Georreferencia | Datos y estado del marco de un levantamiento; seis estados derivados, nunca editados | G1 | Georeferencia, Geolocalización |
| Declarar georreferencia | Acción humana que registra caso, CRS, unidades y documento | A.3 | Autodetectar, Detectar CRS, Asignar CRS |
| Georreferencia validada | Estado EPSG_VALIDADO; el validador es distinto del declarante | G1 | Certificada, Aprobada |
| Sin declarar | Insignia de PENDIENTE_DECLARAR | A.1 | Desconocido |
| Marco | Marco de coordenadas por levantamiento (ADR 0032) | ADR 0032 | Frame |
| Vínculo | Similitud 2D + Δh entre dos marcos, confirmada por una persona | G1 | Calibración |
| PTL | Plano topográfico local (`plano_local@1` de AeroGeo) | textos.py | — |
| Ajuste | Uso de un punto que entra al cálculo del vínculo | frame-link-1 | Amarre |
| Comprobación | Uso de un punto independiente que solo verifica | frame-link-1 | Chequeo, Check |
| Residuo | Diferencia por punto en mm (dE, dN, dH, d2D) | G1 | Desvío |
| RMSE | Calculado solo con puntos de COMPROBACIÓN | A.2 | Precisión, Cumple |
| Derivado | Producto de un job, con estado DERIVADO; nunca es una declaración | topo-derivative-1 | Entregable, Producto final |
| Obsoleto | Derivado cuyo marco cambió | A.2.5 | Vencido, Caducado |
| Archivar | Retirar un levantamiento con motivo; reversible | D-U5 | Eliminar, Borrar |
| Manifiesto AeroGeo | `aerogeo/manifiesto@1`; sus puntos entran como candidatos | A.2 | Certificado AeroGeo |
| Fuente | Cita que respalda un valor, o el rótulo FIXTURE | CLAUDE.md §3 | — |

Debajo de la tabla, la línea de convención numérica: «Ingreso sin separador de miles; la copia técnica usa punto. La lectura sigue a G-V1 G1=c, pendiente de D-NUM.»

- Criterio: verifiqué a mano que ningún término «No usar» aparece hoy en las 13 cadenas, con límite de palabra.
- Comando: `pixi run test-visor` sigue en verde. Control negativo: `esProhibida("Eliminar")` sigue dando `false` en el visor.

**T15.2** (`server/tests/django/test_glosario_topografia.py`): funciones puras más pruebas.
- `extraer_cadenas(src) -> dict[cadena, constante]` usando `ast`, con estas reglas:
  - **E1:** asignaciones de módulo `^(MSJ|FRASE)_[A-Z_]+$` con valor str.
  - **E2:** tuplas `QUE_NO_DEMUESTRA\w*`; sus elementos str o los nombres que remiten a E1, con la etiqueta `NOMBRE[i]` si es literal.
  - **E3:** funciones públicas cuyo `return` es un JoinedStr. Cada valor formateado pasa a `{nombre}`: si es un Name, su id; si es un Call, el nombre de su primer argumento, de forma recursiva.
  - **E4 (para el futuro):** diccionarios de módulo `ETIQUETA_*` con valores str.
- Pruebas:
  1. textos ⊆ glosario.
  2. glosario ⊆ textos. Las dos listan las diferencias.
  3. La columna «Constante» coincide con la extracción.
  4. Total = 13. Este valor se actualiza en el mismo commit cada vez que cambie `textos.py`.
  5. Las plantillas funcionan:
     - `anuncio_baja("{anterior}","{nuevo}","{motivo}")` devuelve exactamente la fila;
     - `aviso_residuo("P-1",1.5,2.0)` calza completo con la plantilla, cambiando los marcadores por `.+?`.
  6. «Tipo» ∈ {Error, Advertencia, Información, Correcto}.
  7. Las filas de las dos secciones nuevas tienen exactamente 4 celdas. Control negativo: una fila de 3 celdas falla.
  8. «No usar»: búsqueda sin distinguir mayúsculas, sí acentos, con `(?<!\w)término(?!\w)`, sobre las 13 cadenas y sobre el texto visible de `server/topografia/templates/**/*.html` si esa carpeta existe (se quitan las etiquetas con `html.parser`). Debe dar 0 coincidencias.
- Negativos:
  - si se agrega `MSJ_FALSO = "Inventado."` al código fuente, aparece la diferencia;
  - si se quita una fila del glosario, aparece la diferencia;
  - «Eliminar levantamiento» da 1 coincidencia;
  - «…no se elimina.» da 0;
  - «Georeferencia» se detecta y «Georreferencia» no;
  - el patrón `_DECIMAL` no se extrae.
- Comando: `pixi run python -m pytest server/tests/django/test_glosario_topografia.py -q; pixi run test-visor`.

### 5. Coordenadas
No hay efecto.

### 6. Contratos
Ninguno. Criterio: `git diff --stat main -- contracts server/jej_kernel/reglas.py web-viewer/src/geo-core` vacío.

### 7. Riesgos y hallazgos que se derivan (no se arreglan en T15)
- **Riesgo:** la T4 de G-V1 también edita `GLOSARIO_UI.md`. T15 va primero; `gestion` trae `topo-ui` antes de su T4 y reutiliza la tabla de términos.
- **H1:** el literal «cambio de datos» está fuera de `textos.py` (`server\topografia\servicios.py:209`).
- **H2:** `anuncio_baja` recibe los códigos del enum, así que la persona leería `SIN_GEOREFERENCIA`. Hay pruebas que esperan esos códigos (`test_topografia_servicios.py:293,441,593`).
  - Va a la T6 de UI-Topo: mostrar la etiqueta de la insignia y dejar el código solo en la auditoría.
- **H3:** el enum del contrato es `SIN_GEOREFERENCIA`, con una sola R (`survey-frame-1` y `georref_estado.py`). La ficha de wireframes lo escribe con dos (`FICHA_UI_TOPO_GEORREF_WIREFRAMES.md:144`).
  - No se toca el contrato; la interfaz nunca debe mostrar el enum.
- **H4:** `mostrar_decimal` muestra el valor exacto y sin miles, lo que contradice G1=c de G-V1. Ver D-NUM.
- **H5:** hay dos frases casi iguales sobre el vínculo (`FRASE_VINCULO_NO_RIGUROSO` y `QUE_NO_DEMUESTRA_VINCULO[0]`). Unificarlas queda para más adelante.

### 8 y 9. Verificación y cierre
- `/verificar-cambios` y el subagente `reviewer`.
- El cierre va con la T16 de UI-Topo.

---
