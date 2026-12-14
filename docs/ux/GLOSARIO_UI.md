# Glosario de la interfaz del visor (v3)

Fuente única de los nombres que ve el usuario. Cada etiqueta de la cinta, pestaña, panel y estado debe figurar aquí con ese texto exacto; los sinónimos de la columna «No usar» no deben aparecer como etiqueta. Lo comprueba `web-viewer/test/glosario.test.ts` (si cambias una etiqueta, cambia esta tabla en el mismo commit).

Convenciones: español de Chile; sustantivo para paneles, infinitivo o sustantivo de acción para comandos; sin signos de exclamación; «sin dato» siempre en minúscula y literal; números con coma decimal y separador de miles solo desde 1.000 (`formatoEsCL`); copia técnica con punto decimal.

## Pestañas de la cinta

| Término | Qué es | No usar |
|---|---|---|
| Vista | Encuadre, proyección, presentación y ayuda | Cámara, Ver |
| Modelo | Apertura de paneles del modelo y vistas guardadas | Datos |
| Corte | Caja de sección | Sección, Cortar |
| Medir | Mediciones entre puntos | Regla |
| Boceto | Trazado 3D de rutas y notas | Dibujo, Croquis |
| Comparar | Comparación entre dos versiones de diseño | Diff, Diferencias |
| Resultados | Resultados de cálculo (sin motor, vacío con motivo) | Salidas |

## Paneles (docks)

| Término | Qué es | No usar |
|---|---|---|
| Árbol | Jerarquía de elementos del modelo | Estructura, Jerarquía |
| Capas | Capas, visibilidad e «Ignorar fondo en snap» | Niveles, Layers |
| Vistas | Vistas guardadas y versiones | Escenas |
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
| Información | Dato neutro | Info |
| FIXTURE | Valor sintético sin fuente de ingeniería | Demo, Ejemplo, Mock |
| sin dato | Atributo ausente; siempre literal y en minúscula | N/A, vacío, —, null |
| No aplica | La comparación o el atributo no corresponde a ese elemento (no es un dato faltante); siempre literal | N/A, no corresponde |

## Gestión y Topografía

Nombres que ve la persona en las pantallas de gestión (Django; ADR 0035). Los textos de procedencia salen de `server/topografia/textos.py` y del kernel (`georref_estado.FRASE_NO_VALIDADA`); las etiquetas de interfaz, de `server/topografia/presentacion.py`. Las palabras de estado son las de «Estados y datos» (ícono y palabra siempre). **Franja achurada = no verificado**: FIXTURE y todo estado de georreferencia distinto de `EPSG_VALIDADO`; nunca se usa para otra cosa.

### Estados de georreferencia

| Término | Uso | No usar |
|---|---|---|
| Georreferencia NO validada | Frase de la advertencia en todo estado distinto de `EPSG_VALIDADO` (literal del kernel) | Georreferencia pendiente, Sin validar |
| Sin declarar | `PENDIENTE_DECLARAR` | Pendiente de declarar |
| Sin georreferencia | `SIN_GEOREFERENCIA` (caso B) | Sin CRS |
| Local declarado | `LOCAL_DECLARADO` (caso C) | Sistema propio |
| Vinculado | `VINCULADO` (B o C con vínculo confirmado) | Enlazado |
| EPSG declarado | `EPSG_DECLARADO` (caso A, por verificar) | EPSG confirmado |
| Georreferencia validada | `EPSG_VALIDADO`: una persona distinta de quien declaró registró la comprobación | Georreferencia certificada |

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
| Georreferencia | Estado de georreferencia | Geo |
| Procedencia | FIXTURE o sin marca FIXTURE | Origen del dato |
| EPSG declarado | Código escrito por una persona; la plataforma no lo valida | EPSG real |
| Datum vertical | Cota declarada | Cota base |
| Unidad | Unidad lineal declarada (m o mm) | Escala |
| Declaró | Persona que declaró la georreferencia | Autor |
| Declarado el | Fecha y hora de la declaración de la georreferencia (hora de Chile); etiqueta del cajetín | Creado |
| Registrado | Fecha y hora en que se registró una versión del marco (columna del historial; hora de Chile) | Creado |
| Resumen | Sección: etapas y avisos | Inicio |
| Control | Sección: puntos de control | Verificación |
| Derivados | Sección: productos de procesamiento, con filtro por estado | Salidas |
| Ficha técnica | Retirada del detalle del levantamiento en T9 (duplicaba el cajetín); el término se conserva por compatibilidad | Metadatos |
| Puntos de control | Tabla de puntos con coordenadas E, N, EL en m y residuos en mm | Puntos de referencia |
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
| Subida | Etapa: registro del archivo | Carga del archivo |
| Cabecera leída | Etapa: indica si hay cabecera registrada; su contenido no se muestra antes de declarar | Cabecera detectada |
| Subido por | Persona que registró el levantamiento | Cargado por |
| Caso | Caso de georreferencia: A, B o C | Escenario |
| EPSG horizontal | Código declarado por una persona; la plataforma no lo valida | CRS verificado |
| Sistema local | Nombre del sistema local declarado (caso C) | Sistema propio |
| Documento | Documento de respaldo de la declaración | Respaldo |
| Validó | Persona que registró la validación, distinta de quien declaró | Aprobó |
| Vínculo | Identificador del vínculo confirmado con otro marco | Enlace |
| Marco | Identificador de la versión del marco | Frame |
| Versión | Número de versión del marco | Revisión |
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
| Tolerancia 2D | Tolerancia horizontal declarada, con su fuente | Límite 2D |
| Tolerancia vertical | Tolerancia vertical declarada, con su fuente | Límite vertical |
| Tolerancia | Tolerancia de la comprobación declarada, con su fuente | Límite |
| Resultado | Comparación del punto de comprobación con la tolerancia declarada | Veredicto |
| SHA de salida | Huella del archivo generado por un derivado | Hash de salida |
| Actualizado | Fecha y hora de la última actualización (hora de Chile) | Modificado |
| Filtrar | Aplica el filtro por estado (GET, sin JavaScript) | Buscar |
| Tema | Alterna automático, claro y oscuro (clave `jej.tema`, como el visor) | Modo |
| Densidad | Alterna compacta y cómoda (clave `jej.densidad`, como el visor) | Tamaño |
| Ir al contenido | Enlace para saltar la cabecera | Saltar |
