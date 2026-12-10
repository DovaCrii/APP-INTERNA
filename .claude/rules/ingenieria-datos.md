---
paths:
  - "server/jej_kernel/**"
  - "worker/**"
  - "contracts/**"
  - "scripts/gen_*.py"
---
# Datos de ingeniería
- Ningún valor de ingeniería por defecto en código: parámetros de proyecto con fuente, o FIXTURE marcado. Las tolerancias (p. ej. `c1_tol_pos_mm`) son parámetros declarados, nunca constantes.
- Relojes con procedencia (ADR 0018): un valor con fecha exige fuente; sin fecha, `NO_APLICA`.
- El trazado (`route-model/1`) es la fuente; GLB, IFC, BOM y planos son derivados regenerables (ADR 0012). Identidad por `jej_id`, nunca por nombre de malla (ADR 0005).
- Importaciones todo o nada (ADR 0016). `publicable = falla == 0 y no_evaluado == 0`.
- Esquemas en `contracts/` y `jej_kernel/reglas.py`: solo con aprobación humana previa y plan de Opus.
- Generadores deterministas: repetir el generador no debe dejar diff (`git status` limpio).
