# Glosario de la interfaz del visor (v3)

Fuente única de los nombres que ve el usuario. Cada etiqueta de la cinta, pestaña, panel y estado debe figurar aquí con ese texto exacto; los sinónimos de la columna «No usar» no deben aparecer como etiqueta. Lo comprueba `web-viewer/test/glosario.test.ts` (si cambias una etiqueta, cambia esta tabla en el mismo commit).

Convenciones: español de Chile; sustantivo para paneles, infinitivo o sustantivo de acción para comandos; sin signos de exclamación; «sin dato» siempre en minúscula y literal; números con coma decimal y separador de miles solo desde 1.000 (`formatoEsCL`); copia técnica con punto decimal. Un término tiene una sola fila; solo se repite si nombra cosas distintas (Corte, EPSG declarado y En curso).

## Pestañas de la cinta

| Término | Qué es | No usar |
|---|---|---|
| Vista | Encuadre, proyección, presentación y ayuda. En el visor y en «Archivos 3D»: pestaña de color y tamaño de punto (nube) | Cámara, Ver, Apariencia |
| Modelo | Apertura de paneles del modelo y vistas guardadas. En el visor y en «Archivos 3D»: tipo de archivo: modelo IFC («Modelo IFC») | Datos |
| Corte | Caja de sección | Sección, Cortar |
| Medir | Mediciones entre puntos. En el visor y en «Archivos 3D»: distancia entre dos puntos reales (tecla M); no se guarda | Regla |
| Boceto | Trazado 3D de rutas y notas | Dibujo, Croquis |
| Comparar | Comparación entre dos versiones de diseño | Diff, Diferencias |
| Resultados | Resultados de cálculo (sin motor, vacío con motivo) | Salidas |

## Paneles (docks)

| Término | Qué es | No usar |
|---|---|---|
| Árbol | Jerarquía de elementos del modelo | Estructura, Jerarquía |
| Capas | Capas, visibilidad e «Ignorar fondo en snap» | Niveles, Layers |
| Vistas | Vistas guardadas y versiones. En el visor y en «Archivos 3D»: grupo de vistas fijas en pantallas angostas | Escenas |
| Propiedades | Atributos del elemento seleccionado | Atributos, Info |
| Medición | Lista y detalle de mediciones | Medidas |
| Corte | Caja de sección: seis valores E/N/EL (m), aplicar, ajustar a selección y restablecer | Sección |
| Tabla | Tabla de elementos con filtro y orden | Lista, Grilla |
| Leyenda | Coloreo por atributo y comparación | Colores |
| Mensajes | Registro de la sesión (errores, advertencias, información); la pestaña lleva «(n)» = errores y advertencias sin leer | Log, Consola, Notificaciones |

## Comandos

| Término | Qué hace |
|---|---|
| Zoom extensión | Encuadra el modelo completo |
| Enfocar selección | Encuadra la selección actual |
| Planta | Vista en planta |
| Frontal | Vista frontal |
| Lateral | Vista lateral |
| Isométrica SO | Vista isométrica suroeste |
| Perspectiva/Paralela | Alterna la proyección |
| Rayos X | Modelo translúcido |
| Presentación | Oculta paneles y herramientas |
| Modo lienzo | Oculta los paneles laterales |
| Ayuda | Atajos y controles |
| Restablecer diseño | Vuelve a los tamaños y paneles por defecto |
| Guardar vista | Guarda la cámara actual |
| Caja de sección | Activa o apaga el corte por caja |
| Ajustar a selección | Ajusta la caja a la pieza seleccionada |
| Restablecer | Apaga el corte y vuelve a la caja del modelo |
| Editar caja | Lleva a los seis valores de la caja |
| Copiar mediciones | Copia en formato técnico |
| Borrar todas | Borra todas las mediciones de la sesión |
| Ruta | Herramienta de ruta |
| Nota | Herramienta de nota |
| Plano A | Plano de trabajo automático |
| Plano H | Plano de trabajo horizontal |
| Plano V | Plano de trabajo vertical |
| Snap | Modo de snap (Auto, Eje, Superficie) |
| Eje E | Restringe el trazo al eje E |
| Eje N | Restringe el trazo al eje N |
| Eje Z | Restringe el trazo al eje Z |
| Orto | Restringe a ángulos rectos |
| Perpendicular | Restringe a la perpendicular del tramo anterior |
| Entrada numérica | Foco en la entrada numérica |
| Deshacer punto | Quita el último punto de la ruta activa |
| Cerrar ruta | Termina la ruta activa |
| Exportar boceto | Descarga el boceto como JSON |
| Limpiar boceto | Borra los elementos del boceto |
| Comparar A/B | Activa la comparación entre dos versiones |
| Ver lado A | Carga la versión del lado A |
| Ver lado B | Carga la versión del lado B |
| Panel izquierdo | Muestra u oculta el dock izquierdo |
| Panel inferior | Muestra u oculta el dock inferior |
| Panel derecho | Muestra u oculta el dock derecho |
| Cancelar | Cancela la acción en curso |

