# Proceso GNSS de AeroGeo — documento de rescate

Estado: documento descriptivo (2026-12-15), fase G1 de la ficha GNSS-P, decisión D-1: documentar y conectar por manifiesto; no se porta código (ADR 0034).
Marcas: [H] verificado leyendo el archivo citado hoy; NV no verificado. Las rutas `src/...` son relativas a `D:\I+D\AeroGeo` (AeroGeo no es repositorio Git). «L» = número de línea.
Esto es un mapa para personas. No contiene código, datos, catálogo CRS ni valores numéricos de AeroGeo, y no hay credenciales en ninguna parte.

## a) Propósito y límites

- AeroGeo es un motor GNSS/CRS/geoetiquetado de vuelos con dron, MIT [H] (`LICENSE` L1; `pyproject.toml` L6 `license = "MIT"`). Versión de paquete declarada: 0.0.1 [H] (`pyproject.toml` L3).
- Su núcleo es «sin Django, sin RustGIS, sin red» por diseño [H] (`AGENTS.md`, sección Arquitectura; `src/aerogeo/flujos/vuelo_ppk.py` L1-L8). La configuración llega por variables `AEROGEO_*`, archivo TOML o `PATH` [H] (`src/aerogeo/config.py` L1).
- NO hace aerotriangulación, nubes de puntos, MDT ni ortofoto: AeroGeo calcula y verifica posiciones GNSS, marcos y geoetiquetas; los productos fotogramétricos son de otras herramientas. [H] por inventario de módulos (sección b: ningún módulo de fotogrametría); el propio adaptador de la plataforma lo declara en `worker/jej_worker/aerogeo_ingerir.py` L2-L4.
- La descarga de proveedores es la fase 8, paquete hermano `aerogeo_red`, estado «Futuro» [H] (`docs/PLAN.md` L37; `docs/ARQUITECTURA.md` L27). No está implementada: `src/` solo contiene `aerogeo/` [H] (`ls src`). El repositorio de productos admite hoy solo importación desde ruta local [H] (`src/aerogeo/productos/repositorio.py` L14).
- Lo que AeroGeo llama «Fase 5» (CLI, MCP, plugin QGIS) sí existe: `src/aerogeo/herramientas.py` L1, `cli.py` L1, `mcp_servidor.py` L1 [H]. El docstring de `vuelo_ppk.py` L145 dice lo contrario («diferidos a la fase 5»): está desactualizado [H].

## b) Mapa de módulos de `src/aerogeo/`

Cada fila cita el docstring de apertura (primeras líneas) del archivo, leído hoy [H], salvo donde se indica.

### gnss/

| Módulo | Función | Respaldo |
|---|---|---|
| `rinex.py` | Cabecera RINEX y escáner de épocas sin cargar el archivo en memoria | `gnss/rinex.py` L1 [H] |
| `rinex_qc.py` | Calidad de RINEX de observación en código propio (reemplaza lo que se pedía a TEQC) | `gnss/rinex_qc.py` L1-L4 [H] |
| `qc.py` | QC ampliado (`qc-rinex`): completitud, huecos, saltos de ciclo, multitrayecto, ruido, SNR, aptitud para PPP estático y PPK; envuelve `rinex_qc` | `gnss/qc.py` L1-L4 [H] |
| `trimble.py` | Cabecera de archivos crudos Trimble (T00, T01, T02, T04) sin convertidor | `gnss/trimble.py` L1-L4 [H] |
| `convertir.py` | Crudo de receptor a RINEX: órdenes, ejecución y verificación por contenido | `gnss/convertir.py` L1-L4 [H] |
| `sbf.py` | Lectura mínima de SBF (Septentrio): inventario de bloques y eventos de disparo | `gnss/sbf.py` L1 [H] |
| `ppk.py` | PPK con RTKLIB `rnx2rtkp`: revisar, armar la orden, correr y verificar el `.pos` | `gnss/ppk.py` L1-L4 [H] |
| `ppp.py` / `salida_ppp.py` | PPP estático de una base (`ppp-base`) y su publicación como carpeta de salida | `gnss/ppp.py` L1-L3; `gnss/salida_ppp.py` L1-L3 [H] |
| `amarre.py` | `amarre-cors`: coordenada de la base por línea base estática a una CORS | `gnss/amarre.py` L1-L3 [H] |
| `mitades.py` | `ppp-mitades`: prueba de consistencia del PPP partiendo la sesión en dos | `gnss/mitades.py` L1-L3 [H] |
| `comparacion.py` | Comparar coordenadas y trayectorias en el mismo marco, realización, época y punto; no transforma | `gnss/comparacion.py` L1-L3 [H] |
| `fijacion.py` | Hallazgos de «fijo» con evidencia (Q y razón) para todos los flujos | `gnss/fijacion.py` L1-L3 [H] |
| `unir.py` | `unir-rinex`: une horarios contiguos de un RINEX 3.xx sin tocar valores | `gnss/unir.py` L1-L3 [H] |

