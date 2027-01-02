# Conocimiento del repositorio — índice

Mapa de dónde está cada cosa. No se copia contenido de `docs/`: se enlaza. La memoria automática de Claude Code (`~\.claude\projects\…\memory\`) es personal y local; esto es lo que se comparte por Git.

| Quiero saber… | Archivo |
|---|---|
| Estado vivo: qué está confirmado, propuesto y pendiente; línea base de pruebas | `knowledge/ESTADO.md` |
| Retomar el trabajo: bloques, ramas, PR y pendientes del usuario (skill `continuidad-de-proceso`) | `knowledge/CONTINUIDAD.md` |
| Errores ya resueltos que no deben repetirse | `knowledge/LECCIONES.md` |
| Por qué se decidió algo (pila, marcos, identidad, trazado, intercambio, planos, relojes, visor) | `docs/adr/` |
| Qué entregó cada encargo y sus límites (informes) | `docs/INFORME_ENCARGO1.md`, `docs/INFORME_ENCARGO2.md`, `docs/INFORME_ENCARGO3.md`, `docs/INFORME_ENCARGO4.md`, `docs/INFORME_ENCARGO5.md` (H1), `docs/INFORME_ENCARGO6.md` (visor v2), `docs/INFORME_ENCARGO7.md` (visor v3), `docs/INFORME_ENCARGO8_MVP_BASE.md` (MVP base), `docs/INFORME_ENCARGO13.md` (gestión visual), `docs/INFORME_ENCARGO17.md` (higiene de CI y protocolo E2E), `docs/INFORME_ENCARGO19.md` (aceptación en bloque de ADR), `docs/INFORME_ENCARGO20.md` (descargas GNSS: ADR 0044 e ingesta), `docs/INFORME_H1B.md`, `docs/INFORME_SPIKE_S1B.md`, `docs/INFORME_GATE_S0_S2.md`; encargos 21 a 34: `docs/INFORME_ENCARGO21.md`, `docs/INFORME_ENCARGO23.md`, `docs/INFORME_ENCARGO24.md`, `docs/INFORME_ENCARGO27.md`, `docs/INFORME_ENCARGO28.md`, `docs/INFORME_ENCARGO30.md`, `docs/INFORME_ENCARGO31.md`, `docs/INFORME_ENCARGO32.md`, `docs/INFORME_ENCARGO33.md`, `docs/INFORME_ENCARGO34.md`, `docs/INFORME_API404.md`; encargos 35 a 60: `docs/INFORME_ENCARGO35.md`, `docs/INFORME_ENCARGO41.md`, `docs/INFORME_ENCARGO42.md`, `docs/INFORME_ENCARGO56.md`, `docs/INFORME_ENCARGO59.md`, `docs/INFORME_ENCARGO60.md`, `docs/INFORME_ENCARGO61.md`, `docs/INFORME_ENCARGO62.md`, `docs/INFORME_ENCARGO63.md`, `docs/INFORME_ENCARGO65.md` (incluye el 64), `docs/INFORME_ENCARGO66.md` (compuerta T0: cumplida en WSL2 con parche), `docs/INFORME_ENCARGO67.md` |
| Instalar, operar y recorrer (guías) | `docs/operacion/DESPLIEGUE.md` (plataforma), `docs/operacion/DESPLIEGUE_VIEWER.md` (SOFOS Viewer), `docs/operacion/RECORRIDO_VIEWER.md` (demostración con datos FIXTURE) |
| Fichas de diseño y flujo de Opus (UX) | `docs/ux/FICHA_VISOR_V3.md`, `docs/ux/FICHA_VISOR_V3_1.md`, `docs/ux/FICHA_VISOR_V3_CORRECCIONES.md`, `docs/ux/FICHA_VISOR_V3_REVISION_7C.md`, `docs/ux/FICHA_VISOR_V3_REVISION_7D.md`, `docs/ux/FICHA_VISOR_V3_REVISION_7E.md`, `docs/ux/FICHA_VISOR_V3_REVISION_7F.md`, `docs/ux/FICHA_VISOR_V3_REVISION_7G.md`, `docs/ux/FICHA_MOVIMIENTO_PORTADA_V2.md`, `docs/ux/FICHA_GEORREF_G1.md`, `docs/ux/FICHA_RESCATE_AERO.md`, `docs/ux/FICHA_SEGUIMIENTO_11B.md`, `docs/ux/FICHA_SEGUIMIENTO_C4D.md`, `docs/ux/FICHA_TOPO0_AEROGEO.md`, `docs/ux/FICHA_IA1_METODOLOGIA_PENDIENTE.md` |
| Fichas de gestión, topografía, navegación y vistas (UX) | `docs/ux/FICHA_GESTION_VISUAL.md`, `docs/ux/FICHA_GESTION_VISUAL_T9_CORRECCIONES.md`, `docs/ux/FICHA_GESTION_VISUAL_T10_REVISION.md`, `docs/ux/FICHA_T12_TOPO_PERFIL.md`, `docs/ux/FICHA_T15_GLOSARIO_TOPO.md`, `docs/ux/FICHA_UI_TOPO_GEORREF.md`, `docs/ux/FICHA_UI_TOPO_GEORREF_WIREFRAMES.md`, `docs/ux/FICHA_ENTRADA_NAVEGACION_ORIGINAL_2026-12-10.md`, `docs/ux/FICHA_ENTRADA_NAVEGACION_V2.md`, `docs/ux/FICHA_VISTAS_CAMARA_E57.md`, `docs/ux/FICHA_FLAKY_E2E_VISOR.md` |
| Fichas de los encargos 21 a 34 | `docs/ux/FICHA_E21_VUELO_AEROGEO.md`, `docs/ux/FICHA_E23_PATRONES_ECMA.md`, `docs/ux/FICHA_E24_VISOR_MARCOS.md`, `docs/ux/FICHA_E27_ESTADOS_GESTION.md`, `docs/ux/FICHA_E28_CONSOLIDADA.md`, `docs/ux/FICHA_E28_SISTEMA_VISUAL_D.md`, `docs/ux/FICHA_E30_SEGUIMIENTO.md`, `docs/ux/FICHA_E30_DELTA.md`, `docs/ux/FICHA_E31_INGRESO_INICIO.md`, `docs/ux/FICHA_E32_DECLARAR_AVANCE.md`, `docs/ux/FICHA_E33_VISTA_MANDANTE.md`, `docs/ux/FICHA_E34_ROBUSTEZ.md` |
| Hoja de ruta (2026-12-14) | `docs/ux/HOJA_DE_RUTA_2026-12-14.md` |
| Protocolo de estabilidad E2E y registro de corridas (visor y gestión) | `docs/PROTOCOLO_E2E.md` |
| Ramas, worktrees, sincronización con `main` y retiro | `docs/PROCESO_RAMAS_Y_WORKTREES.md` |
| Proceso GNSS de AeroGeo (documento de rescate, solo descriptivo; sin código) | `docs/topo/PROCESO_GNSS_AEROGEO.md` |
| Conexión a proveedores GNSS (ADR 0044, propuesto): descargador en AeroGeo, ingesta por manifiesto | `docs/adr/0044-conexion-a-proveedores-gnss.md` |
| Revisión de brechas de Opus (2026-12-14) y backlog E-H a E-I | `docs/ux/REVISION_BRECHAS_2026-12-14.md` |
| Índice de ADR: estado, planificados inexistentes y números reservados | `docs/adr/README.md` |
| Qué hace y qué no hace el visor (estado por función) | `docs/visor/CONTRATO_FUNCIONAL.md` |
| Diseño de interfaz | `docs/ux/ESPEC_UX_UI_v01.md` |
| Resumen operativo del diseño aprobado | `DESIGN.md` |
| Auditoría con kit v2 y correcciones (encargo 41) | `docs/ux/FICHA_E41_AUDITORIA.md` |
| Versiones de dependencias | `docs/VERSIONES.md` |
| Plantilla de PR | `docs/PR_TEMPLATE.md` |
| Configuración de Claude Code: inventario, brechas frente a prácticas externas y decisiones D1 a D7 pendientes | `docs/CLAUDE_CODE_CONFIG.md` |
| Formatos de datos | `contracts/schemas/` (esquemas) y `contracts/fixtures/` (fixtures sintéticos) |
| Plan v2 aprobado (arquitectura, fases, backlog; con datos de proyecto ficticios) | `knowledge/archivo/PLAN_V2_2026-12-09.md` |
| Visión de producto original (alcance A–D, UX, fases 0–5, comparación de pila A/B/C) | `knowledge/archivo/CLAUDE_rector_2026-12-09.md` (copia íntegra; histórica, puede estar desactualizada) |

## Reglas de mantenimiento
- Entra solo lo comprobado, con fuente (archivo, commit o prueba) y fecha.
- Si una ADR lo cubre, se enlaza y no se copia.
- `ESTADO.md` se actualiza al cerrar cada encargo (paso 9 de la skill `ficha-encargo`).
- Una lección que pasa a regla con alcance (`.claude/rules/`) se borra de `LECCIONES.md` y queda un enlace.
- Separar siempre hecho confirmado, propuesta y pendiente; lo obsoleto se corrige o se elimina, no se deja contradiciendo la arquitectura vigente.
- Nada de datos de clientes ni del piloto.
