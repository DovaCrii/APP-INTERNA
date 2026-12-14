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
| Georreferencia | Datos y estado del marco de un levantamiento; seis estados derivados, nunca editados | G1 | Georeferencia, Geolocalización |
| Declarar georreferencia | Acción humana que registra caso, CRS, unidades y documento | A.3 | Autodetectar, Detectar CRS, Asignar CRS |
| Georreferencia validada | Estado EPSG_VALIDADO; el validador es distinto del declarante | G1 | Certificada, Aprobada |
| Sin declarar | Insignia de PENDIENTE_DECLARAR | A.1 | Desconocido |
| Marco | Marco de coordenadas por levantamiento (ADR 0032) | ADR 0032 | Frame |
| Vínculo | Similitud 2D + Δh entre dos marcos, confirmada por una persona | G1 | Calibración |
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

Ingreso sin separador de miles; la copia técnica usa punto. La lectura sigue a G-V1 G1=c, pendiente de D-NUM.
