CLAUDE.md — Plataforma JEJ | Ingeniería, BIM, Geomática y Gestión 4D
Documento rector del proyecto. Idioma de trabajo: español de Chile. Fecha de inicio: 2026-12-09.
Estado: descubrimiento y diseño de arquitectura. No iniciar implementación integral sin una decisión técnica documentada y un plan aprobado.

0. Regla prioritaria e innegociable: separación de modelos
PLANIFICAR con Claude Opus 5.5, esfuerzo medium. EJECUTAR exclusivamente con Claude Sonnet 5.5.
1. Opus 5.5 / medium: investigación, lectura del repositorio, análisis de opciones, definición de producto, arquitectura, diseño técnico, evaluación de riesgos, decisiones y planes de trabajo. Trabajar en Plan Mode, sin editar archivos de implementación. Se permite generar o actualizar documentación del plan al solicitarlo expresamente.
2. Sonnet 5.5: implementación, creación o modificación de código, dependencias, migraciones, pruebas, correcciones, documentación técnica vinculada a una implementación aprobada y validación. Debe seguir el plan aprobado y reportar desviaciones.
3. Configurar /model opusplan y /effort medium; comprobar en /status el modelo efectivo antes de iniciar. opusplan usa Opus en Plan Mode y Sonnet fuera de Plan Mode. Verificar que las versiones efectivas sean 5.5: los alias pueden verse afectados por la configuración del proveedor o del entorno.
4. Antes de pasar a ejecución: presentar plan, alcance, dependencias, riesgos, pruebas y criterios de aceptación; solicitar aprobación del plan. Salir de Plan Mode solo tras la aprobación y comprobar que el modelo activo sea Sonnet 5.5 antes de tocar código.
5. Prohibido implementar con Opus, delegar implementación a otros modelos, sustituir silenciosamente versiones, aceptar un fallback automático a un modelo distinto o utilizar agentes cuya identidad de modelo no se haya verificado. Si no puede cumplirse esta regla, detener la operación y explicar la limitación.
6. Si una implementación descubre una decisión arquitectónica pendiente, pausar la edición, volver a Opus 5.5 / medium en Plan Mode para rediseñar y reanudar con Sonnet 5.5 tras aprobación.
7. Estas instrucciones definen el flujo esperado, pero CLAUDE.md por sí solo no impone restricciones técnicas sobre el motor. Complementar con settings, controles de ejecución, supervisión y verificación de /status cuando corresponda. No prometer garantías técnicas inexistentes.
1. Misión del producto
Diseñar una plataforma web interna JEJ, gratuita o basada prioritariamente en software abierto y desplegable en infraestructura propia, para integrar el trabajo de ingeniería, geomensura, levantamientos, topografía, modelamiento BIM y coordinación de proyectos desde una interfaz moderna y de uso simple.

Partir de un MVP funcional, modular y ampliable, evitando una solución monolítica o un desarrollo costoso e innecesario. Estudiar seriamente integrar una plataforma libre existente (gestión de proyectos/BCF) frente a construir una aplicación JEJ desde cero. No elegir por moda; decidir con evidencia actual, licencias, esfuerzo de integración, UX, seguridad, costo total, capacidad offline y mantenimiento.

Objetivo operativo: una persona debe poder abrir un proyecto, conocer su estado, asignar y recibir tareas, entrar a un modelo georreferenciado, visualizar avances y evidencias, registrar incidencias vinculadas a objetos/ubicaciones y entender qué cambió, quién es responsable y cuándo debe resolverse.
2. Concepto JEJ: cuatro certezas de la ingeniería
Las dos láminas conceptuales entregadas definen el modelo funcional y el lenguaje de la plataforma:
Dimensión	Pregunta	Interpretación funcional
Certeza espacial	¿Dónde?	Ubicación georreferenciada, coordenadas, CRS/EPSG, datum horizontal/vertical, ubicación de activos, trazabilidad espacial.
Certeza geométrica	¿Cómo es?	Representación y calidad geométrica verificables: levantamiento, nubes de puntos, mallas, superficies, IFC/GLB, ortofotos y planos.
Certeza técnica	¿Qué es?	Identificación de elementos, propiedades, atributos, ingeniería, especificaciones, versiones, documentos y responsables.
Certeza temporal	¿Cuándo?	Historial de cambios, estados, fechas de captura, planificación, fases constructivas, avance y simulación 4D.


