# ADR 0017 — Plano rápido (borrador) frente a lámina oficial

- Estado: aceptado (transcrito del plan v2 §5 y ficha §6)
- Fecha: 2026-12-09

## Decisión
- **Plano rápido:** generado en el servidor, determinista, marcado «BORRADOR – NO OFICIAL», con rótulo (proyecto, línea,
  DesignVersion, escala, fecha, generador@versión, ID). En el encargo 1: planta y corte por estación, solo con ezdxf
  (sin HLR/cadquery ni PDF). Todo TEXT lleva XDATA `ref`/`campo`.
- **Lámina oficial:** solo en el CAD vía MCP, con plantilla protegida usada **por copia**; nunca se modifican plantillas
  ni entregables cerrados sin autorización (D:\I+D\CLAUDE.md). Sin firma ni APROBADO automáticos.

## Verificación (golden)
EL ±1 mm, pendiente ±0,01 %, mismo SHA normalizado en dos corridas (se omiten fechas/GUID/sello de ezdxf),
control negativo (+1 mm cambia SHA y texto), `NO_CABE_EN_HOJA` con denominador sugerido.

## Consecuencias
Un plano rápido pasará a «desactualizado» cuando se publique una versión nueva (aún no implementado en el modelo de datos).