### productos/ (repositorio de efemérides y correcciones)

| Módulo | Función | Respaldo |
|---|---|---|
| `repositorio.py` | Repositorio local por SHA-256 bajo `<productos>/<tipo>/`, tipos `sp3 \| clk \| erp \| bia \| blq`; solo importa desde ruta local; no sobrescribe; valida contenido antes de aceptar; hash verificado en cada uso | `productos/repositorio.py` L1-L31 [H]; tipos: `productos/comun.py` L25 [H] |
| `sp3.py` | Lector SP3-c/d con el marco leído de la cabecera | `productos/sp3.py` L1 [H] (docstring dice columnas verificadas contra la especificación; no reverificado) |
| `reloj.py` | Reloj RINEX 3.00 a 3.04 | `productos/reloj.py` L1 [H] |
| `erp.py` | ERP de IGS formato `version 2` | `productos/erp.py` L1 [H] |
| `sesgos.py` | Bias-SINEX (OSB/DSB); su propio docstring dice «no verificado [?]» | `productos/sesgos.py` L1-L4 [H]; contra especificación NV |
| `blq.py` | Carga oceánica BLQ; su propio docstring dice «no verificado [?]» | `productos/blq.py` L1-L3 [H]; contra especificación NV |
| `sinex.py` | Lector SINEX para comparar una coordenada propia con una publicada | `productos/sinex.py` L1 [H] |
| `nombres.py` | Nombres IGS largos y cortos como pista; el contenido manda | `productos/nombres.py` L1-L7 [H] |
| `cobertura.py` | Cobertura temporal de productos sobre la sesión (no se extrapola) | `productos/cobertura.py` L1-L4 [H] |
| `candado.py`, `modelos.py`, `comun.py` | Candado de archivo para el índice, modelos pydantic y constantes | L1 de cada archivo [H] |

### antenas/, crs/, trayectorias/, imagenes/, salidas/, flujos/, externos/