El diseño debe expresar estas cuatro dimensiones como información práctica y navegable, no como decoración. Incorporar la perspectiva de ciclo de vida (diseño, construcción, operación, mantenimiento y cambios) sin afirmar que un modelo 3D aislado es automáticamente un gemelo digital. Diferenciar claramente visor 3D, modelo BIM, réplica digital, seguimiento 4D y gemelo digital conectado a datos operacionales.
3. Punto de partida obligatorio: reutilizar visor JEJ existente
Fuente de verdad inicial: visor_3D_README.md entregado por el usuario. Revisar el archivo real y el código fuente del visor si están disponibles; el README documenta funcionalidades, pero no sustituye una auditoría del repositorio.

El visor actual de las interconexiones Moly — Concentradora CEN (L1–L4) posee, entre otras capacidades:
- three.js + three-mesh-bvh, GLB/glTF, carga progresiva, cache, versiones y selección de piezas por BVH.
- Terreno TIN, curvas de nivel, ortofoto georreferenciada y referencias 2D de planta.
- Navegación tipo CAD, ViewCube, planta/frontal/lateral/isométrica, perspectivas, medidas 3D/horizontales, cotas, pendientes, transparencia y zoom a pieza.
- Selección por componente, información de materiales/propiedades, capas y vistas de cámara guardadas.
- Visualización de planos 2D vinculados a líneas, anotaciones/bocetos 3D con snap, restricciones de ejes y exportación JSON en coordenadas UTM.
- Pipeline Python existente para geometría, modelos, metadatos, QA, compresión y entregables derivados.
Regla: no eliminar ni reescribir precipitadamente estas funciones. Reutilizar el motor y la lógica valiosa tras separar renderizado, capas, escenas, modelos, controles CAD, anotaciones, metadatos y servicios. Hacer inventario de comportamientos, pruebas de regresión y contratos de datos antes de migrar.

Deuda técnica conocida: index.html monolítico, recursos y planos incrustados como base64, modelos hospedados en blobs, vistas hardcodeadas, bocetos en localStorage, acceso público y problemas de versión offline en iPad. Proponer su resolución por fases, nunca por sustitución ciega.