## Estados y datos

| Término | Uso | No usar |
|---|---|---|
| Error | Fallo que impide la acción | Fallo, Problema |
| Advertencia | Condición a revisar (por ejemplo, georreferencia NO validada) | Alerta, Warning |
| Correcto | Acción o dato verificado | OK, Éxito |
| Información | Dato neutro. En el visor y en «Archivos 3D»: original, SHA-256, precisión y «Qué no demuestra» | Info, Acerca de |
| FIXTURE | Valor sintético sin fuente de ingeniería | Demo, Ejemplo, Mock |
| sin dato | Atributo ausente; siempre literal y en minúscula | N/A, vacío, —, null |
| No aplica | La comparación o el atributo no corresponde a ese elemento (no es un dato faltante); siempre literal | N/A, no corresponde |

## Gestión y Topografía

Nombres que ve la persona en las pantallas de gestión (Django; ADR 0035). Los textos de procedencia salen de `server/topografia/textos.py` y del kernel (`georref_estado.FRASE_NO_VALIDADA`); las etiquetas de interfaz, de `server/topografia/presentacion.py`. Las palabras de estado son las de «Estados y datos» (ícono y palabra siempre). **Franja achurada = no verificado**: FIXTURE y todo estado de georreferencia distinto de `EPSG_VALIDADO`; nunca se usa para otra cosa.

### Estados de georreferencia

| Término | Uso | No usar |
|---|---|---|
| Georreferencia NO validada | Frase de la advertencia en todo estado distinto de `EPSG_VALIDADO` (literal del kernel) | Georreferencia pendiente, Sin validar |
| Sin declarar | `PENDIENTE_DECLARAR` | Pendiente de declarar, Desconocido |
| Sin georreferencia | `SIN_GEOREFERENCIA` (caso B) | Sin CRS |
| Local declarado | `LOCAL_DECLARADO` (caso C) | Sistema propio |
| Vinculado | `VINCULADO` (B o C con vínculo confirmado) | Enlazado |
| EPSG declarado | `EPSG_DECLARADO` (caso A, por verificar) | EPSG confirmado |
| Georreferencia validada | `EPSG_VALIDADO`: una persona distinta de quien declaró registró la comprobación | Georreferencia certificada, Certificada, Aprobada |

### Estado de un derivado

| Término | Uso | No usar |
|---|---|---|
| Pendiente | Derivado solicitado y aún no iniciado | En espera |
| En curso | Derivado en ejecución (sin animación infinita) | Cargando |
| Terminado | Derivado finalizado | Completado |
| Falló | Derivado con error; el detalle siempre se muestra | Fallido, Crasheó |

### Cajetín y secciones del detalle del levantamiento

