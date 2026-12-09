# ADR 0016 — Intercambio con herramientas de autoría (agnóstico)

- Estado: aceptado para E1/E2 (transcrito del plan v2 §5 y ficha §5)
- Fecha: 2026-12-09

## Decisión
Todo adaptador produce un ChangeSet `IMPORTADO` con la misma QA y revisión que una edición. Rutas:
- **E1** JSON de ejes `exchange/1` (principal, un exportador por herramienta).
- **E2** DXF con convención `jej.dxf-conv/1` (respaldo universal): POLYLINE 3D en capa `JEJ-ME-<codigo>-EJE`,
  XDATA app `JEJ` (códigos 1000), INSERT con ATTRIB en capas SOP/VAL, `$INSUNITS = 6`, `layer-map/1` por proyecto.
- E3 IFC, E4 DGN (solo vía export) y E5 PCF quedan fuera del encargo 1.
Cualquier error rechaza la importación completa; no hay importación parcial.

## Errores definidos
`UNIDADES_NO_SOPORTADAS`, `XDATA_INVALIDO`, `XDATA_INCONSISTENTE`, `CADENA_ROTA`, `EXTREMO_ABIERTO`,
`BLOQUE_NO_MAPEADO`, `ATRIBUTO_FALTANTE`, `INSERCION_FUERA_DE_EJE`.

## Consecuencias
La convención DXF está probada solo con DXF generados con ezdxf; debe revisarse con archivos CAD reales
(AutoCAD/BricsCAD, y export de OpenPlant) antes de darla por válida. La ida y vuelta hacia OpenPlant no está probada.
