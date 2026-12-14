# Índice de ADR

Fuente de verdad del estado: la línea `Estado` de cada archivo. Este índice lo resume (2026-12-14). Plantilla: `0000-plantilla.md`. Un ADR «propuesto» no es vigente hasta que el usuario lo acepta (decisión D9 de `docs/ux/REVISION_BRECHAS_2026-12-14.md`: revisarlos en bloque con Opus; como mínimo aceptar 0030 y 0032 antes del piloto).

## ADR existentes
| Nº | Título | Estado | Archivo |
|---|---|---|---|
| 0002 | Pila del servidor: Django ASGI + htmx + ninja + django-tasks-db (PostgreSQL con pool) | aceptado (2026-12-10) | `0002-pila-servidor.md` |
| 0004 | Marco espacial: float64 en CPU, RTC float32 | aceptado | `0004-marco-espacial.md` |
| 0005 | Identidad estable: `jej_id`, `deriva_de` | aceptado | `0005-identidad.md` |
| 0010 | Licencias de código y componentes de terceros | propuesto | `0010-licencias.md` |
| 0012 | Diseño paramétrico: el trazado es la fuente | aceptado | `0012-diseno-parametrico.md` |
| 0016 | Intercambio con herramientas de autoría (E1 JSON / E2 DXF) | aceptado para E1/E2 | `0016-intercambio.md` |
| 0017 | Plano rápido (borrador) frente a lámina oficial | aceptado | `0017-plano-rapido.md` |
| 0018 | Cuatro relojes con procedencia y comparativas C1/C2/C3 | aceptado para relojes y C1; C2 y C3 pendientes | `0018-relojes-comparativas.md` |
| 0023 | Visor reconstruido por contrato | aceptado | `0023-visor-reconstruido-por-contrato.md` |
| 0024 | Tokens de diseño y marca del visor | propuesto | `0024-tokens-y-marca-visor.md` |
| 0025 | Motores de cálculo hidráulico | propuesto | `0025-motores-hidraulicos.md` |
| 0026 | Continuidad de la fricción en la banda de transición | propuesto | `0026-friccion-transicion.md` |
| 0027 | Visor v3: interfaz de aplicación de ingeniería | propuesto | `0027-visor-v3-interfaz-de-ingenieria.md` |
| 0028 | MVP: APP-INTERNA absorbe lo mejor de los repositorios Aero* | propuesto | `0028-mvp-aero-p340.md` |
| 0029 | Seguimiento: incidencias y avance C3 | propuesto | `0029-seguimiento-incidencias-y-avance-c3.md` |
| 0030 | Visibilidad del Mandante en incidencias | propuesto | `0030-visibilidad-del-mandante.md` |
| 0031 | Avance C3: fecha del hecho y fecha de registro | propuesto | `0031-fechas-de-avance-hecho-y-registro.md` |
| 0032 | Marcos de coordenadas por levantamiento | propuesto | `0032-marcos-por-levantamiento.md` |
| 0033 | Rescate ampliado de Aero* | propuesto | `0033-rescate-ampliado-aero.md` |

## Planificados que NO existen (títulos del plan v2, `knowledge/archivo/PLAN_V2_2026-12-09.md` línea 214)
No hay archivo; no se deben citar como vigentes. Si se redactan, conservan el número.
| Nº | Título planificado |
|---|---|
| 0001 | Enfoque B simplificado |
| 0003 | Motor 3D único |
| 0006 | Almacenamiento inmutable (la revisión del 2026-12-14 lo reutiliza para el alcance del almacén, D5: blob global con procedencia por proyecto, antes de E-D) |
| 0007 | Jobs con capacidades |
| 0008 | Colaboración sin CRDT |
| 0009 | AI |
| 0011 | Offline |
| 0013 | Dueño del trazado |
| 0014 | Rust por núcleo medido |
| 0015 | Entorno local `pixi` y paso a servidor |
| 0019 | Integración That Open |
| 0020 | UI de la isla Svelte/React según S4 |
| 0021 | Sincronización sin motor (REST + SSE + bandeja) |
| 0022 | Caddy en local y servidor con archivos autorizados |

## Números RESERVADOS (sin archivo todavía)
| Nº | Tema | Origen |
|---|---|---|
| 0034 | Topografía | rama `encargo-12-topo` |
| 0035 | Capa visual de gestión | rama `encargo-13-gestion-visual` |
| 0036 | Perfil y exportaciones | reservado |
| 0037 | Mandante en Topografía | reservado |
| 0038 | Visibilidad y presentación | reservado |
| 0039 | Movimiento | reservado |
| 0040 | Entrada y navegación | reservado |
| 0041 | IA-1 | reservado |

Siguiente número libre: 0042.