| Término | Uso | No usar |
|---|---|---|
| Tipo | Formato del archivo | Extensión |
| SHA-256 | Huella del archivo; truncada 8…6 y completa en el documento | Hash, Checksum |
| Marco vigente | Última versión del marco de georreferencia | Marco actual |
| Procedencia | FIXTURE o sin marca FIXTURE | Origen del dato |
| EPSG declarado | Código escrito por una persona; la plataforma no lo valida | EPSG real |
| Datum vertical | Cota declarada | Cota base |
| Unidad | Unidad lineal declarada (m o mm) | Escala |
| Declaró | Persona que declaró la georreferencia | Autor |
| Declarado el | Fecha y hora de la declaración de la georreferencia (hora de Chile); etiqueta del cajetín | Creado |
| Registrado | Fecha y hora en que se registró una versión del marco (columna del historial; hora de Chile) | Creado |
| Resumen | Sección: etapas y avisos | — |
| Control | Sección: puntos de control | Verificación |
| Derivados | Sección: productos de procesamiento, con filtro por estado | Salidas |
| Ficha técnica | Retirada del detalle del levantamiento en T9 (duplicaba el cajetín); el término se conserva por compatibilidad | Metadatos |
| Puntos de control | Tabla de puntos con coordenadas E, N, EL en m y residuos en mm y su plano en Inicio | Puntos de referencia, Mapa |
| Historial del marco | Versiones del marco, la vigente primero | Bitácora |
| Qué no demuestra | Límites de lo que muestra la pantalla | Descargo |
| Abrir en el visor | Acción hacia el visor; deshabilitada con el motivo a la vista | Visualizar |
| Copiar | Copia en formato técnico (punto decimal, sin miles) | Exportar al portapapeles |

### Columnas, etapas y controles de las pantallas de gestión

| Término | Uso | No usar |
|---|---|---|
| Certezas del levantamiento | Título (oculto a la vista) del cajetín | Resumen de certezas |
| Etapa | Columna del resumen: paso del flujo del levantamiento | Fase |
| Siguiente paso | Columna del resumen: enlace a la sección que corresponde | Acción sugerida |
| Si la tabla no cabe, deslícela hacia el lado. | Aviso sobre las tablas de Topografía en pantallas angostas | Haga scroll |
| Subida | Etapa: registro del archivo | Carga del archivo |
| Cabecera leída | Etapa: indica si hay cabecera registrada; su contenido no se muestra antes de declarar | Cabecera detectada |
| Subido por | Persona que registró el levantamiento | Cargado por |
| Caso | Caso de georreferencia: A, B o C | Escenario |
| EPSG horizontal | Código declarado por una persona; la plataforma no lo valida | CRS verificado |
| Sistema local | Nombre del sistema local declarado (caso C) | Sistema propio |
| Documento | Documento de respaldo de la declaración | Respaldo |
| Validó | Persona que registró la validación, distinta de quien declaró | Aprobó |
| Versión | Número de versión del marco. En el visor y en «Archivos 3D»: número de la publicación que se está viendo | Revisión |
| Estado | Columna con ícono y palabra | Situación |
| ID | Identificador del punto de control | Código |
| Uso | Ajuste o Comprobación | Rol del punto |
| E (m) | Este proyectado, en metros | Coordenada X |
| N (m) | Norte proyectado, en metros | Coordenada Y |
| EL (m) | Elevación, en metros | Cota Z |
| dE (mm) | Residuo en E, en milímetros | Error E |
| dN (mm) | Residuo en N, en milímetros | Error N |
| dH (mm) | Residuo vertical, en milímetros | Error H |
| Residuo 2D (mm) | Residuo horizontal, en milímetros | Error 2D |
| RMS de ajuste 2D | Raíz del error cuadrático medio horizontal de los puntos de ajuste, en milímetros | Error medio 2D |
| RMS de ajuste H | Raíz del error cuadrático medio vertical de los puntos de ajuste, en milímetros | Error medio H |
| Comprobación independiente, máx. 2D | Mayor residuo horizontal entre los puntos de comprobación, en milímetros | Peor caso |
| Comprobación independiente, máx. vertical | Mayor residuo vertical entre los puntos de comprobación, en milímetros | Peor caso vertical |
| Tolerancia 2D | Tolerancia horizontal declarada, con su fuente | Límite 2D |
| Tolerancia vertical | Tolerancia vertical declarada, con su fuente | Límite vertical |
| Tolerancia | Tolerancia de la comprobación declarada, con su fuente | Límite |
| Resultado | Comparación del punto de comprobación con la tolerancia declarada | Veredicto |
| SHA de salida | Huella del archivo generado por un derivado | Hash de salida |
| Actualizado | Fecha y hora de la última actualización (hora de Chile) | Modificado |
| Filtrar | Aplica los filtros, GET, sin JavaScript | Buscar |
| Tema | Alterna automático, claro y oscuro (clave `jej.tema`, como el visor) | Modo |
| Densidad | Alterna compacta y cómoda (clave `jej.densidad`, como el visor) | Tamaño |
| Ir al contenido | Enlace para saltar la cabecera | Saltar |