| Módulo | Función | Respaldo |
|---|---|---|
| `antenas/antex.py`, `biblioteca.py` | Lector/escritor ANTEX 1.4; biblioteca local por SHA-256 (importa desde ruta local, descargar es de `aerogeo_red`) | `antenas/antex.py` L1; `antenas/biblioteca.py` L1 y L12 [H] |
| `antenas/registro.py`, `cadena.py`, `equipos.py`, `calibracion_ppk.py`, `rtklib.py` | Registro de estación (borrador, pendiente, confirmada por persona), cadena marca-ARP-APC, calibración elegida y ANTEX derivado para RTKLIB | `antenas/registro.py` L1; `antenas/calibracion_ppk.py` L1-L3; `antenas/rtklib.py` L1-L3 [H] |
| `crs/catalogo.py`, `crs.py`, `referencia.py`, `marcos.py` | Catálogo curado cerrado de realizaciones y CRS; la referencia con su procedencia. No se rescata (D-T9) | `crs/catalogo.py` L1-L4; `crs/crs.py` L1-L4 [H] |
| `crs/transformar.py`, `alturas.py`, `entrega.py`, `entrega_proyectada.py` | Transformaciones entre marcos con época explícita; alturas elipsoidal/ortométrica con geoide declarado; entrega al CRS pedido | L1-L4 de cada archivo [H] |
| `crs/plano_local.py` | Plano topográfico local: Transversa de Mercator con origen y escala del sitio, confirmado por persona; esquema `aerogeo/plano_local@1` (L98) | `crs/plano_local.py` L1-L4 y L98 [H] |
| `trayectorias/pos.py`, `tbc.py`, `srt.py` | Lector del `.pos` de RTKLIB; importador de Trimble Business Center; telemetría `.SRT` de DJI | L1-L4 de cada archivo [H] |
| `imagenes/sync.py`, `rtk.py`, `exif.py`, `ficha.py`, `fotos.py`, `geotags_proveedor.py` | Sincronía foto-trayectoria sin extrapolar; vuelo RTK de dron; escritura de posición en una copia del JPEG; ficha de foto; geotags del proveedor | L1-L4 de cada archivo [H] |
| `salidas/manifiesto.py` | `manifiesto.json` v1; esquema `aerogeo/manifiesto@1` (L39, L963) | `salidas/manifiesto.py` L1, L39, L963 [H] |
| `salidas/hallazgos.py`, `gpkg.py`, `informe.py`, `escribir.py`, `publicar.py`, `verificar.py`, `rutas.py` | Hallazgos con evidencia; GeoPackage con `sqlite3` sin GDAL; `calidad.md`; escritura todo-o-nada; publicación atómica; `salida-verificar`; escáner de rutas locales | L1-L4 de cada archivo [H] |
| `flujos/vuelo_ppk.py` | Orquestador `procesar_vuelo` (L3292) de punta a punta | L1-L148 y L3292 [H] |
| `externos/proceso.py`, `sondas.py`, `receta_rtklib.py`, `version_rtklib.py` | Ejecutor sin shell, con plazo; sondas que dicen si el programa está sin ejecutarlo | `externos/proceso.py` L1-L3; `externos/sondas.py` L1-L3 [H] |
| `herramientas.py`, `cli.py`, `mcp_servidor.py`, `plugin_manifiesto.py` | Catálogo único de herramientas del que salen CLI, MCP y `plugin.json` | L1-L3 de cada archivo [H] |
| `config.py`, `errores.py`, `eventos.py` | Configuración (argumento, `AEROGEO_*`, TOML, `PATH`); jerarquía de errores con `codigo` estable | `config.py` L1; `errores.py` L11-L42 [H] |

## c) Flujo de vuelo de 13 pasos

Origen: `src/aerogeo/flujos/vuelo_ppk.py`, función `procesar_vuelo` (L3292); el diseño de los pasos está en `docs/disenos/salida-vuelo-y-motores.md` §2.3 (L221-L250) [H]. Los comentarios de pasos en el código confirman: paso 1 (L3343), pasos 2-3 (L1759), 4 (L1786), 5 (L1840), 6-7 (L1848), 8 (L2893), 10 (L2912), 11 (L2952), 12 (L2975), 13 (L3008) [H]. Los pasos 9 (CRS proyectado) y el detalle de 8 y 11 se leyeron en el diseño; en el código el 9 está en `elegir_sistema` (L738) [H].

1. Validar entrada y destino (carpeta de salida no pisa entradas; existe sin `sobrescribir` rechaza).
2. Huella SHA-256 de las entradas.
3. Revisar RINEX (solo PPK): observación rover y base, navegación, versión admitida, escala GPS, base declarada cerca del `APPROX POSITION`.
4. Altura de antena aplicada una sola vez (regla 5).
5. Sondear `rnx2rtkp` (regla 4).
6. Correr RTKLIB.
7. Verificar el `.pos` producido (el código de salida no prueba nada).
8. Leer disparos (`.MRK` o lista) y emparejar fotos.
9. Elegir el CRS proyectado (medido o declarado).
10. Sincronizar fotos con la trayectoria sin extrapolar.
11. Contraste con las posiciones de TBC si existen.
12. Orientación del gimbal (XMP manda, TBC respaldo).
13. Hallazgos, escritura en temporal, verificación, manifiesto y publicación atómica.

Tres entradas (`EntradaVuelo.trayectoria`, docstring L10-L21; clases L298, L338, L352) [H]:
- `ppk`: RINEX rover + base + navegación, con coordenada de la base declarada (marco, realización, época) y confirmada por una persona (`confirmado_por`; sin ella se detiene con `ConfirmacionRequerida`).
- `pos`: un `.pos` ya calculado; la escala de tiempo (GPST) se declara.
- `tbc`: exporte de Trimble Business Center; escala de tiempo declarada; el sistema Este/Norte se mide o se declara.

