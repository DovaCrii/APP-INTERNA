---
paths:
  - "server/jej_kernel/geo.py"
  - "server/jej_kernel/canonico.py"
  - "server/jej_kernel/comparar.py"
  - "server/jej_kernel/modelo/**"
  - "web-viewer/src/geo-core/**"
  - "web-viewer/src/scene/**"
  - "web-viewer/src/medir/**"
  - "web-viewer/src/sketch/**"
  - "contracts/schemas/georeference-1.schema.json"
  - "contracts/fixtures/geo/**"
---
# Precisión espacial (ADR 0004)
- Marcos: G (GLB Y-up mm) → S (escena Z-up mm, `S(g) = (gx, −gz, gy)`) → U (E/N/EL m, origen, θ, k). No cambiar sin arnés de regresión.
- Transformaciones en float64 en CPU (`geo.py` ≡ `geo.ts`, golden compartidos, tolerancia 0,01 mm). La GPU recibe float32 relativo a RTC; presupuesto 0,01 mm ⇔ |x| < 262 144 mm (`RTC_RADIO_MAX_MM`).
- Python y TS deben dar el mismo SHA canónico (`jej.canonico/2`, redondeo medio-par escalado, aritmética entera); todo cambio agrega casos en `contracts/fixtures/geo/canonico_casos.json` en ambos lenguajes.
- geo-core solo hace aritmética: no valida EPSG ni datum (C-15 abierta). No asumir EPSG, zona UTM ni origen comunes entre proyectos.
- Sufijos de unidad obligatorios (`_m`, `_mm`, `_pct`, `_deg`); `scripts/lint_schemas.py` los controla.
- Todo PR que toque estos archivos declara el efecto sobre coordenadas, unidades y precisión, y el golden que lo cubre.