### Barra lateral

| Término | Uso | No usar |
|---|---|---|
| Navegación | Nombre accesible de la barra lateral | Sidebar |
| Cerrar sesión | Termina la sesión (menú de usuario) | Salir, Desconectar |
| Cambiar contraseña | Pantalla de la propia contraseña (menú de usuario) | Cambiar clave, Password |
| Segundo factor | Código de 6 dígitos de la aplicación de autenticación (menú de usuario) | 2FA, Token |
| Entorno de prueba | Aviso de que la instalación usa datos sintéticos | Demo |
| Proyectos | Bloque de Inicio con los proyectos de la persona | Mis proyectos |
| Nombre | Columna: nombre del proyecto o del levantamiento | Título |
| Levantamientos registrados recientemente | Bloque de Inicio con los últimos levantamientos | Accesos recientes |
| Último levantamiento | Bloque de Inicio con las etapas del levantamiento más nuevo | Destacado |
| Ver levantamiento | Enlace al detalle | Abrir ficha |
| Ver tabla de control | Enlace a la pestaña Control | — |
| Secciones del proyecto | Bloque del Resumen con las secciones disponibles y nombre accesible de la lista | Módulos |
| Inicio | Página de entrada tras ingresar: proyectos y levantamientos a los que se tiene acceso | Portada, Dashboard |
| Proyecto | Rótulo del bloque con nombre, código y rol | Faena |
| Su rol | Antecede al rol de la persona en el proyecto | Su perfil |
| Modo lectura | Antecede a «Mandante» | Solo lectura |
| Levantamientos | Rótulo de la lista, agrupada por georreferencia validada o no validada, con su total | Escaneos |
| Archivado | Marca de un levantamiento retirado con motivo | Borrado |
| Ver todos | Enlace a la lista completa, con su total | Mostrar más |
| Menú | Botón de la cabecera que abre la barra bajo 60rem | Hamburguesa |
| Cerrar menú | Botón que cierra el panel | Ocultar panel lateral |
| Plegar | Reduce la barra a íconos con rótulo | Colapsar |
| Desplegar | Devuelve la barra a su ancho completo | Expandir |
| Archivos 3D | Sección del proyecto: nubes y modelos publicados, ordenados en carpetas (encargo 42) | — |

### Seguimiento (encargo 30)

Los textos de estado, tipo, prioridad e historial salen de `server/seguimiento/presentacion.py`.

