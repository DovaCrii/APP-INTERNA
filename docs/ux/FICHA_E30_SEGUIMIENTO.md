> APROBADA por el usuario el 2026-12-22: S1 = A (Seguimiento después del corte 2), S2 = A (solo uso interno primero), S3 = A (historia, comparación, actividad y aviso por versión), S4 = A (sin código de That Open). Donde el texto diga «propongo», léase aprobado. Autor: Opus 5.6.

claude-opus-5-6

# That Open y APP-INTERNA: qué conviene tomar (22-12-2026)

## En simple

- **Su app ya calcula el seguimiento, pero no lo muestra.** Incidencias, bandeja, avance y cortes existen en el servidor [H]. No hay ninguna pantalla que los use [H].
- **Lo que más conviene es construir esas pantallas**, no sumar una biblioteca. Usted ya aprobó ese diseño el 14-12.
- **De That Open copiaría tres ideas:** la historia de cada elemento, la comparación entre dos momentos y la revisión automática al publicar una versión.
- **No instalaría su código ahora.** No encontré nada de cronograma ni avance en lo que revisé, y duplicaría cosas que el visor ya hace.
- **La plataforma no sirve para trabajo on-premise.** Guarda los datos en Alemania y sus términos no contemplan instalarla en servidor propio.
- **Sobre el estilo:** solo pude leer texto. No vi colores ni disposición del sitio, así que no afirmo cómo se ve.

No descargué, cloné ni ejecuté nada. Tampoco rendericé la maqueta.

---

## 1. Qué ofrece hoy

### Plataforma (de pago, en la nube)