Salidas (`salidas/escribir.py` L1-L12) [H]: `manifiesto.json` (se escribe al final, con el SHA-256 de lo demás), `hallazgos.json`, `calidad.md`, `vuelo.gpkg`, `fotos.csv`, `fotos.geojson`, `proyecto.qgs` (se omite si no hay geometría), `intermedios/`. En rechazo queda un único `<nombre>.rechazado.json` junto al destino.

Códigos de error estables (clases en `errores.py` L11-L42: `EntradaInvalida`, `VerificacionFallida`, `ConfirmacionRequerida`, `HerramientaApagada`). Verifiqué hoy que cada código existe como literal en `src/` [H]; el resumen de cuándo se emite viene de `docs/disenos/salida-vuelo-y-motores.md` L260-L282 (diseño, no reverificado caso por caso):
- Entrada y RINEX: `destino-existe`, `no-es-rinex`, `rinex-no-observacion`, `sin-navegacion`, `rinex-version-no-admitida`, `escala-no-gpst`, `base-lejos-de-rinex`, `excentricidad-horizontal`.
- Altura y confirmación: `falta-altura-antena`, `doble-altura-antena` (ConfirmacionRequerida), `base-sin-confirmar` (ConfirmacionRequerida), `confirmado-por-invalido`, `registro-no-coincide-con-base`.
- Marco y CRS: `marco-sin-declarar`, `epsg-no-geografico`, `marco-contradice-sistema`, `escala-no-gps` (en QC).
- Verificación del cálculo: `rtklib-sin-posiciones`, `pos-ilegible`, `pos-fuera-del-vuelo`, `plazo-excedido`, `salida-no-verifica`.
- Fotos y salida: `fotos-no-emparejan`, `ninguna-foto-con-posicion`, `fotos-sin-posicion`, `entrada-dentro-de-salida`, `destino-no-es-salida-de-aerogeo`, `ruta-local-en-salida`.
- Herramienta apagada: `sin-rnx2rtkp`, `ruta-configurada-no-existe`, `sin-pyproj`.

Reglas 1 a 8 de `AGENTS.md` (L8-L19) que la plataforma debe respetar al ingerir [H]:
1. El código de salida de un programa externo no prueba nada: se verifica lo que produjo.
2. Nunca extrapolar: un disparo fuera de la trayectoria o en un hueco queda sin posición, con motivo.
3. Marco, realización y época se declaran; no se toman en silencio.
4. Una herramienta apagada dice por qué.
5. La altura de antena no se aplica dos veces.
6. Escala de tiempo explícita (GPST por defecto).
7. La IA no fija coordenadas ni escribe EXIF sin confirmación humana. AeroGeo mismo advierte que esto es una convención que el núcleo no puede verificar (`vuelo_ppk.py` L58-L77): la plataforma no debe tratar una confirmación del documento como declaración de persona.
8. Todo o nada en lotes.

## d) Contratos que consume la plataforma

- `aerogeo/manifiesto@1`: modelo `Manifiesto` (`salidas/manifiesto.py` L961-L1000: `id_trabajo`, `herramienta`, `version`, `entradas`, `referencia`, `confirmaciones`, `planos_locales`, `archivos_salida` con SHA-256, `estado` en ok / con_avisos / rechazado) [H]. Esquemas JSON de AeroGeo en `docs/contratos/` (incluye `manifiesto.schema.json` y `plano_local.schema.json`) [H].
- `aerogeo/plano_local@1`: `crs/plano_local.py` L98 y L237 [H].
- Ingesta en la plataforma: `worker/jej_worker/aerogeo_ingerir.py` (243 líneas) [H]:
  - L1-L14: adaptador por manifiesto y huella, no por código; sin catálogo CRS ni valores por omisión.
  - L26-L27: constantes `ESTADO_CANDIDATO = "CANDIDATO"`, `ESTADO_GEORREF = "PENDIENTE_DECLARAR"`; lo ingerido nunca sube el estado de georreferencia (ADR 0032 R1).
  - L47-L60 (`sha256_arbol`): huella del árbol; excluye `__pycache__`, `.git`, `.venv`, `node_modules`, `.pytest_cache`, `.ruff_cache` y `*.pyc` (lista en L29).
  - L63-L77 (`_procedencia`): exige tipo ARBOL o WHEEL, versión y SHA-256.
  - L97-L161 (`_ingerir_manifiesto`): exige 7 campos, valida SHA-256 de salidas, rechaza rutas absolutas o con `..`, contrasta con disco si se entrega `carpeta_salida` (discrepancia = rechazo), un manifiesto rechazado no entrega referencia, las confirmaciones se avisan como texto de AeroGeo.
  - L164-L199 (`_ingerir_plano`): `caso_sugerido = "C"`; la huella del plano no se recalcula; plano en borrador se avisa.
  - L202-L243 (`ingerir`): admite solo ambos esquemas; devuelve `estado = CANDIDATO`, `estado_georreferencia = PENDIENTE_DECLARAR` y `que_no_demuestra`.
  - Estado: candidato PENDIENTE_DECLARAR; la declaración la hace una persona (ADR 0032, ADR 0034). Uso: `server/topografia/servicios.py` L261 (`topo.importar_aerogeo`) [H]. Datos de prueba sintéticos: `scripts/datos_fx/aerogeo/` [H].