| Término | Uso | No usar |
|---|---|---|
| Seguimiento | Sección del proyecto: avance, incidencias, bandeja y actividad | Control de obra |
| Avance | Vista con lecturas, tramos, curva y tareas | Progreso |
| Incidencias | Lista de incidencias del proyecto | Tickets, Issues |
| Incidencia | Hecho que alguien debe atender, asociado a un elemento | Ticket |
| Bandeja | Lo que espera a la persona, por tramos de fecha | Pendientes |
| Actividad | Hechos registrados, por día | Bitácora |
| Detalle | Panel con la incidencia elegida | Ficha |
| Nueva incidencia | Abre el formulario de creación | Nuevo ticket |
| Crear incidencia | Envía el formulario | Guardar |
| Por verificar | Tramo de la bandeja: resueltas que la persona puede verificar | En revisión |
| Vencidas | Tramo de la bandeja: fecha pasada | Atrasadas |
| Vence hoy | Tramo de la bandeja | Hoy |
| Próximos 7 días | Tramo de la bandeja: de 1 a 7 días | Esta semana |
| Más adelante | Tramo de la bandeja: más de 7 días | Futuras |
| Sin fecha | Tramo de la bandeja: sin vencimiento | Sin plazo |
| Lecturas | Cifras globales del avance | KPI |
| Corte de avance | Resultado de avance emitido a una fecha; siempre con «de avance» | Cierre semanal |
| Vista previa | Cálculo a una fecha sin emitir: puede cambiar | Borrador |
| Curva de avance | Programado, declarado y verificado por corte de avance | Curva S |
| Tareas | Tareas del cronograma con sus fechas y avance | Actividades |
| Alertas | Avisos del cálculo de avance | Errores |
| Historia del elemento | Todo lo registrado sobre un tramo | Bitácora |
| Declarado, sin evidencia | Estado de un tramo declarado y no verificado | Avance real |
| Declarado y verificado por revisor | Estado de un tramo verificado por otra persona | Comprobado en terreno |
| Emitir corte de avance | Guarda el cálculo a la fecha; no se recalcula | Cerrar semana |
| Verificar avance | Un Revisor confirma una declaración | Aprobar |
| Actividad del proyecto | Hechos registrados, por día, sin comentarios | Bitácora |
| El elemento cambió | Aviso: el elemento difiere en la versión de diseño vigente; no cambia la incidencia | Obsoleta |
| Cambio no evaluado | No hay tolerancia de comparación vigente: no se sabe si el elemento cambió | Sin cambio |
| (ya no opera incidencias) | El responsable actual salió del proyecto o cambió a un rol que no opera | Inactivo |
| Texto que no se guardó | Lo escrito cuando otra persona cambió la incidencia antes | Borrador |
| Responsable: antes …, ahora … | Nota de una reasignación, con nombres y fechas | De … a … |
| Cerrar detalle | Vuelve a la lista sin incidencia elegida | Ocultar |
| Volver a la lista | Enlace de Nueva incidencia a la lista | Atrás |
| Quitar filtros | Vuelve a la lista completa | Limpiar |
| Abierta | Estado de una incidencia sin iniciar | Nueva |
| En curso | Estado de una incidencia iniciada | En proceso |
| Resuelta, por verificar | Resuelta y sin verificación de otra persona | Terminada |
| Cerrada (verificada) | Verificada y cerrada | Finalizada |
| Descartada | Cerrada sin resolución, con motivo | Anulada |
| Aún no hay actividad en este proyecto. | Actividad sin registros ni filtros | Sin registros para estos filtros |

### Declarar avance (encargo 32)

«Completado» y «No completado» son aquí la declaración sobre un tramo; el estado de un derivado sigue siendo «Terminado».

| Término | Uso | No usar |
|---|---|---|
| Declarar avance | Registra que uno o varios tramos quedaron, o dejaron de estar, terminados en una fecha | Registrar avance, Cargar avance |
| Completado | El tramo quedó terminado en la fecha indicada | Listo, Finalizado |
| No completado | El tramo dejó de estar terminado desde la fecha indicada | Incompleto |
| Fecha del hecho | Fecha en que ocurrió lo declarado, no la del registro | Fecha de registro |
| Anular declaración | La declaración deja de contarse desde ahora; no se borra | Borrar declaración, Eliminar declaración |
| Última declaración | Fecha y persona de la declaración más reciente no anulada del tramo | Último avance |
| Declaraciones por verificar | Tramos cuya última declaración es «Completado» y no tiene verificación | Pendientes |
| Declaraciones vigentes | Declaraciones no anuladas de un tramo | Declaraciones activas |
| Declaración que no se guardó | Lo enviado cuando la línea no permite declarar | Borrador |

### Vista del Mandante (encargo 33)

El Mandante ve estas palabras y los textos de novedades de `server/seguimiento/presentacion.py`.

