# ADR 0004 — Marco espacial: float64 en CPU, RTC float32, convenciones inmutables

- Estado: aceptado (transcrito del plan v2 y de la ficha del encargo 1; sin decisiones nuevas)
- Fecha: 2026-12-09
- Origen: plan v2 §4 (Georreferenciación) y ficha §3

## Contexto
El visor actual trabaja con GLB Y-up en mm (origen local) y escena Z-up en mm, y exporta UTM en metros
(`visor_3D_README.md` §3.2). Las coordenadas UTM son grandes y float32 pierde resolución (a 262 144 mm de
distancia al centro, la media ulp ya es 0,0078 mm).

## Decisión
- Marcos: G (GLB, Y-up, mm) → S (escena, Z-up, mm) con `S(g) = (gx, −gz, gy)` → U (proyectado E/N/EL, m) con
  origen, rotación θ y factor k: `E = E0 + k·(c·sx − s·sy)/1000`, `N = N0 + k·(s·sx + c·sy)/1000`, `EL = H0 + sz/1000`.
- Todas las transformaciones en float64 en CPU (`geo.py` y `geo.ts`, con golden compartidos, tolerancia 0,01 mm).
- La GPU recibe float32 relativo a un centro RTC; presupuesto 0,01 mm ⇔ |x| < 262 144 mm (`RTC_RADIO_MAX_MM`).
- Una `GeoReference` por escena; los cambios de datum/geoide se hacen solo en el servidor con PROJ (aún no implementado).
- Las convenciones no cambian sin arnés de regresión.

## Consecuencias
- geo-core solo hace aritmética: **no valida EPSG ni datum** ni decide el significado de `factor_escala` (C-15 abierta).
- Escenas > ~5 km necesitarán suborígenes por tesela (fuera de este encargo).

## Alternativas descartadas
float32 global con coordenadas UTM; Cesium como motor principal por doble precisión (plan v2 §2.3).
