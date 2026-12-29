# Ficha del encargo 42: visor en línea y carpetas

Copia versionada de las fichas de planificación (Opus) con las que se implementó el encargo, en orden. Donde dos
partes difieren, manda la posterior. Las rutas «scratchpad» que citan son temporales y no están en el repo. La
ejecución y sus desvíos están en `docs/INFORME_ENCARGO42.md`.

## Carpetas, hito 1 y ficha del encargo

### 5. Proyecto → carpetas → archivos

**Principio:** la carpeta solo ordena. No guarda archivos ni otorga permisos.

| Pieza | Qué es | Estado |
|---|---|---|
| `Project` | El proyecto y sus miembros | Existe |
| **`Carpeta`** | Proyecto, carpeta superior y nombre único en su nivel | **Nueva** |
| `Levantamiento` | LAS, LAZ, E57 y malla 3SM; conserva marco y georreferencia | Existe; suma carpeta y los tipos E57 y malla |
| `Entregable` y `Revision` | IFC y sus versiones | Existen; suman carpeta en el hito 2 |
| **`PaqueteVisor`** | Versión lista para ver, con SHA del original y manifiesto | **Nueva** |
| `SourceFile` y `Procedencia` | Archivo original | Hito 2, con el encargo 37 |

En el hito 1 el original **no se sube**: queda en la oficina y se registra su SHA-256. El IFC se publica solo como paquete y se enlaza a su revisión en el hito 2.

**Permisos**
- **Ver:** los roles internos de `topo.ver`. El Mandante recibe 404.
- **Publicar y organizar:** Coordinador, Dirección y Topógrafo. El Modelador publica solo IFC.

**Pantalla «Archivos 3D», `/proyectos/<codigo>/visor/`**
```
Proyecto › Archivos 3D › 02 Nubes
Carpetas          | Nombre        Tipo  Tamaño  Georreferencia  Publicado  [Abrir]
 01 Modelos       | Nave_norte    E57   …       Sin declarar    fecha      [Abrir]
 02 Nubes         | Patio         LAZ   …       Sin declarar    fecha      [Abrir]
```

| Estado | Qué ve la persona |
|---|---|
| Carpeta vacía | «Esta carpeta no tiene archivos.» |
| Retirado | No aparece; el enlace antiguo da 404 |
| Paquete dañado | «No disponible: falló la verificación.» |
| Hito 2 | Subiendo, en pausa, verificando, convirtiendo, listo o fallido con motivo |

A 360 px las carpetas pasan a ser migas y la tabla, una lista.