| Término | Uso | No usar |
|---|---|---|
| Incidencias compartidas | Sección del Mandante: incidencias que el equipo compartió con él | Mis incidencias |
| Referencia | Código `R-` opaco con el que el Mandante identifica una incidencia | Número, Folio |
| Visible para el Mandante | Comentario que el Mandante puede leer | Público, Externo |
| Interno | Comentario que solo ve el equipo J.E.J. | Privado |

### Personas e invitaciones (encargo 35-ext)

| Término | Uso | No usar |
|---|---|---|
| Personas | Sección del proyecto con quienes tienen acceso | Usuarios, Miembros |
| Invitar persona | Crea un enlace para una cuenta interna nueva | Dar de alta, Registrar |
| Agregar con cuenta | Suma al proyecto una cuenta interna que ya existe | Importar usuario |
| Invitaciones pendientes | Enlaces creados y aún no usados ni anulados | Solicitudes |
| Crear otro enlace | Reemplaza el enlace anterior | Reenviar |
| Anular | Deja sin efecto una invitación | Borrar |
| Quitar acceso | La persona deja de ver el proyecto; su cuenta se conserva | Eliminar usuario |
| Falta segundo factor | Cuenta interna que aún no lo activa | Incompleta |
| Activa / Desactivada | Estado de la cuenta en «Personas» (sin la palabra del nivel) | Inactiva |
| Cambiar rol · Guardar rol · Rol actual | Cambio de rol de una persona; vale desde la próxima página | Editar permisos |
| El rol no cambió. | Se guardó el mismo rol; no se registra | |
| ¿No tiene cuenta? | Enlace de «Agregar con cuenta» a «Invitar persona» | |
| Segundo factor activo | Confirmación tras activarlo por voluntad propia | |
| Contraseña cambiada. Se cerraron sus otras sesiones. | Confirmación del cambio voluntario | |
| La contraseña temporal venció. | La temporal pasó su plazo | Clave vencida |
| Copiado · No se pudo copiar. Selecciónelo y cópielo. | Respuesta visible de «Copiar» | |

## Topografía · cadenas del servidor

Fuente: `server/topografia/textos.py`. Texto exacto; las plantillas llevan `{marcador}`. Lo comprueba `server/tests/django/test_glosario_topografia.py` en ambos sentidos.

| Término | Constante | Tipo | Cuándo se muestra |
|---|---|---|---|
| Use un solo separador decimal, sin separador de miles. | MSJ_SEPARADOR | Error | Entrada con más de un separador |
| Valor numérico no válido. | MSJ_NUMERO_INVALIDO | Error | Entrada no numérica o no finita |
| Falta la confirmación explícita de una persona: el estado no cambia. | MSJ_CONFIRMAR | Error | Declarar o confirmar sin confirmación |
| El estado de georreferencia no puede subir sin una acción humana declarada. | MSJ_ESTADO_NO_SUBE | Error | Un recálculo que subiría el estado |
| El validador debe ser una persona distinta de quien declaró. | MSJ_VALIDADOR_IGUAL | Error | Validación hecha por el declarante |
| Todo valor de ingeniería exige una fuente citada. | MSJ_SIN_FUENTE | Error | Parámetro o tolerancia sin fuente ni FIXTURE |
| Archivar exige un motivo; no se elimina. | MSJ_MOTIVO_ARCHIVO | Error | Archivar sin motivo |
| Georreferencia NO validada: la plataforma no valida EPSG ni datum, solo exige declararlos y los compara por igualdad. | FRASE_NO_VALIDADA | Advertencia | Todo estado distinto de EPSG_VALIDADO |
| Un PTL o un vínculo no es una transformación geodésica rigurosa; la exactitud absoluta no está demostrada. | FRASE_VINCULO_NO_RIGUROSO | Información | «Qué no demuestra» del marco |
| Un vínculo no es una transformación geodésica rigurosa: un PTL no es una similitud exacta. | QUE_NO_DEMUESTRA_VINCULO[0] | Información | «Qué no demuestra» del vínculo |
| Que los residuos sean pequeños no prueba la exactitud absoluta de ningún levantamiento. | QUE_NO_DEMUESTRA_VINCULO[1] | Información | «Qué no demuestra» del vínculo |
| El estado de georreferencia bajó de {anterior} a {nuevo}: {motivo}. | anuncio_baja() | Advertencia | Aviso `role=status` cuando baja el estado |
| Residuo en {punto_id} supera la tolerancia ({valor_mm} mm > {tolerancia_mm} mm) | aviso_residuo() | Advertencia | Alerta del vínculo o de la validación |

