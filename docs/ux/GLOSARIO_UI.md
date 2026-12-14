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