**Archivos grandes**
- **Hito 1:** copia por SFTP dentro de la red Tailscale y comando de publicación. Evita Funnel.
- **Hito 2:** carga web reanudable con el protocolo abierto [tus 1.0](https://tus.io/protocols/resumable-upload), en trozos y con SHA-256 final. SFTP sigue para los archivos muy pesados.

### 6. Hito 1: lo que verá el usuario
Ingresa con clave y código, elige proyecto y carpeta, y pulsa «Abrir». Puede girar, encuadrar, medir y cortar. En un IFC, al elegir un elemento ve tipo, nombre, GlobalId y propiedades.

| Criterio | Medida |
|---|---|
| Acceso | Funciona desde datos móviles; anónimo, no miembro y Mandante no obtienen ningún byte |
| Revocación | La petición siguiente se rechaza |
| Nube | Puntos válidos del original = puntos publicados; ninguno repetido |
| Precisión | Punto conocido sintético a ≤ 0,01 mm en CPU en nodos de hasta 256 m por eje; en los mayores se informa el error |
| E57 | Dos escaneos con poses distintas coinciden en un punto común |
| IFC | Elementos con geometría = elementos publicados + lista de omitidos |
| Primera vista | **≤ 15 s** con los archivos piloto en la red acordada [propuesta operativa] |
| Vecinos | AeroControl y AeroLink responden igual en 443 |
| Recuperación | Restauración completa probada |

**Límites visibles:** «Sin georreferencia declarada» y coordenadas locales desde el origen del paquete. Así **C-15 no bloquea**. Superponer nube e IFC queda para el hito 2, porque exige marcos comparables.

### 7. Ficha: Encargo 42, visor en línea y carpetas
Rama `encargo-42-visor-en-linea`. **Fuera:** carga web, terreno, línea, superposición y cambios a `app.ts`.

Se crea una página nueva que reutiliza `Escena`, `CadNav`, `ViewCube`, medición y corte. `web-viewer/src/app/app.ts` está atado al modelo de línea y no se toca.

`P` = `pixi run --frozen python -m pytest`; `G` = `pixi run -e geo python -m pytest`; `V` = `pixi run test-visor; pixi run e2e-visor`

| T | Archivos | Criterio | Comando |
|---|---|---|---|
| T0 | `spikes/nube_potree/` | LAZ y E57 sintéticos: conteo, precisión, memoria, peso por punto y lectura por rangos. **Opus decide antes de T3** | `npx playwright test` en el spike |
| T1 | ADR 0048, enmiendas a 0034 y 0040, `docs/adr/README.md` | Índice coherente | `P server/tests/docs -q` |
| T2 | `contracts/schemas/viewer-package-1.schema.json` y fixtures (**aprobación previa**) | Rechaza paquete sin unidad, SHA, herramienta o «qué no demuestra» | `pixi run lint; pixi run test` |
| T3 | `worker/jej_worker/preparar/{nube,e57}.py` | Conteo exacto; resolución de guardado obligatoria, sin valor por defecto | `G server/tests/topo/test_preparar_nube.py -q` |
| T4 | `worker/jej_worker/preparar/ifc.py` | Teselas en metros con origen float64; tabla de propiedades; lista de omitidos | `G server/tests/topo/test_preparar_ifc.py -q` |
| T5 | `server/visor/{models,servicios}.py`, migraciones, `server/topografia/models.py`, `server/accounts/roles.py` (**aprobación previa**) | Carpeta sin ciclos ni cruces entre proyectos; matriz de roles completa | `P server/tests/django/test_visor_modelo.py -q` |
| T6 | Comandos `visor publicar`, `retirar`, `verificar` y `carpeta` | Todo o nada; verifica cada SHA; exige persona con rol; audita | `P server/tests/django/test_visor_publicar.py -q` |
| T7 | `server/visor/{urls,vistas,entrega}.py`, plantillas, nginx, `server/core/modulos.py` | Entrega por `X-Accel-Redirect`; un rango responde 206; ETag vuelve a autorizar | `P server/tests/django/test_visor_acceso.py -q` |
| T8 | `web-viewer/visor.html`, `src/visor-datos/`, `package.json`, `vite.config.ts` | Nube e IFC: navegar, medir, cortar y ver propiedades; 0 dibujos en reposo | `V` |
| T9 | CSP del visor y E2E compilado bajo `prod` | 0 violaciones de CSP; flujo a 1280 y 360 px; axe limpio | `pixi run e2e-gestion`; CI |

**Dependencias:** T0 → T3; T1 → T2 → {T3, T4, T5}; T5 → T6 → T7; {T2, T0} → T8; {T7, T8} → T9.

**Controles negativos**
- `../`, un archivo fuera del manifiesto o un paquete de otro proyecto: 404.
- Si el servidor ignora el rango y responde 200, el visor muestra error. El lector actual no lo comprueba [H] y dibujaría datos falsos.
- Un byte alterado, un punto omitido o un origen corrido 2 mm: falla la prueba.
- Un IFC con `IfcMapConversion` no cambia la georreferencia: es solo una sugerencia.
- Una nube comprimida con Brotli se rechaza al publicar.

**Coordenadas:** sí hay efecto: un origen por nodo o tesela y la escala de m a mm. `geo-core` y `reglas.py` **no cambian**.
**Cierre:** `/verificar-cambios`, `reviewer`, capturas revisadas por Opus, `docs/INFORME_ENCARGO42.md` y `knowledge/ESTADO.md`.

**Ajustes a las fichas aprobadas**
- **36 T4 y T5:** nginx con ubicación `internal` y sin compresión para `octree.bin`. Se respalda la base; los paquetes se conservan también en la oficina y `visor verificar` comprueba la copia repuesta.
- **36, nueva T2b:** en `prod`, las rutas de Documentos responden 404 hasta el 37 (D3).

## Precisiones para T5 a T7 (mandan sobre lo anterior)

## 2. Precisiones para 42 T5 a T7
**T5 y T6 pueden partir ya.** La parte de T7 que toca `web-viewer` espera T8f.

#### Cambios respecto de la ficha 42
- **No se toca `topografia/models.py`.** `Levantamiento` no admite E57 ni IFC, y el hito 1 no usa su marco. Todo vive en la app `visor`.
- **Publican Coordinador, Dirección y Topógrafo**, con la acción existente `topo.subir`. El Modelador queda fuera por ahora: así no hace falta otro cambio de permisos.
- La sección se llama **«Archivos 3D»**, no «Visor 3D».

#### T5. Modelo y permisos
**Archivos:** `server/visor/{__init__,apps,models,servicios}.py`, `server/visor/migrations/0001_initial.py`, `server/accounts/roles.py`, `server/config/settings/base.py`

| Modelo | Campos y reglas |
|---|---|
| `Carpeta` | Proyecto, carpeta superior y nombre. Nombre único en su nivel, sin distinguir mayúsculas, **también en la raíz**. La superior no cambia, así que no hay ciclos. Máximo 5 niveles [propuesta operativa] |
| `ArchivoVisor` | Proyecto, carpeta, nombre y tipo NUBE o IFC. Nombre único en la carpeta |
| `PaqueteVisor` | Archivo, versión, UUID, manifiesto, SHA del manifiesto, autor, fecha y estado: PUBLICADO, RETIRADO o DAÑADO. Solo cambia el estado; no se borra |

- `"visor.ver"` = los mismos roles de `topo.ver`. **Aprobado por el usuario.**
- `PAQUETES_DIR` desde `JEJ_PAQUETES_DIR`; en local, `.local/paquetes`.

**Criterio:** carpeta y archivo de proyectos distintos no se combinan; matriz probada rol por rol.
**Prueba:** `P server/tests/django/test_visor_modelo.py -q`

#### T6. Comandos
**Archivos:** `server/visor/management/commands/visor.py` y sus `__init__.py`, `server/visor/publicacion.py`

```text
visor carpeta  --proyecto X --ruta "02 Nubes/Patio" --usuario U
visor publicar <carpeta del paquete> --proyecto X --carpeta "02 Nubes" --nombre "Patio norte" --usuario U [--nueva-version]
visor retirar  --archivo N --version V --motivo "…" --usuario U
visor verificar [--proyecto X]
```

**Publicar, en este orden:**
1. Valida persona, rol, contrato y lo que el esquema delega al comando (`$comment` de `viewer-package-1`).
2. Rechaza enlaces simbólicos, archivos no declarados y rutas fuera de la carpeta.
3. Copia a `<PAQUETES_DIR>/.parcial-<uuid>` y verifica tamaño y SHA **de la copia**.
4. Renombra a `<PAQUETES_DIR>/<uuid>/`, con el mismo reintento aprobado para T3 y T4.
5. Registra en base y auditoría. Si falla, retira solo la carpeta que acaba de crear.

- Si el nombre ya existe, exige `--nueva-version`.
- Con `JEJ_ENTORNO=PRODUCCION` rechaza paquetes FIXTURE. Con PRUEBA, un paquete real exige `--confirmo-datos-reales`.
- `verificar` marca DAÑADO, lista carpetas sin registro sin borrarlas y termina en 1 si hay problemas.

**Prueba:** `P server/tests/django/test_visor_publicar.py -q`

#### T7. Pantallas y entrega
**Archivos:** `server/visor/{urls,vistas,entrega}.py`, `server/visor/templates/visor/{lista,pagina}.html`, `server/config/urls.py`, `server/core/modulos.py`, `scripts/sync_estaticos.py`, `web-viewer/{visor.html,vite.config.ts}`, `web-viewer/src/visor-datos/{armazon,main}.ts`

| Ruta bajo `/proyectos/<codigo>/` | Nombre | Respuesta |
|---|---|---|
| `visor/?carpeta=N` | `visor:visor` | Lista |
| `visor/<archivo>/?version=V` | `visor:abrir` | Página; sin versión, la última publicada |
| `visor/datos/<uuid>/<ruta>` | `visor:datos` | Datos |

**Entrega de datos**
- Sin sesión: **401**, nunca redirección. También si falta cambiar la clave o el segundo factor. El 35 debe tratar esta ruta como API.
- No miembro, Mandante, otro proyecto, retirado o ruta fuera del manifiesto: 404 idéntico. Dañado: 409.
- La ruta se busca **exacta** en el manifiesto; no se arma desde lo recibido.
- Local: un rango `bytes=a-b` da 206; rangos múltiples o inválidos, 416. Producción: `X-Accel-Redirect`.
- `Cache-Control: private, no-cache`, `ETag` y `nosniff`; sin compresión. Un 304 se da **después** de autorizar.
- Número fijo de consultas por petición, con tope de 5 en la prueba.

**Página**
- Usa los atributos que ya lee el código: `data-base`, `data-volver`, `data-carpeta`, `data-nombre`, `data-usuario` y `data-ingreso`.
- El armazón HTML pasa a `armazon.ts`. Así Django y Vite entregan solo `<div id="visor" …>` y no hay dos copias que se separen.
- Vite genera su manifiesto y `sync_estaticos.py` copia el compilado a `static_gen/visor/`. Si falta: «El visor no está instalado.» y 503.

**Lista**
- Carpetas a la izquierda, 240 px; a 360 px, arriba.
- Columnas: Nombre, Tipo, Tamaño, Georreferencia, Versión, Publicado y «Abrir».
- Georreferencia: «Sin declarar».
- Proyecto vacío: «Todavía no hay archivos publicados.»

**Criterio:** flujo ingresar → carpeta → abrir → volver a la misma fila, a 1280 y 360 px.
**Prueba:** `P server/tests/django/test_visor_acceso.py server/tests/django/test_barra_lateral.py -q; pixi run test-visor; pixi run e2e-gestion`

**Para el 36:** ubicación `internal` de nginx hacia `PAQUETES_DIR`, respaldo de esa carpeta o su copia de oficina, y registros sin parámetros.

---

## T8: página del visor, tolerancia IFC y revisión de T3

> Ficha T8/T4/T3 de Opus 5.6. APROBADOS por el usuario (2026-12-28): maqueta, paquetes (3d-tiles-renderer, pye57, pyquaternion) y tolerancia IFC de 1 mm (opción A).

claude-opus-5-6

## E42: diseño del visor (T8), tolerancia IFC (T4) y revisión de T3 (2026-12-28)

Solo leí código y documentación. **No abrí la maqueta en un navegador.** Interpreté «inclusión» como accesibilidad: teclado, táctil y lector de pantalla.

### 1. Resumen
- **T8:** página propia con barra superior, barra de herramientas, escena, un panel y la línea de marco. Puede partir cuando el usuario vea la maqueta.
- **T4:** recomiendo **1 mm y 20°**. Decide el usuario.
- **T3:** los dos criterios se aceptan. **El de ruido necesita un aviso con cantidades**, porque hoy se publica como «0 inválidos» sin explicar nada.

---

### 2. Ficha T8: página del visor

#### Disposición

| Zona | 1280 × 800 | 360 px |
|---|---|---|
| Cabecera | 44 px: «‹ 02 Nubes», nombre, tipo y usuario | 48 px: «‹» y nombre |
| Herramientas | Barra de 40 px, arriba | Barra inferior de 56 px con ícono y texto |
| Escena | 960 × 688 px con panel: **64,5 %**. Sin panel: **86 %** [E] | Todo el espacio libre |
| Panel | 320 px a la derecha; se puede cerrar | Hoja inferior, hasta la mitad de la pantalla |
| Línea de marco | 28 px, siempre visible | Una línea: «Georreferencia: pendiente»; al tocarla abre Información |

Cumple los mínimos del diseño D (62 % y 82 %). Usa la paleta D2, que el ADR 0046 mantiene para el visor.

#### Herramientas

| Grupo | Acciones | Tecla, con foco en la escena |
|---|---|---|
| Ver | Encuadrar, Planta, Frontal, Lateral, Isométrica, Perspectiva/Paralela | `Z` `1` `2` `3` `0` `P` |
| Mover | Girar, desplazar, acercar | Flechas; Mayús + flechas; `+` y `-` |
| Medir | Dos puntos; varias mediciones | `M` |
| Cortar | Caja con seis valores, «Aplicar», «Restablecer» y «Apagar» | Botón |
| Enfocar | Elemento elegido (solo IFC) | `F` |
| Cancelar | Medición en curso; después, selección | `Esc` |

En táctil: un dedo gira, dos desplazan y acercan, y un toque elige. `CadNav` hoy sigue un solo puntero [H], así que el gesto de dos dedos es código nuevo.

#### Panel
Cuatro pestañas. Al usar una herramienta se abre la suya.

| Pestaña | Nube | IFC |
|---|---|---|
| **Primera** | «Vista»: Color, Intensidad o Altura; tamaño de punto; leyenda | «Elemento»: buscador y propiedades |
| **Medir** | Tabla M1, M2… con distancia, horizontal, ΔX, ΔY, ΔZ; «Copiar» y «Borrar» | Igual |
| **Corte** | Seis valores en metros locales | Igual |
| **Información** | Original, SHA-256, puntos, precisión y «Qué no demuestra» | Además, elementos no mostrados |

- **Color** e **Intensidad** solo aparecen si el paquete los trae. **Altura** existe siempre.
- **Coordenadas:** «X, Y, Z locales (m)», desde el origen del paquete. Nunca E/N mientras no haya declaración.
- **Medición en nube:** elige siempre un punto real. Si falta detalle, avisa: «Puede haber más puntos por cargar».
- **Medición en IFC:** en superficies curvas avisa la tolerancia de triangulación.
- «Las mediciones no se guardan al salir.» queda escrito en la pestaña.

#### Selección y propiedades IFC
1. Un clic sin arrastre (menos de 5 px) elige el elemento y lo resalta.
2. Se ve de inmediato nombre, clase y GlobalId, desde `elementos.json`.
3. Las propiedades se descargan por bloque, con «Cargando propiedades…». Si fallan, hay «Reintentar» y la selección se conserva.
4. Un valor ausente se muestra «sin dato». Una unidad ausente, «unidad no declarada».
5. **Sin mouse:** el buscador encuentra por nombre, clase o GlobalId, muestra hasta 50 resultados y se maneja con teclado.

Ocultar o aislar elementos queda fuera de esta versión.

#### Estados

| Estado | Qué ve la persona |
|---|---|
| Abriendo | «Abriendo <nombre>…» en la escena, y «Volver» |
| Cargando detalle | «Cargando detalle…» en la barra; ya se puede navegar |
| Respuesta sin rango (200) o de tamaño distinto | «No se pudo leer la nube correctamente. No se muestran datos.» y «Reintentar» |
| Falla de verificación (409) | «Este archivo no pasó la verificación. Avise a quien lo publicó.» Sin «Reintentar» |
| Sin acceso o retirado (404) | «Este archivo no está disponible.» y «Volver a Archivos 3D» |
| Sesión vencida (401) | «Su sesión venció.» e «Ingresar», con retorno a este archivo. Se detienen las descargas |
| Sin conexión o error del servidor | «Se perdió la conexión.» y «Reintentar»; lo cargado sigue visible |
| Sin WebGL | «Este navegador no puede mostrar 3D.» y «Volver» |
| Sin georreferencia | Aviso permanente en la línea de marco; **no bloquea** |
| El archivo trae un sistema de coordenadas | En Información: «El archivo trae un sistema de coordenadas. No se usa hasta que una persona lo declare.» |
| Elementos con falla | En la barra: «3 elementos no se pudieron mostrar», que abre la lista |
| Huecos y espacios | Solo en Información, con su cantidad |
| Archivo de prueba | Etiqueta FIXTURE junto al nombre |

Los errores usan `role="alert"`; las cargas, `role="status"`, sin anunciar cada porcentaje.

#### Volver a la carpeta
«‹ 02 Nubes» es un enlace normal a la carpeta, con la fila del archivo enfocada. «Atrás» del navegador hace lo mismo. No pide confirmación.

#### Cómo recibe la página el paquete
Django entregará los datos en la plantilla (T7). **La página no acepta direcciones desde la URL en producción.**

(La maqueta está en el archivo .html adjunto.)
- Lee `<data-base>paquete.json` y luego la `entrada` que indica el manifiesto.
- `data-base` debe ser del mismo origen y terminar en `/`. Si no, no descarga nada.
- **Antes de T7:** en desarrollo, `visor.html?paquete=<carpeta>` lee `datos_locales/visor_paquetes/<carpeta>/`. Acepta solo letras, números, guion y guion bajo. Vite responde 206 a los rangos. Esta vía se elimina del código compilado.
- **Requisito para T7:** las rutas de datos responden **401** sin sesión. Un 302 al ingreso entregaría HTML con código 200.

#### Tareas

| T | Archivos en `web-viewer/` | Criterio medible |
|---|---|---|
| **T8a** Comprobación | `src/visor-datos/{config,manifiesto,fuente,nube}.ts`, `package.json`, `docs/VERSIONES.md` | Nube en la `Escena` real: profundidad logarítmica, corte, cámara paralela y escala m → mm. **Si algo falla, detenerse y volver a Opus** |
| **T8b** Página | `visor.html`, `src/visor-datos/{main,estados}.ts`, `visor-datos.css`, `vite.config.ts` | Disposición y todos los estados; `app.ts` sin cambios |
| **T8c** Navegar, medir y cortar | `src/visor-datos/{navegar,tactil,medida,corte}.ts` | Punto conocido a ≤ 0,01 mm en CPU; no se eligen puntos cortados; 0 dibujos en reposo |
| **T8d** IFC | `src/visor-datos/{ifc,elementos}.ts` | Clic y buscador llevan al mismo elemento; propiedades por bloque |
| **T8e** Panel y accesibilidad | `src/visor-datos/{panel,rampa}.ts`, `src/ui/tokens.css`, `docs/ux/GLOSARIO_UI.md` | axe limpio; 1280 y 360 px; zoom 200 %; flujo por teclado, salvo elegir un punto exacto |

**Dependencias:** T8a → T8b → {T8c, T8d} → T8e. T8d usa los paquetes de T4 o fixtures equivalentes.
**Comando:** `pixi run lint; pixi run test-visor; pixi run e2e-visor`

**Definiciones técnicas**
- **Color de 8 bits:** algunos LAS guardan 0 a 255 en un campo de 16 bits y se verían casi negros. Si el máximo de `rgb` en `metadata.json` es ≤ 255, el visor multiplica por 257 **solo al mostrar**. Los datos no cambian.
- **Acercamiento:** `CadNav` limita la distancia a 5 km [H], pero una nube puede medir 8,19 km. El límite debe depender del tamaño del paquete, sin cambiar el visor actual.
- **Rueda del mouse:** hoy busca un punto en cada giro. En nubes se reutiliza el último punto por 200 ms [propuesta], y se mide el tiempo con 2 millones de puntos.
- **Rampa de altura:** cinco tokens nuevos en `tokens.css`, con leyenda en metros.

**Controles negativos:** 200 en vez de 206; `Content-Range` con otro total; `data-base` externo; `?paquete=../x`; `?paquete=` en la versión compilada; nombre IFC con HTML; `metadata.scale` distinto de 2⁻¹⁷; número de elemento inexistente.

**Coordenadas:** se usa `geo-core` sin cambios. La matriz m → mm se prueba con un origen corrido 2 mm, que debe fallar.

#### Maqueta
Guárdela como `maqueta_visor.html` y ábrala. La barra amarilla es solo para revisar.

(La maqueta está en el archivo .html adjunto.)

---

### 3. T4: precisión de las curvas del IFC

**En simple:** el visor dibuja tubos y curvas con caras planas. Más caras se ven mejor y miden mejor, pero el archivo pesa más. Las caras planas no se afectan.

| Opción | Desviación pedida | Resultado aproximado [E] | Fuente |
|---|---|---|---|
| **A. Detallada (recomendada)** | **1 mm y 20°** | Tubo de 1 m de diámetro: unas 50 caras | 1 mm: [valor de IfcOpenShell 0.8](https://raw.githubusercontent.com/IfcOpenShell/IfcOpenShell/v0.8.0/src/ifcgeom/ConversionSettings.h). 20°: rango de 12° a 20° de [Open CASCADE](https://occt3d.com/dev/doc/overview/html/occt_user_guides__mesh.html) |
| **B. Liviana** | 4 mm y 20° | El mismo tubo: unas 25 caras | 4 mm: Open CASCADE lo considera suficiente «for most tasks» |

**Recomiendo A.** En tuberías pequeñas ambas casi no se diferencian, porque manda el ángulo. Si un IFC piloto resulta demasiado pesado, se evalúa B con datos reales.

**Pregunta para el usuario:** «¿Acepta que las superficies curvas puedan diferir hasta 1 mm del modelo original en el visor?»

**Para Sonnet**
- Declarar `tolerancia_lineal` = 0,001 m y `tolerancia_angular` = 0,3490658503988659 rad en `parametros`. Son argumentos obligatorios, sin valor por defecto.
- **Fuente:** «Decisión del usuario, <fecha>», más la referencia de la tabla. En pruebas, `FIXTURE`.
- Medir la desviación real con cilindros sintéticos de 0,1 y 1 m de diámetro. Si supera 1 mm, detenerse.
- **Negativo:** con 10 mm de tolerancia, la misma prueba debe fallar.

---

### 4. Revisión de los criterios de T3

#### Color e intensidad: **aceptado**
Si todos los valores son cero, no hay información útil que ofrecer.
- Una nube con color real todo negro se mostrará sin color. Es un caso extremo aceptable.
- **Prueba que falta:** un solo punto con valor distinto de cero, ubicado en el último bloque, debe conservar el atributo.
- El problema del color de 8 bits se resuelve en T8, sin tocar los datos.

#### Ruido y retenidos: **aceptado publicarlos, con aviso obligatorio**
- **Por qué publicarlos:** el conteo debe ser comprobable y la plataforma no borra puntos por su cuenta.
- **Por qué avisar:** la marca «retenido» se reserva para puntos que [no pueden interpretarse como superficie válida](https://www.usgs.gov/ngp-standards-and-specifications/restrict-use-las-withheld-bit-flag). El visor no puede distinguirlos, porque su lector no lee clasificación ni marcas.

**Corrección en `worker/jej_worker/preparar/nube.py` y `server/tests/topo/test_preparar_nube.py`**
1. Contar por separado las clases 7 y 18 (ruido) y los puntos retenidos.
2. Si hay alguno, agregar a `que_no_demuestra`: «No separa el ruido: incluye n puntos clasificados como ruido y m marcados como retenidos en el original.» Un punto puede estar en ambos grupos.
3. Si no se pueden leer las marcas, decir «No se pudo comprobar si hay puntos retenidos». **Nunca informar cero.**
4. Probar formatos de punto 1 y 6, porque guardan la marca de manera distinta. Cómo la expone nuestro PDAL es NV.

**No requiere cambiar el contrato.** «Válidos» sigue significando «legibles». La pantalla dirá «Puntos», no «Puntos válidos».

---

### 5. Qué decide el usuario
1. **Maqueta:** ¿aprueba esta disposición? Bloquea T8b en adelante.
2. **Curvas IFC:** opción A o B. Bloquea paquetes IFC reales; T4 puede avanzar con FIXTURE.

**Sonnet puede avanzar ahora con:** la corrección de T3, T4 con FIXTURE y T8a, que es técnica y no fija el diseño.

## T8f: correcciones del visor

> Ficha T8f de Opus 5.6 (correcciones sobre la maqueta aprobada). Indicador de ejes XYZ PENDIENTE de decisión del usuario.

claude-opus-5-6

## Ficha T8f: correcciones del visor (Opus 5.6, 2026-12-28, rama del árbol `e42`)

**La disposición corresponde a la maqueta. Faltan estas correcciones antes de cerrar T8.** Revisé los dos mosaicos, tres capturas a tamaño completo y el código de la página. No ejecuté pruebas.

### 1. Hallazgos
Además de sus observaciones, encontré estos problemas en el código [H]:

| # | Problema | Dónde |
|---|---|---|
| A | **Con un corte activo, «Cortar» no lo indica.** Se podría creer que faltan datos | `main.ts:200` |
| B | «No se pudieron mostrar» cuenta también `SIN_TRIANGULOS` (ejes y anotaciones) | `main.ts:211`, `panel.ts:137` |
| C | A 360 px, «Georreferencia: pendiente» abre Información, pero ahí no aparecen georreferencia, marco, EPSG ni datum | `panel.ts:131` |
| D | Al copiar se rehace la pestaña: se pierde el foco del teclado | `main.ts:130-137` |
| E | Un IFC que falla temprano puede decir «la nube» | `main.ts:59` |
| F | «Cargando detalle…» se superpone a 360 px en **toda** carga, no solo en errores | `visor-datos.css:74` |

### 2. Tareas
Rutas relativas a `web-viewer/`, salvo T8f-5.

#### T8f-1. Errores y avisos
**Archivos:** `visor.html`, `src/visor-datos/{main,estados}.ts`, `visor-datos.css`
- **Error que bloquea** (todos menos «conexión» con datos ya visibles): se ocultan herramientas y panel, sin dejar franjas vacías. Quedan cabecera, mensaje y línea de marco. El foco pasa al primer botón del mensaje.
- Si la conexión falla **antes** de mostrar datos, también bloquea y ofrece «Reintentar» y «Volver».
- Tras cualquier falla, «Cargando detalle…» queda vacío.
- Texto único: «No se pudo leer el archivo correctamente. No se muestran datos.» Eliminar `esIfc`.
- Nuevo contenedor `#avisos`, hijo directo de `#visor`, para la carga y los elementos con falla. Desde 1200 px va a la derecha de la barra; bajo ese ancho, arriba a la izquierda de la escena.

**Criterio:** en los errores, 0 herramientas y 0 pestañas visibles. A 360 px, `#avisos` no se cruza con la línea de marco, ni cargando ni en error.

#### T8f-2. Barra y vistas
**Archivos:** `main.ts`, `visor-datos.css`, `src/ui/iconos.ts` si falta un ícono
- Hasta 40rem, la barra tiene cinco botones: **Encuadrar, Vistas, Medir, Cortar, Panel**. «Enfocar» queda solo en la pestaña Elemento.
- «Vistas» abre un grupo de dos columnas sobre la barra: Planta, Frontal, Lateral, Isométrica y Paralela.
  - Usa `aria-expanded`, sin `role="menu"`.
  - Se cierra al elegir, con Esc o al tocar fuera. Esc devuelve el foco a «Vistas».
  - Reutiliza los mismos botones, sin duplicarlos.
- «Perspectiva/Paralela» pasa a **«Paralela»**, con `aria-pressed` según `nav.esOrtografica`, también al usar la tecla `P`.
- «Cortar» queda marcado **mientras el corte esté activo**, con nombre accesible «Cortar, corte activo». Siempre abre la pestaña; se apaga desde ella.
- «Enfocar» se desactiva si no hay elemento elegido.

**Criterio:** a 360 × 720 y 640 × 400 se llega a las cinco vistas con toque y teclado; objetivos de 44 px. Con corte aplicado, la marca sigue al cambiar de pestaña y desaparece con «Apagar» y «Restablecer».

#### T8f-3. Encuadre al cambiar el espacio
**Archivos:** `main.ts`, `navegar.ts`, `visor-datos.css`
- A 360 px el panel tiene **alto fijo de 45vh**, para que la escena no salte entre pestañas.
- Tras el encuadre inicial, «Encuadrar» o «Enfocar», guardar la cámara y la caja encuadrada.
- Al cambiar el tamaño de la escena:
  - si la cámara sigue igual, volver a encuadrar esa caja;
  - si la persona la movió, **no tocarla**.
- Una vista predefinida conserva el modo automático si estaba activo.

**Criterio:** a 360 px, al abrir y cerrar el panel, las ocho esquinas de la caja quedan dentro de la escena y se recupera la cámara inicial. **Negativo:** después de girar, abrir el panel no cambia posición ni objetivo. En reposo, 0 dibujos.

#### T8f-4. Panel, medición y resalte
**Archivos:** `src/visor-datos/{panel,main,ifc}.ts`, `visor-datos.css`, `docs/ux/GLOSARIO_UI.md` (raíz del repo)
- **Mediciones:** reemplazar las seis columnas. Con miles de metros no caben en 320 px [E] y ΔZ quedaría oculto. Cada medición usa tres líneas:

```text
M1 · 140,981 m
Horizontal 140,967    ΔZ −2,021
ΔX 127,882            ΔY 59,311
```

- «Copiar» conserva todos los valores. «Copiar» y «Borrar» se desactivan si no hay mediciones.
- El mensaje de copia vive en un `role="status"` permanente. Copiar no rehace la pestaña ni mueve el foco.
- **Información** comienza con: «Georreferencia: pendiente de declarar», Marco, EPSG, Datum vertical y Unidad. Agregar «Último punto elegido (m locales)».
- **Omitidos:** la barra y «Con falla» cuentan solo `GEOMETRIA_FALLIDA`. Agregar la fila «Sin caras (ejes, anotaciones)» para `SIN_TRIANGULOS`, con lista separada.
- **Resalte IFC:** material naranja con luz y `flatShading`, más emisión parcial para que no se oscurezca. Debe distinguirse la forma.

| Texto | Decisión |
|---|---|
| «Copiado.» / «No se pudo copiar.» | Aceptado |
| «Elija el segundo punto.» | Aceptado |
| «Sin propiedades.» | «El archivo no trae propiedades para este elemento.» |
| «Haga clic en un elemento o búsquelo.» | «Elija un elemento en la escena o búsquelo.» |
| «1 elementos…», «1 resultados» | «1 elemento no se pudo mostrar», «1 resultado» |

**Criterio:** con −8.191,999 m no hay desplazamiento horizontal a 1280 ni a 360 px. Tras copiar, el foco sigue en «Copiar». Dos caras de distinta orientación de un elemento elegido tienen tonos distintos, y una cara plana mantiene un solo tono.

#### T8f-5. Concordancia en el preparador
**Archivos:** `worker/jej_worker/preparar/{ifc,nube,e57}.py` y sus pruebas en `server/tests/topo/`
- «1 elemento tiene partes sin color legible y se muestra en gris.»
- Revisar igual «1 punto clasificado», «1 marcado como retenido» y «1 escaneo no trae…».
- Probar con 1 y con 2. No editar paquetes ya generados: regenerar solo los FIXTURE.

### 3. Orden y verificación
T8f-1 → T8f-2 → T8f-3 → T8f-4. T8f-5 es independiente.

- **Visor:** `pixi run lint; pixi run test-visor; pixi run e2e-visor`
- **Preparador:** `pixi run -e geo pytest server/tests/topo -q` (forma exacta NV; usar la de T3 y T4)
- **Pruebas existentes:** actualizar solo los textos y nombres que esta ficha cambia. No relajar tolerancias ni axe.
- **Capturas:** repetir las 22 y agregar, a 360 px, «Vistas» abierto, cargando y conexión perdida; a 1280 px, corte activo visto desde otra pestaña; y 640 × 400 con «Vistas» abierto.

**Coordenadas, precisión y contratos:** sin cambios. No se tocan `contracts/`, `geo-core` ni `app.ts`.

### 4. Decisión del usuario
**¿Agregar un pequeño indicador de ejes X, Y, Z en una esquina de la escena?**
Hoy el corte pide valores en X, Y y Z, pero la pantalla no muestra hacia dónde va cada eje. No estaba en la maqueta aprobada.

- **A. Agregarlo (recomendado):** solo informativo, sin botones. También se vería en el celular.
- **B. Dejarlo como está:** la escena queda más limpia, pero hay que probar valores para orientarse.

No bloquea T8f. Las demás correcciones pueden partir ahora.

## Revisión de diseño de Opus (C1 a C6)

## Revisión visual del encargo 42

**Veredicto: el diseño corresponde a la maqueta y no veo adornos genéricos.** Antes de cerrar faltan las correcciones C1 a C6. C1 y C2 son las importantes.

Miré las 4 capturas de `archivos3d-*`, 14 de `capturas_visor_ejes` y el código. No abrí las de `capturas_visor_t8f` ni ejecuté pruebas.

### 1. Decisiones sobre lo que eligió el implementador

| # | Decisión |
|---|---|
| 1 | **Aceptado.** No se cambia de versión en silencio. Para volver a la anterior, se retira la dañada |
| 2 | **Aceptado, pero solo junto con C1.** Hoy una falla pasajera del disco deja paquetes dañados para siempre |
| 3 | **Aceptado** |
| 4 | **Aceptado con cambios de texto** (C3). Unidades decimales: sí |
| 5 | **Aceptado con ajustes** (C4) |
| 6 | **Aceptado.** El error debe decir el motivo (C3) |
| 7 | **Aceptado.** 24 px con mouse y 44 px en táctil. No vi la regla de los enlaces del Resumen en el CSS; `reviewer` debe confirmarla |

### 2. Correcciones, en orden
Rutas relativas a la raíz del repo.

#### C1. `verificar` no debe marcar DAÑADO si no pudo leer
**Archivos:** `server/visor/publicacion.py` (281-324), `server/tests/django/test_visor_publicar.py`

- **Problema [H]:** si `PAQUETES_DIR` no está disponible, cada paquete da «falta la carpeta» y queda DAÑADO sin retorno. Un `OSError` de lectura produce lo mismo.
- Si la raíz no existe, o está vacía habiendo paquetes registrados: terminar en 1 con «No se pudo acceder a la carpeta de paquetes. No se marcó nada.»
- Ante un `OSError` en un paquete: informar «no se pudo leer», terminar en 1 y **no cambiar su estado**.
- Se sigue marcando DAÑADO por archivo faltante, sobrante, enlace o SHA distinto.
- Si ya está DAÑADO, agregar: «Retire esta versión o publique una nueva.»

**Criterio:** con la raíz ausente, vacía o con `OSError`, hay 0 cambios de estado y 0 registros de auditoría. **Negativo:** un byte alterado sí marca DAÑADO.

#### C2. La nube debe verse mientras carga
**Archivos:** `web-viewer/src/visor-datos/{modelo,nube,ifc,main}.ts`

- **Problema [H]:** «Abriendo…» tapa la escena hasta que termina toda la carga (`main.ts:324`). La ficha pide poder navegar durante «Cargando detalle…».
- Agregar `hayDatos` a `Modelo`: verdadero cuando ya hay algo dibujado.
- Ocultar «Abriendo…» y fijar `visible = true` cuando `hayDatos` sea verdadero.
- «Cargando detalle…» aparece solo después de ese momento. Hoy se muestran ambos mensajes a la vez.

**Criterio:** con un nodo retenido, `#estado` está oculto, se puede girar y se lee «Cargando detalle…». Si ahí se corta la conexión, los datos siguen visibles.

#### C3. Marca y textos
**Archivos:** `web-viewer/visor.html`, `web-viewer/src/visor-datos/{main,panel}.ts`, `server/visor/{vistas,models}.py`, `server/visor/templates/visor/{lista,pagina}.html`, `docs/ux/GLOSARIO_UI.md`

- **Título de la pestaña:** `main.ts:103` reemplaza el correcto por «Visor J.E.J.». Usar «<nombre> · Levantamiento Digital», y «Levantamiento Digital» en `visor.html`.
- **Tipo en la lista:** «Nube LAZ» o «Modelo IFC», igual que en el visor.
- **Columna «Tamaño»:** pasa a «Tamaño del original».
- **FIXTURE en la lista:** etiqueta con borde, como en el visor. Hoy parece parte del nombre.
- **Versión:** agregar `data-version` y la fila «Versión» en Información. Hoy, al abrir con `?version=`, no se sabe cuál se está viendo.
- **Nombre no válido:** «Use entre 1 y 100 caracteres, sin barras ni espacios al inicio o al final.» Si es «.», «..» o tiene caracteres de control: «Ese nombre no se puede usar.»
- **Glosario:** agregar Carpetas, Nube, Modelo, Abrir, Versión y Tamaño del original.

**Criterio:** 0 apariciones de «Visor J.E.J.» en la página del visor; el título es el mismo antes y después de cargar.

#### C4. Lista en pantallas medianas y angostas
**Archivo:** `server/core/static/ui/gestion.css` (2433-2498)

- **Hasta 64rem:** carpetas arriba. Con barra lateral y carpetas quedan unos 530 px para siete columnas [E], y «Abrir» puede quedar fuera de la vista.
- **Hasta 40rem:**
  - «Abrir» y cada carpeta miden al menos 44 px de alto. Aplicar lo mismo con `pointer: coarse`.
  - La lista de carpetas tiene un alto máximo de 11rem, con desplazamiento propio.
  - La marca de «volver a la misma fila» rodea el bloque completo. Hoy la regla dibuja líneas en cada dato [H, por código].
- **Tipografía:** los rótulos «Tamaño» y «Versión» usan la fuente de interfaz, en el encabezado y a 360 px. Solo los valores van en monoespaciada.

**Criterio:** a 1024 px, «Abrir» se ve sin desplazar la tabla. A 360 px, la fila de retorno tiene un solo contorno.

#### C5. Detalles del visor
**Archivos:** `web-viewer/src/visor-datos/{visor-datos.css,panel.ts}`

- **Resultados del buscador:** quedan corridos 16 px porque `#secciones ul` gana sobre `.resultados`. Usar `#secciones .resultados { padding: 0 }`.
- **Buscador:** rótulo visible «Buscar elemento». Hoy solo hay un texto que desaparece al escribir.
- **Tablas del panel:** primera columna fija de 40 %, para que Identificación y propiedades queden alineadas.
- **Mensajes:** quitar el margen superior del primer párrafo de `#estado`; hoy sobra espacio arriba.
- **«Vistas»:** columnas `repeat(auto-fit, minmax(9rem, 1fr))`. A 640 × 400 el grupo tapa casi la mitad de la escena.
- **«‹» a 360 px:** sin subrayado, conservando el foco visible.

**Criterio:** campo y resultados comparten borde izquierdo. «Vistas» usa dos columnas a 360 px y como máximo dos filas a 640 px.

#### C6. Capturas que faltan
**Archivo:** `web-viewer/e2e-gestion/archivos-3d.spec.ts`

- **Lista, a 1280 y 360 px:** archivo dañado, tres niveles de carpetas, nombre de 100 caracteres, carpeta vacía, proyecto vacío y retorno a la fila.
- **Lista a 1024 px**, y tema oscuro a 1280 y 360 px.
- **Visor:** carga parcial (C2) y falla de verificación.

**Criterio:** axe sin faltas graves ni críticas y sin desborde horizontal en todas.

### 3. Verificación
C1 es independiente. El resto sigue el orden C2 → C3 → C4 → C5 → C6.

```text
pixi run lint
pixi run --frozen python -m pytest server/tests/django/test_visor_publicar.py server/tests/django/test_visor_modelo.py server/tests/django/test_visor_acceso.py -q
pixi run test-visor
pixi run build-visor
pixi run e2e-visor
pixi run e2e-gestion
```

Antes de `e2e-gestion`, ejecutar `sync-estaticos` para usar el visor recién compilado. Al final, `/verificar-cambios` y `reviewer`.

- **Coordenadas, unidades, precisión y contratos:** sin cambios.
- **Prototipo v3:** no aplicar nada de él. La cabecera del visor queda sin logo, como en la maqueta aprobada.
- **Decisiones del usuario:** ninguna pendiente en esta revisión.