## e) Qué existe, dónde, qué se rescató y qué falta

| Qué existe | Dónde (AeroGeo) | Ya en APP-INTERNA | Falta |
|---|---|---|---|
| Flujo de vuelo PPK/pos/TBC | `flujos/vuelo_ppk.py` | Solo este documento; la plataforma ingiere su manifiesto | Nada que portar (D-1); depende de que AeroGeo corra fuera |
| Contrato de manifiesto y plano local | `salidas/manifiesto.py`, `crs/plano_local.py`, `docs/contratos/` | Ingesta como candidato (`aerogeo_ingerir.py`) | Declaración humana G1 (ADR 0032); revisión de nuevas versiones `@N` |
| Huella de procedencia del árbol | (AeroGeo sin `.git`) | `sha256_arbol` en `aerogeo_ingerir.py` | Política de re-huella al actualizar AeroGeo |
| Repositorio de productos por SHA-256 | `productos/` | Nada (concepto citado en este documento) | Decidir si la plataforma tendrá su propio repositorio por SHA (hoy hay almacén por SHA para entregables: `server/registro/almacen.py`) |
| ANTEX y registro de estación | `antenas/` | Nada | Fuente y licencia del ANTEX a usar; flujo de confirmación de estación |
| Catálogo CRS curado | `crs/catalogo.py` | Nada, a propósito (D-T9) | Nada: la plataforma no valida EPSG ni datum |
| Descarga de proveedores | No existe (fase 8 `aerogeo_red`) | Nada | Todo (sección f) |
| QC de RINEX, PPP, amarre, mitades | `gnss/qc.py`, `ppp.py`, `amarre.py`, `mitades.py` | Nada | Solo ingesta de sus manifiestos si se necesitan |

## f) Lo que necesitará la conexión a proveedores (alto nivel, fase 8)

Descripción de diseño; nada está implementado en AeroGeo (sección a).
- Catálogo de fuentes como datos (no en el código), con URL, protocolo, tipo de producto y licencia; cada descarga registra URL, tamaño y SHA-256 en el manifiesto [H] (criterio de la fase 8 en `docs/PLAN.md` L37; `docs/ARQUITECTURA.md` L27: solo GET a URLs del índice, con SHA-256 y tamaño).
- Descarga solo bajo orden explícita de una persona; nunca en segundo plano ni por sugerencia de un agente.
- Cuarentena y validación: lo descargado no entra al repositorio hasta que los lectores validen el contenido (patrón ya existente en `productos/repositorio.py` L18 [H]).
- Repositorio por SHA-256, sin sobrescribir; registro de auditoría de cada descarga.
- Credenciales fuera del repositorio: gestor de secretos o archivo local ignorado por Git; nunca en código, configuración versionada, manifiestos ni registros. `.gitignore` de esta rama bloquea `INetDownload*.xml` y `*.netrc`.
- Tipos de datos a cubrir: observaciones de estaciones de referencia (RINEX), órbitas SP3, relojes CLK, ERP, sesgos DCB/OSB, coordenadas de referencia (SINEX o coordenadas publicadas). Los cinco primeros tienen lector en `productos/` (sección b); las coordenadas de referencia entran por `productos/sinex.py` y `antenas/registro.py` [H].