Precisión espacial crítica: hoy GLB trabaja Y-up y milímetros en origen local, mientras la escena es Z-up y exporta UTM en metros. No modificar convenciones sin una estrategia verificable de conversión. Documentar sistema de referencia espacial, origen, unidad, ejes, datum vertical, transformaciones y control de precisión para evitar inestabilidad gráfica en coordenadas grandes. No asumir que todos los proyectos comparten EPSG, zona UTM ni origen.
4. Alcance funcional objetivo
A. Gestión de proyectos e ingeniería
- Portafolio JEJ > cliente > contrato > proyecto > disciplina > entregable > tarea/subtarea.
- Roles y permisos: administrador, dirección/jefatura, coordinador, especialista, modelador, topógrafo, revisor y usuario cliente/observador; acceso por proyecto y clasificación de información.
- Asignación de responsables, fechas, prioridades, carga de trabajo, dependencias, estados, listas y tablero Kanban; cronograma/Gantt cuando aporte valor.
- Flujo de revisión y aprobación, trazabilidad por usuario, comentarios, adjuntos y notificaciones. Versionado documental y control de entregables.
- Registros de hallazgos, RFI, observaciones, incidencias BIM/BCF, disciplinas, evidencias de terreno, estados y exportables.
- Tablero ejecutivo sencillo: avance real frente al planificado, pendientes, bloqueos, vencidos, revisiones y cambios relevantes. No inventar métricas; definir su cálculo.
B. Visor unificado BIM y geoespacial
- Mantener y ampliar el visor JEJ, separando fuentes y superponiendo nube de puntos, modelos BIM, mallas, terreno, ortofotos, imágenes y planos.
- Investigar formatos y conversión según viabilidad: LAS/LAZ, E57, COPC, Potree/octree; IFC, GLB/glTF, OBJ/PLY; GeoTIFF/COG, XYZ/TIN, imágenes y panorámicas. Especificar claramente formatos de ingesta versus formatos de visualización: no asumir que el navegador abrirá todos nativamente.
- Cargas grandes progresivas y LOD, culling, particionado, caché y límites de memoria/GPU; mediciones y picking reproducibles.
- Cámaras fotogramétricas georreferenciadas (posición, orientación, calibración y frustum), fotografías enlazadas y salto entre imagen y escena; vistas guardadas y comparación con nube/modelo. Explorar panoramas/360° como extensión.
- Identificación de componentes IFC o del visor JEJ, capas, filtros por disciplina, selección, aislamiento, cortes/secciones, mediciones y propiedades.
- Superposición de ortofoto sobre terreno y mapa 2D/3D; parámetros explícitos de georreferenciación, calidad y fecha de captura.
- Versiones comparables con elementos añadidos, eliminados o desplazados; incertidumbre y tolerancias de comparación declaradas.
- Incidencias georreferenciadas vinculadas a proyecto, objeto/IFC GUID o identificador estable, coordenadas, versión, cámara, anotación, responsable y evidencia.
C. Planificación y control 4D
- Relacionar tareas de la EDT/WBS y fechas con elementos del modelo mediante identificadores persistentes.
- Línea de tiempo para filtrar/colorear/mostrar fases: existente, planificado, en ejecución, completado, retrasado, demolido/retirado cuando corresponda.
- Animación y comparación de plan versus avance real, con captura de fecha de estado, historial y referencias a fuentes de progreso.
- Definir explícitamente limitaciones de interoperabilidad y granularidad de objetos. 4D básico primero, simulaciones complejas después.
D. Asistente AI integrado, opcional y controlado
- Bot/copiloto lateral por API o proveedor local intercambiable, bajo un adaptador abstracto. Debe apoyar con búsqueda de documentos, resumen de novedades, preguntas sobre metadatos/modelos, propuestas de tareas, análisis de incidencias y elaboración de minutas.
- El bot no modifica modelos, tareas, permisos ni archivos sin acción explícita y confirmación del usuario. Acciones auditadas y reversibles cuando sea posible.
- Responder con referencias verificables a proyecto, versión, elemento y documento; indicar incertidumbre y abstenerse ante falta de información.
- No enviar planos, coordenadas sensibles, nubes, contratos o información de clientes a APIs externas sin autorización y política de datos aprobada. Evaluar instalación local cuando la confidencialidad lo exija.
- Proponer arquitectura de herramientas tipadas, permisos por usuario, límites de costo, registro de uso y defensa frente a prompt injection. El asistente no forma parte del camino crítico del visor.
5. UX/UI que se debe investigar y diseñar
- Diseño sobrio, contemporáneo, claro y profesional, inspirado en aplicaciones modernas de gestión, sin copiar interfaces ni marcas.
- Navegación principal estable: Inicio/Portafolio, Proyectos, Tareas, Visor, Planificación 4D, Documentos, Incidencias, Administración; AI como panel contextual.
- Cada proyecto debe funcionar como un espacio único; cambios entre tareas, objeto 3D y evidencia sin perder contexto.
- Visor con máxima superficie útil, paneles plegables, controles CAD familiares, selector de capas, buscador, propiedades y línea temporal colapsable.
- Atajos, estados de carga, errores recuperables, accesibilidad básica WCAG, contraste, legibilidad, responsive PC/tablet. Evitar recargar la pantalla de widgets.
- Validar pantallas y flujos mediante wireframes y prototipo antes de desarrollar todas las funciones.
6. Investigación del stack: decidir antes de construir
No tratar estas opciones como decisiones tomadas. Verificar licencia exacta, versiones vigentes, capacidades reales, restricciones de edición comunitaria, APIs, mantenimiento y posibilidad de despliegue on-premise:
1. Base libre existente: OpenProject BIM Community (tareas, cronograma, IFC/BCF), Plane y alternativas comparables. Examinar integración por API, SSO, extensibilidad, límites de licencia y dependencia del UI externo.
2. Visor BIM: reutilización de three.js actual, That Open Engine/Components, IFC.js si corresponde, loaders glTF y pipelines IFC. Evaluar estabilidad de GUID/metadata y edición vs solo visualización.
3. Nube de puntos: Potree, loaders apropiados, COPC/LAZ y pipelines PDAL/Entwine/u otros vigentes. Evaluar integración con el motor del visor y casos de alto volumen.
4. Cartografía/ortofoto: OpenLayers, MapLibre GL JS, CesiumJS cuando realmente sea necesario, COG/GeoTIFF y servicios de teselas. No añadir tres motores 3D redundantes por defecto.
5. Aplicación: TypeScript + frontend modular (React/Vite o alternativa ligera justificada), backend Python/FastAPI para reutilizar los scripts existentes o alternativa documentada, PostgreSQL/PostGIS para entidades espaciales y almacenamiento de objetos o disco administrado.
6. Operación: Docker Compose primero; evaluación de SSO/OIDC, reverse proxy TLS, backup, permisos, observabilidad y despliegue en servidor JEJ con funcionamiento LAN/VPN cuando corresponda.
7. AI: integración API desacoplada, proveedores intercambiables, herramienta de búsqueda documental y eventual índice/vector store solo cuando se justifique.
Comparar al menos tres enfoques:
- A. Extender/integrar una plataforma open source de gestión + visor JEJ.
- B. Aplicación JEJ propia con librerías open source especializadas.
- C. Híbrido: backend/servicios de plataforma existente + experiencia JEJ personalizada.
La comparación debe cubrir: funcionalidades, integración BIM/BCF, 4D, nubes de puntos, ortofotos, cámara, UX, privacidad, offline, licencias (incluyendo copyleft y obligaciones de distribución), madurez, costo de hospedaje/API, complejidad, rendimiento y riesgo de dependencia. Una licencia gratuita no significa costo operativo cero.
7. Arquitectura y principios de implementación
- Monolito modular inicialmente, con API clara, servicios separados solo cuando el tamaño y la operación lo justifiquen. Evitar microservicios prematuros.
- Modelo de datos estable: Organization, Client, Project, Discipline, User, Membership, Task, Dependency, Milestone, Document, Model, ModelVersion, Scene, Layer, GeoReference, CameraView, AssetElement, Issue, Annotation, ScheduleLink, ProgressRecord, AuditEvent.
- Mantener claves duraderas entre versiones: GUID IFC donde exista; identificador JEJ estable para otros objetos. Separar identificación de elemento de nombre visible de malla.
- Configuraciones de línea/versión, capas, cámara, origen y planos en datos del servidor, no hardcodeadas.
- Procesos pesados (conversiones, reproyección, generación de LOD, compresión y QA) fuera del hilo de UI; jobs con estado, errores y archivos de origen inmutables.
- API documentada (OpenAPI), esquema de datos/migraciones controladas, pruebas y contratos de formatos.
- Seguridad por defecto: autenticación, autorización del lado servidor, aislamiento por proyecto, auditoría, TLS, secretos fuera de Git, backups y gestión de retención.
- Datos de ingeniería: no alterar geometrías, CRS, unidades o tolerancias sin evidencia y tests. Marcar procedencia, fecha de captura, versión y nivel de validación técnica.
- Sin licencias pagadas obligatorias en MVP salvo autorización expresa. Investigar implicancias de uso comercial e interno.
8. Fases esperadas — ninguna debe saltarse
Fase 0 · Descubrimiento (obligatoria, sin implementar): inventario funcional del README, repositorios y muestras disponibles; necesidades por rol; auditoría de interoperabilidad y restricciones; riesgos; matriz de productos y stack; recomendación comparada.

