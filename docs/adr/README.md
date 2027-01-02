# Índice de ADR

Fuente de verdad del estado: la línea `Estado` de cada archivo. Este índice lo resume (2026-12-15, revisión en bloque O-5). Plantilla: `0000-plantilla.md`. Un ADR «propuesto» no es vigente hasta que el usuario lo acepta. El 2026-12-15 el usuario aceptó en bloque los 18 propuestos (ficha O-5; ver `docs/INFORME_ENCARGO19.md`). «Aceptado» significa decidido, no implementado: el estado de implementación está en cada ADR y en `knowledge/ESTADO.md`.

## ADR existentes
| Nº | Título | Estado | Archivo |
|---|---|---|---|
| 0002 | Pila del servidor: Django ASGI + htmx + ninja + django-tasks-db (PostgreSQL con pool) | aceptado (2026-12-10) | `0002-pila-servidor.md` |
| 0004 | Marco espacial: float64 en CPU, RTC float32 | aceptado | `0004-marco-espacial.md` |
| 0005 | Identidad estable: `jej_id`, `deriva_de` | aceptado | `0005-identidad.md` |
| 0006 | Almacén global de archivos con procedencia por proyecto | aceptado (2026-12-15) | `0006-almacen-global-procedencia.md` |
| 0010 | Licencias de código y componentes de terceros | aceptado (2026-12-15) | `0010-licencias.md` |
| 0012 | Diseño paramétrico: el trazado es la fuente | aceptado | `0012-diseno-parametrico.md` |
| 0016 | Intercambio con herramientas de autoría (E1 JSON / E2 DXF) | aceptado para E1/E2 | `0016-intercambio.md` |
| 0017 | Plano rápido (borrador) frente a lámina oficial | aceptado | `0017-plano-rapido.md` |
| 0018 | Cuatro relojes con procedencia y comparativas C1/C2/C3 | aceptado para relojes y C1; C2 y C3 pendientes | `0018-relojes-comparativas.md` |
| 0023 | Visor reconstruido por contrato | aceptado | `0023-visor-reconstruido-por-contrato.md` |
| 0024 | Tokens de diseño y marca del visor | aceptado (2026-12-15) | `0024-tokens-y-marca-visor.md` |
| 0025 | Motores de cálculo hidráulico | aceptado (2026-12-15) | `0025-motores-hidraulicos.md` |
| 0026 | Continuidad de la fricción en la banda de transición | aceptado (2026-12-15) | `0026-friccion-transicion.md` |
| 0027 | Visor v3: interfaz de aplicación de ingeniería | aceptado (2026-12-15) | `0027-visor-v3-interfaz-de-ingenieria.md` |
| 0028 | MVP: APP-INTERNA absorbe lo mejor de los repositorios Aero* | aceptado (2026-12-15) | `0028-mvp-aero-p340.md` |
| 0029 | Seguimiento: incidencias y avance C3 | aceptado (2026-12-15) | `0029-seguimiento-incidencias-y-avance-c3.md` |
| 0030 | Visibilidad del Mandante en incidencias | aceptado (2026-12-15) | `0030-visibilidad-del-mandante.md` |
| 0031 | Avance C3: fecha del hecho y fecha de registro | aceptado (2026-12-15) | `0031-fechas-de-avance-hecho-y-registro.md` |
| 0032 | Marcos de coordenadas por levantamiento | aceptado (2026-12-15) | `0032-marcos-por-levantamiento.md` |
| 0033 | Rescate ampliado de Aero* | aceptado (2026-12-15) | `0033-rescate-ampliado-aero.md` |
| 0034 | Sección Topografía: procesamiento en el worker y AeroGeo como motor externo | aceptado (2026-12-15) | `0034-topografia-worker-aerogeo-externo.md` |
| 0035 | Capa visual de las pantallas de gestión (Django) | aceptado (2026-12-15) | `0035-capa-visual-gestion.md` |
| 0036 | Perfil longitudinal derivado del trazado y sus exportaciones | aceptado (2026-12-15) | `0036-perfil-y-exportaciones.md` |
| 0040 | Entrada y navegación de la plataforma | aceptado (2026-12-15) | `0040-entrada-y-navegacion.md` |
| 0042 | Presentación del Mandante y evidencia | aceptado (2026-12-15) | `0042-presentacion-mandante-y-evidencia.md` |
| 0043 | Aislamiento entre proyectos y membresías | aceptado (2026-12-15) | `0043-aislamiento-y-membresias.md` |
| 0044 | Conexión a proveedores GNSS: el descargador vive en AeroGeo y la plataforma ingiere por manifiesto | propuesto (2026-12-15; decide el usuario) | `0044-conexion-a-proveedores-gnss.md` |
| 0045 | Vuelo AeroGeo como candidato: la plataforma ingiere la salida `vuelo-ppk` por manifiesto y SHA-256 | aceptado (2026-12-22; D-E5, «Aprobar todo») | `0045-vuelo-aerogeo-como-candidato.md` |
| 0046 | Dirección visual D: sobria y técnica | aceptado (2026-12-22; U1-U3; enmienda 2026-12-23, variante A) | `0046-direccion-visual-d.md` |
| 0048 | Visor en línea: paquetes publicados y nube en formato Potree 2 en el visor actual | aceptado (2026-12-29) | `0048-visor-en-linea-paquetes-potree.md` |
| 0049 | Segundo factor para las cuentas sin clasificar | propuesto (2026-12-29; decide el usuario) | `0049-segundo-factor-cuentas-sin-clasificar.md` |
| 0050 | SOFOS Viewer: identidad, fondo oscuro y distribución del visor en línea | aceptado (2026-12-29; decidido, no implementado) | `0050-sofos-viewer.md` |
| 0051 | Realce visual, separado del dato (relieve del visor de datos) | aceptado | `0051-realce-visual-separado-del-dato.md` |
| 0052 | Distribución v5 del SOFOS Viewer | aceptado (2026-12-29; implementado en rama local, sin PR) | `0052-distribucion-v5-sofos-viewer.md` |
| 0053 | Cálculo del perfil de una nube en el visor | aceptado (2026-12-29; decidido, no implementado) | `0053-calculo-de-perfil-de-nube-en-el-visor.md` |
| 0054 | SOFOS Viewer como aplicación independiente | aceptado (2026-12-30; implementado en rama local, sin PR ni instalación) | `0054-sofos-viewer-aplicacion-independiente.md` |
| 0055 | Carga desde la web, proyectos desde la web y conversión en el servidor | aceptado (2026-12-31; implementación por bloques, sin despliegue) | `0055-carga-web-y-conversion-en-servidor.md` |
| 0056 | Ver varios archivos de un proyecto juntos | aceptado (2026-12-31; en rama local, sin despliegue) | `0056-ver-varios-archivos-juntos.md` |
| 0057 | Notas ancladas en SOFOS Viewer | aceptado (en rama local, sin despliegue) | `0057-notas-ancladas-en-sofos-viewer.md` |