Brechas identificadas:
- Nombres cortos IGS obsoletos desde la semana GPS 2238: NV. Lo verificado en AeroGeo es que IGS20 rige desde la semana 2238 (2022-11-27) y que sus lectores tratan el nombre corto como «antiguo» (`docs/PLAN.md` L1139; `productos/nombres.py` L5-L7); que los proveedores dejaron de publicar nombres cortos desde esa semana no está verificado.
- Faltan relojes CLK y ANTEX en el catálogo del usuario: NV (viene de la ficha; no leí el catálogo del usuario por la regla de seguridad).
- HTTP/FTP sin TLS en algunos proveedores: NV por mi parte. AeroGeo registra un caso distinto: el FTP anunciado de SIRGAS cambió de dueño y el dominio vigente es HTTPS (`docs/PLAN.md` L1352) [H como cita de AeroGeo].
- Términos de uso de GEOCOM: NV. CDDIS: AeroGeo anota que exige inicio de sesión Earthdata (`docs/PLAN.md` L1139, L1352) [H como cita]; sus términos de uso NV. El sitio de SIRGAS anota licencia CC BY-NC 4.0 (`docs/PLAN.md` L1352): uso no comercial, relevante para una plataforma de ingeniería [H como cita; interpretación jurídica NV].

## g) Qué NO se afirma

- Que la precisión de PPK, RTK o PPP esté validada: la fase 4 de AeroGeo NO está cerrada; su criterio de término sigue abierto (`docs/PLAN.md` L10-L14) [H].
- Que sirva para entregables a cliente: no verificado; AeroGeo mismo deja el valor por omisión de «todas las fotos con posición» pendiente de confirmación de la persona (`salidas/escribir.py` L24-L25 y L68) [H].
- Que C-15 (escala de la conversión de mapa del IFC) esté resuelta: no lo está; ningún rescate de AeroGeo la resuelve.
- Las cifras de pruebas de AeroGeo (por ejemplo el conteo de pruebas pasadas del PLAN): no se ejecutaron hoy; son citas de su bitácora, no resultados de esta fase.
- Que los términos de uso de los proveedores permitan el uso automatizado: NV.
- Que `sesgos.py` y `blq.py` lean sus formatos según la especificación: sus docstrings dicen «no verificado».
- Que las confirmaciones de un manifiesto de AeroGeo sean declaraciones de una persona de esta plataforma: no lo son (sección c, regla 7).

## h) Fuentes y procedencia

- Fecha de la lectura: 2026-12-15. Fuente: `D:\I+D\AeroGeo` (leída en modo solo lectura; no modificada).
- AeroGeo no es repositorio Git (`git rev-parse HEAD` falla: «not a git repository») [H]; su huella citable es la del árbol.
- `sha256_arbol` (función de `worker/jej_worker/aerogeo_ingerir.py` L47-L60, firma `sha256_arbol(carpeta) -> str`) [H]: `b5d98edda17e2aee44deeca7cc07c5c09dce06b78689b4600a26ece7c10559b5`. Calculado dos veces seguidas con el mismo resultado.
- Qué incluye y excluye la huella: excluye `__pycache__`, `.git`, `.venv`, `node_modules`, `.pytest_cache`, `.ruff_cache` y `*.pyc`; incluye todo lo demás, también `rtklib/`, `salidas-demo/`, `herramientas_video/`, `.claude/` y `.atl/` (unos 18 800 archivos con `.venv` fuera). `datos/` no se excluye por nombre pero estaba vacío (0 archivos) al calcularla. Es una huella de la carpeta completa, no del paquete `src/`; cambia si cambia cualquier archivo incluido.
- Licencia: MIT, © 2026 Cristóbal Muñoz — DovaCrii (`LICENSE`; `pyproject.toml` L6). Este documento es documentación: no copia código, datos, binarios ni catálogo de AeroGeo.
- Documentos de AeroGeo consultados: `AGENTS.md`, `docs/PLAN.md`, `docs/ARQUITECTURA.md`, `docs/disenos/salida-vuelo-y-motores.md`. Documentos de esta plataforma: ADR 0032, ADR 0034 y `worker/jej_worker/aerogeo_ingerir.py`.
- NO se leyó ningún archivo de credenciales ni `.env`.