Fase 1 · Producto y UX: alcance MVP y fuera de alcance; arquitectura de información, flujos, wireframes, modelo de datos y contratos de integración; demostración de navegación y control de tareas.

Fase 2 · Base operativa: autenticación/permisos, proyectos, disciplinas, tareas, responsables, tablero, archivos/versiones y auditoría.

Fase 3 · Visor integrado: portar sin regresiones, gestión de modelos/escenas/capas, nube de puntos, ortofoto/terreno, cámaras/fotografías, incidencias y anotaciones vinculadas.

Fase 4 · 4D mínimo: calendario, EDT/WBS, asociación objeto-tarea, línea de tiempo, estados y comparación plan-real.

Fase 5 · Copiloto AI y escalado: lectura contextual con permisos, consultas y sugerencias, acciones confirmadas, indexación cuando corresponda; medición de rendimiento, calidad, seguridad y escalabilidad.

Se puede entregar un prototipo técnico de riesgo (por ejemplo unificar GLB + nube + ortofoto + cámaras) antes de completar una fase, siempre con objetivo, pruebas y decisión explícita; no confundir prototipo con funcionalidad lista para producción.
9. Entregables obligatorios de la fase de planificación
Producir para revisión antes de implementar:
1. Diagnóstico del visor actual: fortalezas, incompatibilidades, componentes reutilizables y brechas, citando visor_3D_README.md.
2. Investigación documentada de alternativas libres y stack con enlaces oficiales, fechas, licencias y restricciones comprobadas; separar hecho, hipótesis y recomendación.
3. Matriz comparativa ponderada de enfoques A/B/C y una recomendación justificada con costos aproximados y riesgos.
4. Arquitectura propuesta y diagrama de componentes/flujo de archivos, incluyendo backend, storage, procesado de nube y AI.
5. Modelo de datos preliminar, criterios de georreferenciación, contrato de publicación de modelos, versiones y tareas 4D.
6. Mapa UX: navegación, pantalla principal, ficha de proyecto, tablero, visor integrado y vista 4D.
7. MVP acotado, backlog por prioridad (P0/P1/P2), dependencias, hitos y criterios verificables de aceptación.
8. Prueba técnica mínima recomendada para demostrar que el stack realmente puede superponer GLB + nube de puntos + ortofoto + cámaras sin romper coordenadas.
9. Riesgos de seguridad, propiedad intelectual/licencias, rendimiento, compatibilidad Windows/Linux y modo offline/terreno.
10. Decisiones pendientes del usuario formuladas como opciones con recomendación, sin bloquear la investigación por preguntas secundarias.
10. Definición de terminado (para cualquier funcionalidad futura)
Una tarea solo está terminada si:
- Cumple los criterios de aceptación y permisos definidos.
- Incluye pruebas de los flujos críticos y no degrada funciones del visor anterior.
- Mantiene trazabilidad de usuario, objeto, fecha, versión y proyecto según corresponda.
- Tiene manejo de errores y estados de carga, funciona con datos realistas y no depende de mocks ocultos.
- Incluye documentación de configuración, despliegue y recuperación.
- Se ha revisado el efecto sobre coordenadas, unidades, precisión y formatos cuando aplica.
- El ejecutor confirma Sonnet 5.5, identifica archivos alterados y resume pruebas y límites conocidos.
11. Forma de responder y disciplina de trabajo
- Priorizar soluciones mantenibles, pequeñas y medibles. Evitar sobreingeniería, software innecesario y promesas de automatización total.
- Diferenciar requisitos confirmados de propuestas. No inventar archivos, resultados de benchmark ni integraciones verificadas.
- Antes de cada fase: resumir objetivo, alcance, alternativa seleccionada, puntos a validar, pruebas y entregables.
- Investigar fuentes actuales y documentación oficial. No basar la decisión solo en README comerciales o repositorios sin mantenimiento.
- Si no se ha proporcionado código fuente, no afirmar que la migración está validada; pedirlo solo cuando sea indispensable para ejecutar la siguiente etapa.
- Registrar decisiones técnicas relevantes como ADR y cambios de contratos de datos. Usar commits pequeños, revisables y reversibles cuando comience la implementación.
- El primer trabajo tras leer este archivo es investigar y planificar, no generar la aplicación completa.
12. Referencia documental
- visor_3D_README.md: estado del visor 3D, pipeline, formatos, navegación, metadatos, coordenadas, funcionalidades y hoja de migración.
- Láminas JEJ aportadas: “Problemática de la Falta de Certeza” y “Gemelo Digital como punto de partida de la Ingeniería”; adoptar sus conceptos con rigor y corregir numeración de la cuarta certeza a 4.
- Documentación oficial actual de Claude Code para selección de modelos, Plan Mode y ajustes de esfuerzo. Verificar la versión efectiva en cada sesión.