| Parte | Qué hace | Fuente |
|---|---|---|
| **Hub** | Archivos, versiones, permisos y aprobaciones | [Hub](https://thatopen.com/platform/hub/) |
| **Coordinator** | Interferencias, revisiones e incidencias sobre el modelo | [Coordinator](https://thatopen.com/platform/coordinator/) |
| **Designer y Drafter** | Modelado y láminas en el navegador | [Drafter](https://thatopen.com/platform/drafter/) |
| **Flow** | Sincroniza Revit y Rhino; cada cambio queda como versión | [Flow](https://thatopen.com/platform/flow/) |
| **Automations** | Al llegar una versión ejecuta revisiones. Es el único disparador hoy | [Automations](https://thatopen.com/platform/automations/) |

- **Precio:** 1 crédito = 1 USD. El plan Pro parte en 100 USD y cobra por uso, sin licencias por persona ([precios](https://thatopen.com/pricing/)).
- **Datos:** AWS y MongoDB Atlas en Fráncfort ([infraestructura](https://thatopen.com/legal/infrastructure/)).
- **Avance de obra:** no encontré cronograma, curva ni avance físico en lo revisado.

### Repositorios de GitHub

La organización tiene 16 repositorios públicos ([lista](https://github.com/orgs/ThatOpen/repositories)). Leí el archivo de licencia de los cinco marcados con ✓.

| Repositorio | Qué hace | Licencia | Último cambio | Compatibilidad | Decisión |
|---|---|---|---|---|---|
| **engine_components** (3.6.1; front 3.6.2) | Cámara, cortes, vistas, BCF, IDS, planos y mediciones | MIT ✓ | 21-12-2026 | three ≥ 0.182: sirve con 0.187. Trae `three-mesh-bvh` 0.9.9; usamos 0.10.0 | **Imitar**; adaptar partes puntuales |
| **engine_fragment** (3.6.2) | Formato binario y visor para modelos BIM grandes | MIT ✓ | 08-12-2026 | three ≥ 0.182 y web-ifc | **Esperar** a tener IFC grandes |
| **engine_web-ifc** (0.0.81) | Lee y escribe IFC | MPL-2.0 ✓ | 21-12-2026 | Sin dependencia de three en ejecución | **Candidato** para IFC, sin modificarlo |
| **engine_ui-components** (3.4.36) | Botones, tablas y paneles | MIT ✓ | 10-12-2026 | Agrega Lit y Chart.js | **No adoptar** |
| **platform_services** | Cliente y consola de la plataforma | **Sin archivo de licencia visible** | 22-12-2026 | Depende de su nube | **No usar ni copiar** |
| **platform-plugins** | Instaladores para Revit y Rhino | Sin licencia indicada | 22-12-2026 | Plataforma | No aplica |
| **engine_templates** | Plantilla con Vite y TypeScript | No vi archivo | 08-12-2026 | Usa el motor | No copiar |
| **engine_clay** | Modelado BIM liviano | MIT ✓ | 09-10-2024 | Sin actividad reciente | Descartar |
| web-ifc-three, web-ifc-viewer | Generación anterior | MIT (etiqueta) | 2024 y 2023 | Reemplazados [E] | Descartar |
| engine_docs, engine_past-docs | Documentación archivada | — | 14-12-2026 | — | Solo consulta |
| info y tres repositorios de cursos | Material antiguo | Una MIT; el resto sin indicar | 2022 a 2024 | — | Descartar |

**Atención:** los textos MIT que leí no traen titular de derechos. Si se porta algo, hay que registrar repositorio, commit y texto MIT en `docs/PROCEDENCIA.md` (ADR 0010).

### Código real frente a nuestro visor

| Función | That Open | APP-INTERNA | Qué hacer |
|---|---|---|---|
| **Cortes** | Planos sueltos; el [Clipper](https://github.com/ThatOpen/engine_components/blob/main/packages/core/src/core/Clipper/index.ts) no trae caja | Caja de sección en E/N/EL (`corte/caja.ts`) | Mantener la nuestra |
| **Mediciones** | Largo, área, volumen y ángulo | Distancias múltiples (`medir/`) | Imitar área y ángulo más adelante |
| **Comparar versiones** | Historial y colores por cambio | Comparación C1 con símbolo y texto (`comparar/c1.ts`) | Mantener la nuestra |
| **Vistas guardadas** | Cámara, selección, visibilidad y cortes | Vistas del usuario; la incidencia guarda punto y cámara | **Imitar:** sumar visibilidad y cortes |
| **BCF** | [Lee y escribe 2.1 y 3.0](https://github.com/ThatOpen/engine_components/blob/main/packages/core/src/openbim/BCFTopics/index.ts) | No existe | **Imitar en el servidor** cuando haya con quién intercambiar |
| **Planos 2D** | Proyecta aristas, pero exige Fragments | Plano rápido en el servidor | No adoptar |
| **Nubes** | Potree 2.0, con ancla en float64 | No hay cargador; se previó COPC | Dejarlo como alternativa del spike de nubes |
| **Tiempo y avance** | No encontré componente | Cálculo completo en el servidor | **Aquí vamos adelante** |

**Frente a la ruta de E29:** no encontré un cargador de 3D Tiles en su código. E29 sigue igual con `3d-tiles-renderer`. Su cargador de nubes también resta un origen en float64, igual que nuestro ADR 0004.

**Qué actualiza del plan inicial (§7):**
- La exigencia de three ≥ 0.182 ya está cumplida.
- La plataforma sigue descartada como dependencia.
- Fragments pasa de «adoptar» a «esperar un IFC real que lo justifique».

---

## 2. Ideas para la app

| # | Idea | Qué tiene hoy la app | Qué gana usted | Cómo hacerlo | Esfuerzo | Riesgo |
|---|---|---|---|---|---|---|
| **1** | **Pantallas de Seguimiento** | API completa (`server/seguimiento/api.py`); cero pantallas | Ver y mover incidencias; saber si va atrasado | Django y htmx, según la ficha aprobada | Alto | Medio: permisos del Mandante |
| **2** | **Comparar dos cortes** | Cada corte guarda el estado de cada tramo (`avance.py:427`) | «Qué cambió desde el viernes» | Resta entre dos resultados guardados | Bajo | Bajo |
| **3** | **[Historia de un elemento](https://docs.thatopen.com/platform/apps/coordinator/element-story)** | Los datos existen, pero en tablas separadas | Todo lo ocurrido con un tramo, en una lista | Consulta de solo lectura | Medio | Bajo |
| **4** | **[Actividad del proyecto](https://docs.thatopen.com/platform/workspaces/activity-log)** | Historiales inmutables y auditoría | Línea de tiempo por día y tipo | Misma consulta que la idea 3 | Bajo, tras la 3 | Medio: no mostrar datos internos |
| **5** | **Revisión al publicar una versión** | `ancla_obsoleta()` solo se ve al abrir cada incidencia | Aviso de qué incidencias revisar tras un cambio | Primero, calcular al leer la bandeja | Bajo | Medio: costo con muchas incidencias |
| **6** | **[Incidencia desde una vista filtrada](https://docs.thatopen.com/platform/apps/coordinator/issues-and-lenses)** | Guarda punto y cámara, no los filtros | Abrirla y ver lo mismo que vio el autor | Ampliar `issue/1` ⚠ requiere aprobación | Medio | Depende del visor integrado |
| **7** | **Exportar BCF** | `ToolElementRef` ya admite el GlobalId de IFC | Enviar incidencias a otros programas | ZIP desde Python | Medio | Solo sirve con elementos que tengan GlobalId |
| **8** | **Foto o acta como respaldo** | No existe; «evidencia» es la verificación de un Revisor | Respaldo real del avance | Modelo y almacén nuevos ⚠ | Alto | Requiere datos nuevos |

### Estilo

El [documento de diseño](https://github.com/ThatOpen/engine_ui-components/blob/main/DESIGN.md) de su biblioteca describe una interfaz oscura, compacta, con capas de gris y un acento morado. Eso es la biblioteca; no confirmé que el sitio que le gustó sea igual.

| Rasgo | ¿Tomarlo? |
|---|---|
| Profundidad por tonos | **Ya está en D2** |
| Interfaz compacta | **Sí**, con las medidas de D2 |
| Un panel que sigue la selección | **Sí**; está en la maqueta |
| Cambios de vista breves | **Sí**, bajo 0,2 s |
| Morado y lima, otras fuentes | **No**: es su marca y rompe D2 |
| Texto de 7 a 11 px | **No**: es menos legible que D2 |

---

## 3. Recomendación: tres para el próximo ciclo

1. **Seguimiento en pantalla** (idea 1).
2. **Comparar cortes, historia y actividad** (ideas 2 a 4, una sola consulta).
3. **Revisión al publicar una versión** (idea 5).

**Orden propuesto**
1. **E27:** diagnosticar la falla abierta de `e2e-visor` y cerrarlo.
2. **E28:** terminar el sistema visual D2.
3. **Corte 2:** ingreso e inicio, porque aporta las rutas y los permisos comunes.
4. **E30: Seguimiento.** ⚠ Estaba en el corte 8; propongo adelantarlo.
5. **Corte 3** y siguientes.

**En paralelo:** el spike de E29, que está aislado, y las consultas de E30 (T1 y T2), que no tocan pantallas.

---

## 4. Maqueta

Guárdela en `docs\ux\`, junto a `fuentes\`. La franja superior y la nota final son solo de revisión.

- **Datos:** el cronograma y las longitudes salen de los fixtures. Las incidencias 2 a 5 y sus fechas son ficticias.
- **Vista previa al 22-12:** la recalculé con la fórmula del servidor [E]. Los cortes 11-12 y 18-12 coinciden con el resultado de referencia del repo.
- **Simplificado:** no incluye el tablero, el formulario «Nueva incidencia» ni el botón «Plegar», que siguen aprobados.

(La maqueta está en el archivo .html adjunto.)

---

## 5. Ficha — Encargo 30: Seguimiento en pantalla

*(Opus 5.6 · 2026-12-22 · rama `encargo-30-seguimiento-ui`; número 30 libre [S])*

**1. Objetivo.** Construir la ficha aprobada `FICHA_SEGUIMIENTO_BLOQUE_B.md` con apariencia D2, más comparación de cortes, historia, actividad y aviso por versión nueva.
**Fuera:** That Open, BCF, visor, fotos, importar CSV y declarar avance desde pantalla.

**2. Hechos**
- [H] La ficha del Bloque B está aprobada (14-12), pero la encontré solo en la rama `docs-fichas-piloto-lan`, no en `main`.
- [H] Supone rutas en `server/portal/`, que no existe en `e28`. Por eso depende del corte 2.
- [H] `CorteAvance.resultado` guarda el estado por tramo, salvo en tareas NO_EVALUADO, donde la lista viene vacía (`avance.py:490-499`).
- [H] `vista_previa()` no guarda nada (`cronograma.py:279`).
- NV: rendimiento con muchos elementos.

**3. Decisiones:** S1 a S3, en la sección 6.

**4. Tareas**

| T | Archivos | Depende de | Criterio y control negativo | Comando |
|---|---|---|---|---|
| **T0** Documentos | `docs/ux/FICHA_SEGUIMIENTO_BLOQUE_B.md`, `docs/ux/FICHA_E30_SEGUIMIENTO.md`, `docs/ux/maqueta_seguimiento_2026-12-22.html` | S1 | Sin rutas locales del equipo | `rg -n "[A-Z]:[\\/]" docs/ux/FICHA_E30_SEGUIMIENTO.md` sin resultados |
| **T1** Consultas | Nuevo `server/seguimiento/consultas.py`; `api.py` lo usa | E27 fusionado | La API responde igual. **Negativo:** sin el filtro del Mandante, falla la prueba | `pixi run python -m pytest server/tests -q -k seguimiento` |
| **T2** Historia y comparación | Nuevos `server/seguimiento/historia.py` y `server/tests/django/test_seg_historia.py` | T1 | Igual número de consultas SQL con 1 y 50 eventos. **Negativos:** tramo de otro proyecto no aparece; tarea NO_EVALUADO se lee «no comparable», nunca «sin cambio»; una anulación se muestra | `pixi run python -m pytest server/tests/django/test_seg_historia.py -q` |
| **T3** Incidencias y bandeja | T2 a T5 de la ficha del Bloque B | E28, corte 2, S2 | Los de esa ficha. **Negativo:** quien resolvió no puede cerrar | `pixi run python -m pytest server/tests -q -k seg_ui` |
| **T4** Avance | T6 del Bloque B, más comparación y tramos | T2, T3 | Lecturas iguales a `progress-cut/1`, sin recalcular. **Negativo:** verificar después no cambia un corte emitido | `pixi run python -m pytest server/tests/django/test_seg_ui_avance.py -q` |
| **T5** Actividad e historia | `server/seguimiento/{urls,vistas}.py`, `templates/seguimiento/{actividad,_historia}.html`, nuevo `test_seg_ui_actividad.py` | T2, T4 | Muestra la fecha del hecho y, si difiere, la de registro. **Negativo:** Mandante 404 y Administrador 403 | `pixi run python -m pytest server/tests/django/test_seg_ui_actividad.py -q` |
| **T6** Aviso por versión | `consultas.py`, `_bandeja.html`, nuevo `test_seg_ancla.py` | T3 | Una comparación C1 por par de versiones, no por incidencia. **Negativos:** sin tolerancia declarada se lee «no evaluado»; nunca cambia el estado | `pixi run python -m pytest server/tests/django/test_seg_ancla.py -q` |
| **T7** Recorrido y permisos | T7 a T9 del Bloque B; `web-viewer/e2e-gestion/seguimiento.spec.ts` | T3 a T6 | Sin desborde a 360, 1024 y 1280; axe sin violaciones en ambos temas; matriz de roles completa | `pixi run e2e-gestion` |

**5. Coordenadas.** Sin efecto en coordenadas, unidades ni precisión almacenadas. Si se muestra el punto de una incidencia, se agrega la línea de marco (ADR 0046 §4). Lo cubre `avance_esperado_fx.json`, sin cambios.

**6. Contratos.** Ninguno. `git diff main -- contracts server/jej_kernel web-viewer/src/geo-core` debe quedar vacío.

**7. Riesgos: volver a Opus si**
- La historia exige una consulta SQL por elemento.
- Una línea real tiene demasiados tramos para el esquema.
- El corte 2 cambia las rutas previstas.

**8. Verificación.** `/verificar-cambios`, `reviewer` y capturas para revisión de Opus.

**9. Cierre.** `docs/INFORME_ENCARGO30.md` y `knowledge/ESTADO.md`. No afirmar avance comprobado en terreno, compatibilidad BCF ni «sin regresiones».

---

## 6. Decisiones para usted

| # | Decisión | Opciones | Recomendación |
|---|---|---|---|
| **S1** | ¿Cuándo hacer Seguimiento? | A: después del corte 2 · B: dejarlo en el corte 8 | **A**. ⚠ Cambia el orden aprobado |
| **S2** | ¿El Mandante lo ve en la primera entrega? | A: solo uso interno primero · B: también las incidencias compartidas | **A**. ⚠ Posterga algo aprobado. El ADR 0040 §5 hoy no le da esta sección; B exige enmendarlo |
| **S3** | ¿Sumar historia, comparación, actividad y aviso por versión? | A: sí · B: solo la ficha del 14-12 | **A**; usa datos que ya existen |
| **S4** | ¿Usar código de That Open ahora? | A: no, solo ideas · B: probarlo en un spike | **A**; reabrir cuando llegue un IFC grande |

**Un pedido:** envíe dos o tres capturas de lo que le gustó del sitio. Así puedo comparar con D2 sin adivinar.

---

**Archivos clave**
- `server\seguimiento\api.py`
- `server\jej_kernel\avance.py`
- `docs\ux\FICHA_SEGUIMIENTO_BLOQUE_B.md`
- `docs\adr\0040-entrada-y-navegacion.md`
- `docs\INFORME_ENCARGO27.md`

**Otras fuentes, consultadas el 22-12-2026**
- Producto: [Plataforma](https://thatopen.com/platform/), [términos](https://thatopen.com/legal/terms/), [historial de modelos](https://docs.thatopen.com/platform/apps/hub/history/model-timeline)
- Código: [versiones de Components](https://github.com/ThatOpen/engine_components/releases), [paquete npm](https://registry.npmjs.org/@thatopen/components/latest), [Fragments](https://github.com/ThatOpen/engine_fragment), [web-ifc](https://github.com/ThatOpen/engine_web-ifc), [platform_services](https://github.com/ThatOpen/platform_services)
- Prensa: [AEC Magazine](https://aecmag.com/software/that-open-company-raises-the-stakes/)

**Límite de la lectura:** las páginas y el código me llegaron resumidos por una herramienta. El árbol de `engine_components` lo leí casi completo, no entero. Antes de portar cualquier archivo hay que revisar el original.
