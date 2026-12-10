---
name: ficha-encargo
description: Plantilla de ficha de planificación Opus→Sonnet para un encargo o tarea de APP-INTERNA, con tareas verificables y cierre con informe. Úsala al planificar en Plan Mode o desde el agente planner.
---
# Ficha — Encargo <n>: <título>  (Opus 5.5 · fecha · rama)
1. Objetivo y fuera de alcance.
2. Hechos y supuestos: [H] con fuente · [E] · [S] · NV.
3. Decisiones del usuario requeridas (opciones + recomendación); qué se bloquea sin ellas.
4. Tareas T1..Tn: archivos exactos · dependencia · criterio de aceptación medible · comando de verificación.
5. Efecto sobre coordenadas/unidades/precisión y golden que lo cubre.
6. Contratos tocados (`contracts/`, `reglas.py`, `geo-core`) → requiere aprobación humana.
7. Riesgos y controles negativos.
8. Verificación final: `/verificar-cambios`; revisión: subagente `reviewer`.
9. Cierre (lo hace Sonnet): `docs/INFORME_ENCARGO<n>.md` con el formato de los informes anteriores (ejecutor, verificación, criterios, hallazgos, decisiones, límites) y actualización de `knowledge/ESTADO.md`.
