# ADR 0018 — Cuatro relojes con procedencia y comparativas C1/C2/C3

- Estado: aceptado para los relojes y C1; C2 y C3 pendientes (plan v2 §6, ficha §2 y §4.5)
- Fecha: 2026-12-09

## Decisión
- Cada esquema lleva un bloque `relojes` con diseño, captura, planificación y ejecución; cada reloj tiene
  `valor` (o null), `procedencia` (`DECLARADA | EXTRAIDA_DE_METADATOS | INFERIDA | FIXTURE | NO_APLICA`) y `fuente`.
  Un valor sin fecha exige `NO_APLICA`; con fecha exige fuente no vacía.
- **C1 (diseño↔diseño)**, implementada: se empareja por `id`; AGREGADO / QUITADO / DESPLAZADO (Δ > `c1_tol_pos_mm`) /
  MODIFICADO / SIN_CAMBIO; la tolerancia es un parámetro de proyecto declarado con fuente (nunca por defecto).
  La salida siempre incluye `que_no_demuestra`.
- C2 (diseño↔realidad) y C3 (plan↔real) quedan para la fase 4.

## Consecuencias
El reloj de diseño del route-model no entra en el SHA canónico (cambia de fecha sin cambiar el diseño).
