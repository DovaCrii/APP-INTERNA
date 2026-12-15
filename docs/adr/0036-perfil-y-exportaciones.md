# ADR 0036 — Perfil longitudinal derivado del trazado y sus exportaciones

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: ficha `docs/ux/FICHA_T12_TOPO_PERFIL.md` (Opus 5.5, decisión D-T12-1 A del usuario); ficha v3.1 `docs/ux/FICHA_VISOR_V3_1.md` (U-V4 A, T8)
- Número 0036 reservado y verificado libre en todas las ramas (`git log --all --name-only -- docs/adr`: existen 0034 y 0035 fuera de main).

## Contexto
El trazado (`route-model-1`) es la fuente y el 3D es derivado (ADR 0012). El visor v3 necesita un perfil longitudinal de la línea (nodos, tramos, envolvente, componentes, soportes)
y su exportación (CSV técnico y SVG con sello BORRADOR). La ficha v3.1 aprobó calcular ese perfil en el kernel (U-V4 A), pero esa tarea (T8) aún no se ejecutó.
El usuario decidió adelantarla como T12a (D-T12-1 A) para que el terreno del MDT se pueda agregar después como campo aditivo (T12b) sin esperar la v3.1 completa.

## Decisión
1. El perfil es un **derivado** del `route-model-1`: lo calcula `server/jej_kernel/perfil.py` (Python puro, sin Django) y se serializa como `profile-view-1` (`jej.profile-view/1`).
   El visor solo lo dibuja; no calcula estaciones ni cotas.
2. La estación es la longitud 3D acumulada (`ruta.estacion_total_m`); la pendiente es 100·ΔZ/horizontal (%). Sin transformación de marco: E/N/EL en metros, float64 (ADR 0004).
3. El documento lleva `route_sha256` y `georeference_id` para trazar su origen, y los cuatro relojes con procedencia (ADR 0018). Una cadena rota produce el error `CADENA_ROTA` y nada parcial.
4. **Terreno aditivo posterior:** en esta versión `terreno` es `null` con `terreno_motivo` = `SIN_DATOS`. El terreno sacado del MDT (muestreo por celda contenedora, sin interpolar, mismo marco)
   se agrega después como cambio aditivo del contrato, con su propio diff aprobado por el usuario (T12b-1). Ningún valor de terreno se inventa ni se interpola.
5. Las exportaciones (CSV, SVG) llevan el sello «BORRADOR – NO OFICIAL» y un JSON de procedencia con SHA-256; no son lámina oficial (ADR 0017). El DXF del perfil queda para una etapa posterior.
6. `profile-view-1` y su golden requieren aprobación humana del diff de `contracts/` antes de implementar el kernel.

## Consecuencias
- Un contrato nuevo en `contracts/` (el recuento de esquemas pasa de 20 a 21) y un golden en `contracts/fixtures/linea_fx/`.
- El terreno se dibuja en escalones (un valor por celda), no como línea continua, para no sugerir una interpolación que no existe.
- Coordenadas, unidades y precisión: no cambia ningún marco espacial; la tolerancia del golden es EL ±1 mm y pendiente ±0,01 %.
- Visor reconstruido por contrato (ADR 0023): el perfil se declara en el contrato funcional; no se afirma «sin regresiones».
- Topografía (ADR 0034, «Topografía, rama encargo-12-topo», todavía no está en main) aportará el derivado `MUESTREO` que alimenta el terreno.

## Alternativas descartadas
- Diferir hasta ejecutar la v3.1 completa (D-T12-1 B): bloquea Topografía sin necesidad, pues T8 no depende de T0–T7.
- Guardar el muestreo en un JSON o CSV de un derivado `MUESTREO` sin `profile-view-1` (D-T12-1 C): crea un formato fuera de `contracts/`, que es el origen único de los formatos.
- Calcular el perfil en el visor: duplicaría la lógica de estaciones y rompería el principio de kernel como fuente.

## Notas
- **Estado de implementación (2026-12-14, ficha O-5):** [H] el cálculo del perfil existe en el kernel (`server/jej_kernel/perfil.py`) y su contrato (`profile-view-1`); no hay código de perfil en `web-viewer/src`. Quedan pendientes la Decisión 5 (exportaciones CSV y SVG con sello BORRADOR) y el dibujo del perfil en el visor: ficha v3.1, T9.