## Planificados que NO existen (títulos del plan v2, `knowledge/archivo/PLAN_V2_2026-12-09.md` línea 214)
No hay archivo; no se deben citar como vigentes. Si se redactan, conservan el número.
| Nº | Título planificado |
|---|---|
| 0001 | Enfoque B simplificado |
| 0003 | Motor 3D único |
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

## Números RESERVADOS (sin archivo en `main`)
Tabla única de reserva. Un número aparece en una sola tabla (existentes, planificados o reservados); `server/tests/docs/test_indice_adr.py` lo comprueba. Si se redacta un reservado, pasa a «ADR existentes» y sale de esta tabla.
| Nº | Tema | Disparador (cuándo se redacta) | Origen |
|---|---|---|---|
| 0037 | Mandante en Topografía | antes de abrir Topografía al Mandante; hasta entonces responde 404 (ADR 0040 §5) | D-ADR, `docs/ux/HOJA_DE_RUTA_2026-12-14.md:130` |
| 0038 | Visibilidad y presentación | al ejecutar la ficha v3.1 T13 (ficha de visibilidad y presentación del visor) | D-ADR, `docs/ux/HOJA_DE_RUTA_2026-12-14.md:130` |
| 0039 | Movimiento | al ejecutar la ficha de Movimiento y portada v2 | D-ADR, `docs/ux/HOJA_DE_RUTA_2026-12-14.md:130` |
| 0041 | IA-1 | antes de cualquier asistente AI que lea datos del proyecto (CLAUDE.md §4) | D-ADR, `docs/ux/HOJA_DE_RUTA_2026-12-14.md:130` |
| 0047 | Publicación y operación en p340 | al ejecutar el encargo 36 (T0) | ficha de los encargos 35 y 36 |

Diferidos por decisión D-R (ficha O-5): 0037, 0038, 0039 y 0041 no se redactan en este bloque.

Siguiente número libre: 0058.
