# Conocimiento del repositorio — índice

Mapa de dónde está cada cosa. No se copia contenido de `docs/`: se enlaza. La memoria automática de Claude Code (`~\.claude\projects\…\memory\`) es personal y local; esto es lo que se comparte por Git.

| Quiero saber… | Archivo |
|---|---|
| Estado vivo: qué está confirmado, propuesto y pendiente; línea base de pruebas | `knowledge/ESTADO.md` |
| Errores ya resueltos que no deben repetirse | `knowledge/LECCIONES.md` |
| Por qué se decidió algo (pila, marcos, identidad, trazado, intercambio, planos, relojes, visor) | `docs/adr/` |
| Qué entregó cada encargo y sus límites | `docs/INFORME_ENCARGO1.md`, `docs/INFORME_ENCARGO2.md`, `docs/INFORME_GATE_S0_S2.md` |
| Qué hace y qué no hace el visor (estado por función) | `docs/visor/CONTRATO_FUNCIONAL.md` |
| Diseño de interfaz | `docs/ux/ESPEC_UX_UI_v01.md` |
| Versiones de dependencias | `docs/VERSIONES.md` |
| Plantilla de PR | `docs/PR_TEMPLATE.md` |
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