## Topografía · términos

| Término | Qué es | Origen | No usar |
|---|---|---|---|
| Topografía | Sección del proyecto: levantamientos, georreferencia y derivados | Wireframe A.0 | Topo |
| Levantamiento | Archivo de captura (LAS, LAZ, COPC, GeoTIFF o manifiesto AeroGeo) con SHA-256 inmutable | A.1 | Escaneo, Relevamiento, Survey |
| Georreferencia | Datos y estado del marco de un levantamiento; seis estados derivados, nunca editados | G1 | Georeferencia, Geolocalización, Geo |
| Declarar georreferencia | Acción humana que registra caso, CRS, unidades y documento | A.3 | Autodetectar, Detectar CRS, Asignar CRS |
| Marco | Marco de coordenadas por levantamiento (ADR 0032) y su identificador de versión | ADR 0032 | Frame |
| Vínculo | Similitud 2D + Δh entre dos marcos, confirmada por una persona y su identificador | G1 | Calibración, Enlace |
| PTL | Plano topográfico local (`plano_local@1` de AeroGeo) | textos.py | — |
| Ajuste | Uso de un punto que entra al cálculo del vínculo | frame-link-1 | Amarre |
| Comprobación | Uso de un punto independiente que solo verifica | frame-link-1 | Chequeo, Check |
| Residuo | Diferencia por punto en mm (dE, dN, dH, d2D) | G1 | Desvío |
| RMSE | Calculado solo con puntos de COMPROBACIÓN | A.2 | Precisión, Cumple |
| Derivado | Producto de un job, con estado DERIVADO; nunca es una declaración | topo-derivative-1 | Entregable, Producto final |
| Obsoleto | Derivado cuyo marco cambió | A.2.5 | Vencido, Caducado |
| Archivar | Retirar un levantamiento con motivo; reversible | D-U5 | Eliminar, Borrar |
| Manifiesto AeroGeo | `aerogeo/manifiesto@1`; sus puntos entran como candidatos | A.2 | Certificado AeroGeo |
| Fuente | Cita que respalda un valor, o el rótulo FIXTURE | CLAUDE.md §3 | — |

Ingreso sin separador de miles; la copia técnica usa punto. D-NUM (aprobada el 2026-12-14): E/N/EL se leen sin separador de miles; las demás magnitudes mantienen miles.

## Visor de datos (encargo 42)

| Término | Qué es | No usar |
|---|---|---|
| Encuadrar | Muestra todo el archivo (tecla Z) | Zoom total |
| Planta, Frontal, Lateral, Isométrica | Vistas fijas (teclas 1, 2, 3 y 0) | Superior, Axonométrica |
| Paralela | Proyección paralela activada o no (tecla P) | Ortográfica |
| Cortar | Abre la caja de corte en X, Y, Z locales | Sección |
| Enfocar | Encuadra el elemento elegido (tecla F, solo IFC) | — |
| Panel | Abre o cierra el panel lateral o la hoja inferior | Dock |
| Elemento | Pestaña de buscador y propiedades (IFC) | Objeto |
| Coordenadas locales (m) | X, Y, Z del paquete, sin georreferencia; nunca E/N | — |
| Carpetas | Árbol donde se ordenan los archivos de «Archivos 3D» | — |
| Nube | Tipo de archivo: nube de puntos (p. ej. «Nube LAZ») | — |
| Abrir | Abre el archivo en el visor | — |
| Tamaño del original | Peso del archivo de origen, en kB, MB o GB decimales | — |
