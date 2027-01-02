# Informe del encargo 66: adenda 2 (unidad, organizar y centro del proyecto)

Fecha: 2026-12-31. Rama local `encargo-66-cargar-proyecto`, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`; revisión con el subagente `reviewer`. Ficha: material de trabajo fuera del repositorio; decisión en la enmienda de ADR 0055.

Alcance de este informe: la fusión de `encargo-66-copia` (copia de originales, T12/T13) y las etapas A, B y C de la adenda 2. No incluye la adenda 3, T9 ni el parche de PotreeConverter.

## Qué cambió
- **A.** `Project.unidad_nubes` y su fuente (`projects/0002`, sin inventar unidad a proyectos anteriores); obligatorias en SOFOS Viewer al crear, también por comando. La carga web ya no las pide y rechaza que se envíen. Publicar una nube exige el factor del proyecto. La preparación contrasta la unidad del LAS/LAZ/E57. Fijar, corregir y renombrar el proyecto, con auditoría.
- **B.** La carga guarda su carpeta y archivo por identificador (`visor/0007`). Mover o renombrar archivos, crear y renombrar carpetas, con formularios sin JavaScript.
- **C.** Archivos 3D pasa a ser «Proyecto»: encabezado, resumen filtrable, cargas, un botón principal y «Más» por archivo. Quien solo mira ve lo emitido a él. Aviso al agregar un Revisor.

## Coordenadas, unidades y precisión
Fórmula, grilla 2^-17 m y tolerancia sin cambios. Cambia de dónde sale el factor y se agregan rechazos. Control: mismo LAS y factor, mismo conteo y huella con y sin el contraste (`server/tests/topo/test_unidad_declarada.py`, entorno `geo`). No se tocan `contracts/`, `reglas.py`, `geo-core/` ni `pixi.*`.

## Pruebas ejecutadas (local, Windows)
- `ruff check`, `ruff format --check`, `lint_schemas` (0 hallazgos).
- `pytest -m "not e2e" server`: 3184 pasadas, 49 omitidas, 2 deseleccionadas (antes de las correcciones menores de la revisión). Después: `server/tests/django -k visor`, 186 pasadas.
- `pytest -m e2e`: 2 pasadas, 11 omitidas.
- `server/tests/viewer` con `config.settings.viewer_test`: 346 pasadas, 2 omitidas.
- Entorno `geo`: `test_unidad_declarada.py`, 14 pasadas.
- Vitest: 893 pasadas. `tsc --noEmit` sin salida. Playwright del visor (`playwright.viewer.config.ts`): 8 pasadas, con `node_modules` prestado de otro árbol.

Capturas a 1280 y 360 px (datos FIXTURE, fuera del repositorio): `_continuidad/capturas_producto/centro/`. Sin desborde horizontal; «Más» mide 54x44 px en teléfono.

## No probado
PostgreSQL (bloqueos y concurrencia reales), Linux, CI, E57 (el entorno `geo` local no trae `pye57`), migración sobre una base real con proyectos sin unidad, `pixi run e2e-visor` y `e2e-gestion` (la interfaz de la plataforma no cambió), y el servidor de instalación.

## Desviaciones e interpretaciones
- «Nueva versión» de un archivo que ya no está en su lugar se rechaza al crear la carga (la ficha no lo decía).
- «Requiere atención» suma cargas fallidas, originales sin copiar y archivos no disponibles.
- «Nueva carpeta» ofrece elegir «Dentro de», por defecto el primer nivel.
- La ruta superior del visor 3D y los enlaces de regreso dicen «Proyecto».
- El aviso al Revisor sale solo al agregar, no al invitar.

## Revisión de diseño de la adenda 2 (P1 y P2 aplicados)
- P1-1: fijar la unidad se rechaza si alguna nube publicada o no disponible está en otra. P1-2: una versión nueva sin archivo de destino falla y no crea nada. Las pruebas de ambos fallan sobre `e1eb43b`.
- P1-3: el nombre de la unidad sale del factor en una sola función. P1-4: barra de avance dibujada entera. P1-5: el proyecto abre en «Todas» y el Revisor sin emisiones lee un texto propio.
- P2-1 a P2-10 aplicados. P2-1 compara por identificador de carpeta.
- Sin migraciones nuevas ni cambios en `contracts/`, `reglas.py` o `geo-core`.

### Verificación tras la revisión
- `ruff check` y `format --check` limpios; `lint_schemas` 0; `tsc` sin salida; Vitest 893.
- `pytest -m "not e2e"`: 3183 pasan, 47 omitidas y 3 fallas (informe sin citar en el índice, corregido; dos de estáticos porque se quitó `node_modules` durante la corrida). `server/tests/docs` y `server/tests/ui` repetidas: 494 pasan, 3 omitidas.
- Visor: `tests/viewer` 354 pasan, 2 omitidas; geo 14. Playwright: los 8 casos pasan, repartidos en tres tandas; ninguna tanda completa en verde con la máquina saturada.
- Capturas 1280 y 360 en `_continuidad/capturas_producto/centro/`.

## Prueba intermitente `recorrido.spec.ts` (`bloqueados=0`)
- Causa reproducida una vez: faltaba `3d-tiles-renderer` en el `node_modules` usado y el guion del visor no cargaba. La intermitencia vista en otras corridas no quedó determinada.
- En una traza con la CPU al máximo, el primer pedido de `octree.bin` no salió dentro de los 30 s por defecto. La prueba ahora usa el mismo plazo de apertura que el resto (90 s), informa los errores de la página y espera la ruta del detalle antes de leer la URL. Comprueba lo mismo.
- Con la máquina saturada también fallaron dos mediciones ajenas a este cambio (cuadros en reposo de `inicio-templo` y rejilla de `Responder`); en tandas posteriores pasaron.

## Pendiente para Opus
1. «Requiere atención»: Inicio cuenta solo archivos no disponibles; el centro del proyecto suma además cargas fallidas y originales sin copiar. No se cambió.
2. Posible interbloqueo entre emitir y publicar o mover: se usa `FOR NO KEY UPDATE` sobre el proyecto; sin probar en PostgreSQL.
3. Revisión de las capturas.

Lista anterior a la revisión (rama del instalador; puede incluir puntos ya cubiertos por los P1 y P2):

1. Un proyecto anterior sin unidad permite fijar cualquiera aunque ya tenga nubes vigentes en otra.
2. Las cargas «Nueva versión» en curso al migrar quedan sin destino por identificador (no hay despliegue todavía).
3. El aviso de carga repetida compara la ruta en texto: tras renombrar una carpeta no detecta la gemela hasta publicar.
4. Posible interbloqueo entre emitir y publicar o mover: se usa `FOR NO KEY UPDATE` sobre el proyecto; sin probar en PostgreSQL.
5. «Unidad:» de un archivo por emitir muestra el nombre que trae el manifiesto (en los paquetes FIXTURE, «METRE»), no el del proyecto.
6. Revisión de las capturas.

---

# Encargo 66, T1 a T8: proyectos, subida, conversión y cola (2026-12-31)

Rama local, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`. Sección escrita después, a partir de la ficha y de
los commits; los conteos de cada tarea no se conservaron y valen los de las corridas posteriores de este informe.

| Tarea | Qué quedó | Commits |
|---|---|---|
| T1 | ADR 0055: carga web, proyectos desde la web, conversión en el servidor, copia nocturna y cuota | `f79fa01`, `9ce4be2`, `dfc03d4` |
| T2 | Administrador general; solo él aprueba, rechaza e invita; comandos para nombrar y quitar | `abc2d55`, `b087ddb` |
| T3 | Crear proyecto en la página, con sus membresías en una transacción auditada | `43275da` |
| T4 | `Carga` y `CargaArchivo`; con la carga web encendida y un ajuste ausente no inicia | `75a7fa4` |
| T5 | Subida reanudable por partes con huella; quien no es miembro recibe 404 | `942922f`, `3199dff` |
| T6 | Conversor aislado con plazo, cancelación y reserva de disco | `7c87545` |
| T7 | Cola: ordena, publica, vence, limpia y cierra la copia de originales | `d3ed7cd` |
| T8 | Página del proyecto y subida desde el navegador; correcciones de la revisión de diseño | `cee04e0` y siguientes |

- Coordenadas, unidades y precisión: T6 agrega a `preparar` dos parámetros opcionales (`nombre_origen`,
  `al_avanzar`); ningún cálculo cambia. No se tocan `contracts/`, `reglas.py` ni `geo-core/`.
- Límites: sin PostgreSQL, sin servidor real y sin Linux para la web y la cola.
---

# Encargo 66, T0: compuerta «PotreeConverter en Linux» (2026-12-31)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6, 2026-12-31. Rama `encargo-66-potree`; local, sin push ni PR, sin CI.
- **Resultado: compuerta cumplida en WSL2 con el parche de 4 líneas (`2.1.5+sofos.1`).** Al cierre de T0 faltaban el trabajo de CI y el ensayo en Ubuntu desechable (T11); ver «T11» más abajo.
- Efecto en coordenadas, unidades y precisión: ninguno en el cálculo. Cambia el binario que genera el octree (compilado en Linux); la comparación de conteo y huella por punto y la escala 2^-17 siguen igual. No cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: solo FIXTURE. No se usó el servidor.

## Compuerta (mismo ejecutable, SHA-256 `9b163c988b8024070c4d1978c767ddafd95417317fb29775893f001d61cf06d5`)
| Criterio fijado por el dueño | Resultado |
|---|---|
| 20 de 20 corridas de 20 M con 4 CPU | **20 de 20** con conteo y huella iguales |
| 5 de 5 corridas de 200 M con 12 GB y 400 % | **5 de 5** con conteo y huella iguales |

| Nube | Tope de memoria | Tiempo por corrida | RAM convertidor | Hilos | RAM Python | Disco máximo |
|---|---|---|---|---|---|---|
| 20 M | 10 GB | 157 a 223 s | 1,46 a 1,62 GB | 44 | 0,67 a 0,72 GB | 1,29 GB |
| 200 M | 12 GB | 28 a 46 min | 10,9 a 11,4 GB | 44 | 0,71 GB | 11,08 GB |

- Entorno: WSL2 Ubuntu 24.04 en un PC de oficina de 20 hilos, afinidad a CPU 4 a 7, cuota 400 %, sin swap, prioridad mínima y con otra carga pesada en el equipo. Los tiempos no son de referencia para el servidor. Topes comprobados en el cgroup.
- El tiempo y el disco son de `preparar` completo (no solo el convertidor). RAM y disco salen de muestreo cada 0,2 s: son mínimos. El disco incluye el original.
- El convertidor usa unos 44 hilos aunque tenga 4 CPU: no lee el límite.
- **Margen de memoria estrecho con 200 M:** hasta 11,4 GB del convertidor sobre un tope de 12 GB. No se comprobó nada sobre 200 M; ese es el máximo verificado.
- Las nubes FIXTURE son uniformes; una nube real puede usar más memoria o tiempo (NV).

## Cómo se llegó
1. **2.1.5 sin parche no compila en Linux.** `__debugbreak` es de MSVC y `Converter/src/indexer.cpp` tiene 4 asignaciones `std::string = json` ambiguas en C++23 (líneas 1301, 1319, 1400 y 1401). Fallan GCC 14.2, 14.3, 14.4, 15.3 y 16.2 y clang 18 y 20 sobre la misma libstdc++; en C++20 aparecen 20 errores. El PR 698 del autor solo resuelve `__debugbreak`.
2. **El binario oficial 2.1.2 no sirve de respaldo:** pasó las pruebas, pero en 1 de 4 corridas de 20 M el octree no coincidió con el origen. El control lo detectó y no se publicó nada. Causa no investigada (puede ser el issue 696, NV).
3. El dueño aprobó el parche mínimo sobre 2.1.5. La carrera del issue 696 no queda corregida por el parche: 25 corridas sin falla no la descartan, y la comprobación punto por punto sigue siendo obligatoria.

## Lo entregado
| Archivo | Qué hace |
|---|---|
| `pixi.toml`, `pixi.lock` | Entorno `conversion` (linux-64). `default`, `servidor`, `geo` y `s1b` sin cambios |
| `deploy/sofosviewer/instalacion/potree-2.1.5-linux.patch` | Las 4 líneas. `.gitattributes` marca `*.patch -text` porque la fuente usa CRLF |
| `deploy/sofosviewer/instalacion/compilar-potree` | Comprueba SHA-256 del parche y commit; `git apply --check` y `apply`; exige que solo cambie `indexer.cpp` con 4 líneas, antes y después de compilar; deja `version.txt` (`2.1.5+sofos.1`) y `PotreeConverter.sha256` |
| `server/tests/docs/test_compilar_potree.py` | Controles negativos: parche alterado, otro commit, quinta línea, otro archivo |
| `bench/medir_potree.py` | Medidor con el camino de producción; exige que el manifiesto declare la versión y el SHA-256 del ejecutable |
| `.github/workflows/ci.yml`, trabajo `conversion-linux` | Compila con el parche, controles, `pytest -k preparar` y una corrida de 20 M |
| `docs/PROCEDENCIA.md` | Origen, adaptación y licencia BSD-2-Clause |

La versión y el SHA-256 llegan al manifiesto del paquete por los parámetros de `preparar` (`version_convertidor`); el conversor (T6) debe leer `version.txt`.

Versiones de `conversion`: GCC 14.4, CMake 3.31 (el `brotli` incluido declara un mínimo que CMake 4 ya no admite), TBB 2023.2, PDAL 2.10.2, IfcOpenShell 0.8.5, pye57 0.6.0.

## Criterios de T0 de la ficha
| Criterio | Estado |
|---|---|
| (a) compila y `ldd` sin faltantes | Sí, con el parche |
| (b) pruebas reales de nube y E57 | 113 pasadas. Las de E57 usan un convertidor de prueba, no el real |
| (c) 20 M y 200 M coinciden | Sí (tabla de la compuerta) |
| (d) RAM, disco, tiempo e hilos, con y sin límite de CPU | Con límite: sí. Sin límite: solo 20 M en el diagnóstico previo (144 a 148 s, 44 hilos) |
| (e) otras resoluciones sin cambios | Sí |

## Para el ADR 0055
Registrado al fusionar, en la «Enmienda 2026-12-31 (compuerta T0)» de `docs/adr/0055-carga-web-y-conversion-en-servidor.md`:
1. El servidor convierte con PotreeConverter 2.1.5 compilado desde el commit `c2cb61843bf2b901e8e257874b1a6dcf67792fb2` más el parche de 4 líneas versionado; la versión declarada es `2.1.5+sofos.1` y cada manifiesto lleva el SHA-256 del ejecutable. Enmienda el ADR 0048 (2.1.5 de Windows en la oficina).
2. No se usa el binario Linux 2.1.2: produjo un octree distinto del original.
3. Límite inicial: 200 millones de puntos por nube, con 12 GB, 400 % y una conversión a la vez. Sobre eso, octree preparado.
4. La comparación de conteo y huella por punto y la escala 2^-17 son condición para publicar; si fallan, la carga queda «Falló» y no se publica. Reintentos automáticos: la decisión sigue abierta (hoy, ninguno).
5. Si la compuerta deja de cumplirse (CI o ensayo en Ubuntu), se instala con la conversión apagada y se admiten octree preparado e IFC.
6. Licencia BSD-2-Clause (anexo en ADR 0010); el binario no se redistribuye.

## Verificación local (Windows)
| Comando | Resultado |
|---|---|
| `lint-py` | Sin hallazgos |
| `pytest server/tests/docs` | 237 pasadas, 6 omitidas (4 necesitan el código compilado; en WSL pasaron las 6 del archivo) |
| `test-py`, `test-viewer`, `e2e` | 3078 / 177 / 2 pasadas, corridas antes del parche. La única falla (índice de informes) se corrigió. No se repitieron completas: después solo cambiaron el guion, el medidor, CI, documentos y pruebas de `server/tests/docs` |

Omitidos: `lint-ts`, Vitest y Playwright (no se tocó `web-viewer/`).

## NV
Al cierre de T0 (lo posterior está en «T11»): trabajo de CI (nunca ejecutado), ejecución en el servidor o en un Ubuntu nativo, nubes reales, nubes sobre 200 M, plazo máximo de conversión.

## Cómo correrlo
En Linux, desde la raíz del repositorio:

```bash
pixi install --locked -e conversion
pixi run --frozen -e conversion sh deploy/sofosviewer/instalacion/compilar-potree <carpeta nueva>
JEJ_POTREE_FUENTE=<carpeta>/fuente pixi run --frozen -e conversion pytest server/tests/docs/test_compilar_potree.py
JEJ_POTREECONVERTER=<carpeta>/build/PotreeConverter pixi run --frozen -e conversion pytest server/tests/topo -k preparar
# 200 M, una corrida (repetir 5 veces); necesita unos 15 GB de disco y 16 GB de RAM libres
systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=0 -p CPUQuota=400% \
  pixi run --frozen -e conversion python bench/medir_potree.py --convertidor <carpeta>/build/PotreeConverter \
  --version-convertidor "$(cat <carpeta>/build/version.txt)" --puntos 200000000 --corridas 1 --carpeta <carpeta nueva> --cpus 4-7
```

En CI, el trabajo `conversion-linux` corre en cada PR y en `main`. La nube de 200 M no está en CI: necesita un Ubuntu desechable.

---

# Encargo 66, T9: unidades systemd y guiones de instalación (2026-12-31)

Rama `encargo-66-instalador`, local, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`. No se instaló ni se conectó a ningún servidor.

## Qué cambió
- Unidades nuevas `sofosviewer-cola` y `sofosviewer-conversion` (usuario `sofosviewer-conv`, sin red, claves ni base; `OOMPolicy=continue`). La web escribe solo en `cargas/recibiendo`; las demás unidades no ven `cargas` ni `conversion`.
- `instalar carpetas` y `actualizar` crean las cuentas `sofosviewer-conv` y `sofosviewer-copia` y las carpetas. `copia/confirmadas` y `copia/conexion` son del grupo `sofosviewer-copia`: así el conversor, que comparte `sofosviewer-conv` para leer, no puede confirmar copias.
- `instalacion.env`: cuatro `CONVERSION_*` sin valor por defecto, con rechazo si no son menores que el conjunto o nombran CPU inexistentes. `/etc/sofosviewer.env`: variables de la carga web, con `JEJ_CONVERSION_NUBES=0` en T9 (`66cbc49` lo cambió a `1` tras el ensayo T11).
- `compilar` instala el entorno `conversion` y ejecuta `compilar-potree` en cada versión. `actualizar` y `revertir` detienen la cola y el conversor; `preflight` avisa de la memoria y de `AllowUsers`; `desinstalar` quita `authorized_keys` de la copia.

## Coordenadas, unidades y precisión
Sin efecto. No se tocan `contracts/`, `reglas.py`, `geo-core/` ni `web-viewer/`.

## Pruebas (local, Windows)
`server/tests/docs`: 378 pasadas, 7 omitidas; `ruff` sin hallazgos; `lint_schemas` 0. En WSL solo `sh -n`, `systemd-analyze verify` (sin las rutas instaladas) y `aislamiento.sh choques` con dobles.

## No probado al cerrar T9
Lo que T11 probó después está en «T11».

Instalación real, permisos entre usuarios, `install -m 2750/2770`, sandbox de systemd (`SystemCallFilter`, `AllowedCPUs`, `PrivateNetwork`), compilación dentro de `instalar programa`, conversión con `PROJ_DATA` sin activar pixi, `preflight` completo, entrada SSH de la copia y Tailscale SSH. No hay `shellcheck`.

## T9 (correcciones de Opus) y T10. Guías

- `instalar encender` termina con `restart` de web, nginx y, con carga web, cola y conversor; avisa antes si hay una
  conversión a medias. Prueba con dobles: cambia la reserva, repite `encender` y el «proceso» del conversor la tiene.
- `preflight`: `AllowUsers`/`AllowGroups` que excluye la copia es `AVISO`, no `FALTA`.
- `INSTALAR_VIEWER_PASOS.md` y `DESPLIEGUE_VIEWER.md`: paso 10 con `cuenta administrador` y proyecto en la página;
  primera instalación con `JEJ_CONVERSION_NUBES=0` (reemplazado por `1` en `66cbc49`); repetir `encender` tras cambios; compilación fallida; PostgreSQL
  fuera del tope; copia de originales en la sección 16; base nueva para pasar a `PRODUCCION`.
- Desviaciones: las guías usan `<cuenta>@<servidor>` y `PS C:\Users\<usuario>>` en vez de los nombres reales (regla de
  `DESPLIEGUE_VIEWER.md` §0: no escribir nombres reales en el repositorio). `ci.yml` y `RECORRIDO_VIEWER.md` no se tocan.
- NV: nada ejecutado en el servidor ni en el anfitrión; la sección 16 no se ha probado en equipos reales.
  `JEJ_IFC_ELEMENTOS_POR_BLOQUE` no tiene valor decidido registrado.

---

# Encargo 66, adenda 3: ver varios archivos juntos (2026-12-31)

Rama `encargo-66-cargar-proyecto` (fusiona `-instalador`, `-potree` y `-juntos`); local, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6. Decisión registrada: ADR 0056.

## Qué cambió
- **T-D1, sistema declarado:** nombre y fuente del sistema en el proyecto; respuesta «Sí» o «No, o no lo sé» por versión (obligatoria al subir si el proyecto tiene sistema), corrección con motivo y auditoría. Cambiar el sistema se bloquea mientras haya archivos o cargas declarados «Sí». Migraciones `projects/0003` y `visor/0008`.
- **T-D2, servidor:** `visor/juntos/?v=id:version`. Solo lo visible (Revisor, solo lo emitido), mismo 404 para el resto, hasta 4 archivos con 2 IFC (FIXTURE), sistema declarado, cajas dentro de 8.192 m y una apertura auditada por archivo. Bloque `visor-conjunto` en la página del visor.
- **T-D4, Proyecto:** casillas «Ver junto», botón «Ver juntos (n)» y motivo cuando un archivo no se puede ver junto.

## Coordenadas, unidades y precisión
Cada archivo se dibuja con su origen local; no se transforma ni se reproyecta nada. La coincidencia depende de lo que la persona declara, y la medida entre archivos lo dice. No cambian `contracts/`, `reglas.py` ni `geo-core/`.

## Pruebas (local, Windows, entorno `e41`)
| Comprobación | Resultado |
|---|---|
| `ruff check`, `ruff format --check`, `lint_schemas`, `tsc --noEmit` | Sin hallazgos |
| `pytest -m "not e2e" server` | 3241 pasadas, 51 omitidas |
| `pytest server/tests/viewer` (`viewer_test`) | 377 pasadas, 2 omitidas |
| `pytest -m e2e` | 2 pasadas, 11 omitidas |
| Vitest | 904 pasadas (43 archivos) |
| Playwright `visor-conjunto` y `visor-datos` | 97 pasadas |
| Playwright `e2e-viewer` (con `patio_paquetes` FIXTURE) | 8 pasadas |
| Playwright `e2e-gestion` | 313 pasadas |
| `pytest server/tests/docs` (tras las fusiones) | 381 pasadas, 7 omitidas |

Capturas 1280 y 360 px de la adenda 3 §8, con dos nubes sintéticas corridas: `_continuidad\capturas_producto\juntos\` (fuera del repositorio). Sin desplazamiento lateral ni errores de página.

## No probado
PostgreSQL; las pruebas Django en Linux (WSL no tiene Django instalado fuera de `pixi`); entorno `geo`; el resto de `e2e-visor` (visor v3, que no se tocó; la corrida completa se detuvo); teléfonos reales; CI.

## Para Opus
1. A 360 px la cabecera dice «4 archivos» aunque se cargan 2 (tope del teléfono). El nombre usa lo pedido, no lo cargado.
2. Con 4 archivos (el máximo) desaparece «Agregar» sin decir por qué.
3. El tope de 2 en teléfono lo aplica solo el navegador; el servidor admite 4.
4. En Proyecto conviven «Georreferencia: Pendiente de declarar» y el sistema declarado en Detalle: puede confundir.
5. Interpretaciones a confirmar: «Administrador» es el del proyecto y cambia el sistema sin motivo; no hay forma de borrarlo; un archivo dañado no se combina; una URL con un archivo repetido se rechaza.
6. Entró un cambio de `.github/workflows/ci.yml` con la fusión de `-potree` (trabajo `conversion-linux`); en la adenda 3 no se editó.
7. Revisión de diseño de las capturas.

---

# Encargo 66: revisión de «Ver juntos» y del revisor (2026-12-31)

Rama local, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`. Reemplaza los puntos «Para Opus» 1 a 4 de la
adenda 3.

## Aplicado
- **P1-1:** el bloqueo del sistema exige «Sí» y versión publicada o dañada en la misma versión. **P1-2:** el marco de
  referencia es el primer archivo que abre, también si falla el primero de la lista. **P1-3:** el aviso de memoria sale
  con un solo archivo. **P1-4:** «2 de 4 archivos» según lo abierto y, en teléfono, no se puede marcar un tercero.
- **P2:** columna «Sistema» con «Declarar», motivo obligatorio al corregir el sistema, aviso de separación cerrable,
  «Sistema declarado» en el panel, «Requiere atención» de Inicio con las cargas, y ajustes de texto y espaciado.
- **Revisor:** `1-mirar.ps1` tenía dos líneas pegadas y no llegaba a mostrar la máquina; `pyproj` faltaba en el entorno
  `conversion`; no se puede desactivar al único administrador general activo; el nombre en Windows no empieza con punto.

## Coordenadas, unidades y precisión
P1-2 cambia qué archivo da el marco cuando el primero no abre: antes los demás quedaban desplazados (40 m en la prueba
FIXTURE); ahora coinciden dentro de 0,01 mm. No cambian `contracts/`, `reglas.py` ni `geo-core/`.

## CI y fusión
`.github/workflows/ci.yml`: el trabajo `conversion-linux` suma `unidad_declarada` al filtro de pruebas, en un commit
aparte. El dueño aprobó el trabajo en el chat y el PR 55 se fusionó (`55b46c6`). Los 6 controles del PR, incluido
`conversion-linux`, terminaron en verde. El contenido fusionado es idéntico al ensayado (`git diff 66cbc49 55b46c6`
vacío).

## Pruebas (local, Windows)
| Comprobación | Resultado |
|---|---|
| `ruff check`, `ruff format --check`, `lint_schemas`, `tsc` | sin hallazgos |
| `pytest -m "not e2e" server` | 3246 pasadas, 51 omitidas |
| `pytest server/tests/viewer` (`viewer_test`) | 388 pasadas, 2 omitidas |
| `pytest -m e2e` | 2 pasadas, 11 omitidas |
| `test_unidad_declarada.py` (entorno `geo`) | 14 pasadas |
| Vitest | 907 pasadas |
| Playwright `e2e-visor`, completo | 638 pasadas |
| Playwright `e2e-viewer` (`patio_paquetes` FIXTURE) | 8 pasadas |

Capturas 1280 y 360 px regeneradas en `_continuidad/capturas_producto/juntos/`, sin desborde ni errores de página.

## No probado
PostgreSQL, Linux (el entorno `conversion` con `pyproj` solo se resolvió en el lock), CI, `e2e-gestion` en esta
tanda (pasó 313 antes de la revisión; los cambios posteriores son de SOFOS Viewer y de `desactivar`), teléfonos
reales y el permiso «proceso por lotes» de la cuenta de copia.

## Posterior (2027-01-01): clave de 10 y marca en el ingreso (rama `viewer-clave-10`)
Implementado con Sonnet 5.6 sobre fichas de Opus; sin push ni PR. Sin efecto en coordenadas, unidades, precisión ni contratos.
- Contraseña del viewer: mínimo 10 (decisión del dueño); la plataforma sigue en 15.
- Ingreso: encabezado SOFOS + «Viewer», «VIEWER» bajo la ilustración y sección Levantamiento Digital (ADR 0050, enmienda 2027-01-01). Prueba nueva `web-viewer/e2e-viewer/entrada-marca.spec.ts`.
- Desviación: el `margin-bottom` de la ficha no sube «Viewer» (la línea base flex de una imagen es su borde); se usa `top` de -16 y -12 px.
- Opus aprobó el diseño con una corrección (esquinas carmesí fijas al panel), aplicada. En Invitación, el aviso del segundo factor solo aparece si es obligatorio (viewer; la plantilla de la plataforma no se tocó).
- Estado final en Windows: `e2e-viewer` completo 14 pasadas; `server/tests/docs` 384 pasadas, 7 omitidas, con la consola en 65001.
- Con la consola en la página de códigos 850 fallan 7 casos de `test_hook_reviewer.py` (también en `main` limpio): el hook escribe su mensaje en esa codificación y la prueba lo lee como UTF-8. No se cambió el hook ni la prueba.
- No probado: Linux, CI, teléfonos reales.

---

# Encargo 66, T11: ensayo de instalación (2026-12-31)

Modelo ejecutor: `claude-sonnet-5-6`. Ubuntu 26.04 en WSL2, en una instancia desechable, con datos sintéticos. No se
instaló ni se conectó a ningún servidor. Esta sección transcribe los informes finales del ensayo; no se repitió al
documentarlo.

## Commits ensayados
| Tramo | Commits | Qué se probó |
|---|---|---|
| Primera pasada | `626d985`, actualizado a `a4f6b55` | A1 a A10, conversión y, con `a4f6b55`, fallas de memoria, plazo y disco y copia por SSH |
| Ensayo final | `3537f9c`, actualizado a `66cbc49` | Instalación, A1 a A10 y conversión con `3537f9c`; A8 actualiza a `66cbc49` |

`66cbc49` cambia las guías y `sofosviewer.env.ejemplo` (primera instalación con `JEJ_CONVERSION_NUBES=1`).

## A1 a A10 (ensayo final)
| Paso | Resultado | Evidencia |
|---|---|---|
| A1, preflight | Cumple | `APTO`, sin choques, hora sincronizada |
| A2, instalación | Cumple | Carpetas, programa, base, ajustes (con `projects.0003` y `visor.0008`) y encendido |
| A3, unidades | Cumple | `systemd-analyze verify` sin errores, 4 servicios activos sin reinicios, `/health/` correcto; el cambio de reserva 80 a 81 llega al conversor |
| A4, recorrido | Cumple | Sistema fijado; subir sin responder da 422; IFC, octree y nubes publicados, emitidos y abiertos por el Revisor, que recibe 403 al emitir, cargar o fijar el sistema |
| A4, «Ver juntos» | Cumple | Dos nubes con CRS: 200 para Administrador y Revisor; archivo declarado «No»: 422 con motivo; versión inexistente: 404 |
| A5, aislamiento | Cumple | El conversor no accede a red, base, archivos de entorno ni paquetes; escribe en `conversion/`; confirmar la copia retira el original |
| A6, reinicio | Cumple | Tras `wsl --terminate` vuelven los servicios y la carga en cola queda publicada |
| A7, respaldo | Cumple | Restaurado en una base de ensayo (28 tablas) |
| A8, actualizar | Cumple | `3537f9c` a `66cbc49` conserva los datos; SHA incorrecto y paquete alterado se rechazan. Solo cambiaba documentación: no ejercitó migraciones |
| A9, desinstalar | Cumple | Sin la frase exacta no hace nada; al confirmar conserva base, datos y versiones |
| A10, vecino | Cumple con salvedad | PostgreSQL y nginx vecinos sin reinicios; `comparar` marca `ABORTAR` solo por `ssh.service` (arrancado por la limpieza previa del ensayo) y `systemd-timedated` |

Límites usados: 16 GB y 500 % para el conjunto; 12 GB, 400 % y CPU 4 a 7 para la conversión.

## Conversión en las unidades reales (`JEJ_CONVERSION_NUBES=1`)
| Archivo | Resultado |
|---|---|
| LAS y LAZ con EPSG:32719 | Publicados |
| LAS, LAZ y E57 sin CRS | Publicados, 200.000 puntos cada uno |
| LAZ en pies, proyecto en metros | Rechazado; el motivo nombra las dos unidades |
| LAS geográfico (escala 1e-5) | Rechazado; el motivo dice que son coordenadas geográficas |
| LAS geográfico (escala 1e-7) | Rechazado antes, por el paso de coordenadas; el motivo no menciona los grados y los muestra como metros |
| LAZ truncado | «Falló la conversión.», sin más detalle; los servicios siguen activos |

## Fallas forzadas y copia (con `a4f6b55`)
| Caso | Resultado |
|---|---|
| Memoria (tope de 400 MB y 100 MB) | «La conversión se detuvo: probablemente faltó memoria.»; con 4 GB, «Reintentar» publica |
| Plazo (3 s) | «La conversión superó el plazo máximo.»; con 21600 s, «Reintentar» publica |
| Disco al cargar | 507, «No hay espacio suficiente en el servidor.»; no se crea la carga |
| Disco al convertir | «La conversión se detuvo para no llenar el disco del servidor.»; con espacio, «Reintentar» publica |
| Copia por SSH local (puerto 2222) | Órdenes ajenas, `sftp` y reenvío denegados; listar, leer y reanudar correctos; SHA falso deja `ATENCION` y conserva el original; SHA correcto deja `EN_OFICINA` y la cola lo borra; la revocación corta el acceso |

En las fallas de conversión la web, nginx, la cola y el conversor siguieron activos sin reinicios, no quedaron
carpetas ni procesos de conversión y el original se conservó.

## Desviaciones del ensayo
- El ensayo final limpió la instalación anterior en la misma instancia (no la recreó) y conservó la caché de pixi.
- pixi 0.86.0 se copió: el paso 3 de la guía (descargarlo) no se probó.
- `tailscale` fue un doble, la cuenta de ensayo tenía `sudo` sin clave y las pruebas web usaron un cliente HTTP.
- En 26.04 (`sudo-rs`) la clave de la base hay que escribirla en una terminal real.

## NV
- **200 millones de puntos dentro de la instalación:** se probaron solo con el conversor (compuerta T0). Tampoco la
  falta de memoria o disco con una nube de ese tamaño. Vigilar la primera nube grande.
- **Memoria, plazo, disco y copia por SSH con el commit final:** no se repitieron; pasaron con `a4f6b55`.
- Vencimiento real del plazo de 6 h (solo se bajó el valor) y disco que se llena antes de que actúe la vigilancia.
- «Ver juntos» y el dibujo 3D en un navegador real.
- Guiones de Windows, disco USB, Tailscale y HTTPS reales, `revertir`, `DATOS=disco`, paso de FIXTURE a datos reales y
  arranque en la máquina virtual.

## Seguimiento
Lista de la última revisión de Opus del PR 55. No bloquea; ningún punto está implementado aquí.

Primero, porque puede confundir al usuario:

1. Barra inferior con sistema declarado: «Sistema declarado: <nombre> · EPSG y datum: pendientes». No quitar la
   advertencia: C-15 sigue abierta.
2. LAS en grados: «El archivo parece estar en grados. Expórtelo en coordenadas proyectadas, en la unidad del
   proyecto». Afirmarlo solo si la cabecera lo declara; si no, decir que el paso de coordenadas no es compatible.
3. LAZ dañado: «El archivo está dañado o incompleto. Vuelva a exportarlo y súbalo de nuevo».
4. IFC sin memoria: la cabecera dice «Elementos mostrados: 2» con la escena vacía. Cambiar a «Elementos» o contar los
   que se dibujan.

Después, pulido:

5. Aviso de memoria del conjunto: «Oculte otro archivo» solo si hay más de uno visible; si no, el mismo texto que con
   un archivo.
6. En Detalle, «Sin declarar» debe ofrecer «Declarar», no «Corregir».
7. Avisos del visor: el de memoria y el de separación no tienen el marco del aviso de elementos y la «×» queda dentro
   del texto. Unificarlos.
8. Panel «Archivos»: falta espacio entre los botones y «Color y tamaño».
9. Capturas pendientes: final del panel con 4 archivos y corrección del sistema del proyecto sin bloqueo.

### Aplicado el 2027-01-02 (rama `encargo-67-notas-viewer`)
Modelo ejecutor: `claude-sonnet-5-6`. Puntos 2 y 3: rama `viewer-detalles-carga`. Puntos 1 y 4 a 9:

- 1: la advertencia de la barra inferior nombra el sistema solo si la versión se declaró en él (`data-sistema` en la
  página del visor; en la vista conjunta, el bloque `visor-conjunto`). No cambian los datos «Marco», «EPSG» y «Datum
  vertical: sin dato», ni el botón corto del teléfono.
- 4: la cabecera dice «Elementos» (primera de las dos opciones de la lista).
- 5 a 8: aplicados. 9: capturas a 1280 y 360 px en `_continuidad/capturas_producto/detalles/` (fuera del repositorio).
- Sin migraciones ni cambios en `contracts/`, `reglas.py` o `geo-core/`; sin efecto en coordenadas, unidades ni
  precisión.
- Verificación conjunta con el encargo 67 y `viewer-detalles-carga` (local, Windows, 2027-01-02): `ruff`, formato,
  `lint_schemas`, `tsc` y compilación sin hallazgos; `pytest -m "not e2e"` 3274 pasadas y 51 omitidas; `tests/viewer`
  452 y 2 omitidas; topo en `geo` 482 y 7 omitidas; `-m e2e` 2 y 11 omitidas; Vitest 914; Playwright del visor 671,
  de gestión 313 y de SOFOS Viewer 15. PostgreSQL, Linux y CI son NV.
- Para Opus: con sistema declarado la barra repite «EPSG» y «Datum vertical»; el teléfono no nombra el sistema.

# Encargo 66: instalación en el servidor (2027-01-01)

Registro de lo informado por quien instaló, en el servidor real (Ubuntu 26.04.1). Commit `55b46c6`, paquete
verificado por SHA-256. Modelo que redacta: `claude-sonnet-5-6`; no accedió al servidor.

## Resultado
| Paso | Resultado |
|---|---|
| `preflight` | `APTO` |
| Foto antes y después, `comparar` | «todo lo anterior sigue igual»; solo agregados propios: clúster en 5433, 8020 y 8021, 8443 solo en la red privada (sin Funnel) y unidades `sofosviewer` |
| Programa | compilado, PotreeConverter `2.1.5+sofos.1` |
| Base | migrada |
| Servicios | web y nginx activos |
| Acceso | cuenta de administrador creada; la página abre por la red privada |

## Ajustes
`JEJ_IFC_ELEMENTOS_POR_BLOQUE=500`: valor de prueba, sin medir.

## Tropiezos (corregidos en `INSTALAR_VIEWER_PASOS.md`)
`pixi` antes del `preflight`; `cd` a la carpeta `instalacion` (la foto con ruta relativa falló sin aviso y quedó como
hecha); clave de la base solo con letras y números; edición de `/etc/sofosviewer.env`; HSTS igual al que ya envía el
host; el usuario de ingreso es el nombre de cuenta.

## NV
- Conversión de una nube en el servidor.
- Copia nocturna de originales a Windows.
- Respaldo y restauración en el servidor.
- Confirmación en el navegador, por el dueño de AeroControl, de que su aplicación sigue igual.
- Teléfonos.

# Encargo 66: corrección de la prueba de la copia nocturna (2027-01-01)
Ejecutado por Sonnet 5.6 con ficha de Opus; decisión del usuario: la primera corrida se hace cuando el único original
en espera sea el de prueba.

- **Defectos.** La prueba manual indicada no podía funcionar (OpenSSH para Windows rechaza la clave si la usa otra
  cuenta) y se pedía probar una tarea desactivada. El «Permission denied» de `ssh -i <clave> ... id` no demostraba que
  actuara la orden fija. Ambos por lectura del código y de la fuente de OpenSSH, no ejecutados en el anfitrión.
- **Corrección.** `4-copiar-originales.ps1` pide `id` antes de listar y exige que la orden fija lo niegue
  (`CLAVE_SIN_RESTRICCION` si no; cuesta una conexión más por corrida). `3-preparar-copia.ps1` y la guía indican
  activar, lanzar, revisar y desactivar si falla. La tarea sigue naciendo desactivada; permisos y dueño de la clave, sin
  cambios.
- **Pruebas.** Con doble de `ssh` y una clave temporal para la regla de permisos de OpenSSH.
- **Modelo:** `claude-sonnet-5-6`. **Archivos:** `3-preparar-copia.ps1`, `4-copiar-originales.ps1`,
  `DESPLIEGUE_VIEWER.md`, `test_copia_windows.py`, este informe y `knowledge/ESTADO.md`. La hoja de trabajo de la
  activación se actualizó fuera del repositorio.
- **Resultados (Windows, entorno `e41`).** `ruff check` y `lint_schemas` sin hallazgos; `pytest -m "not e2e"` 3250 y 53
  omitidas; visor 388 y 2 omitidas; `pytest -m e2e` 2 y 11 omitidas. No corridos: lint y pruebas de TypeScript (no se
  tocó `web-viewer/` y el árbol no tiene `node_modules`).
- **Sin efecto** en coordenadas, unidades ni precisión.
- **NV.** Cuenta local, dueño de la clave en el anfitrión, permiso por lotes, arranque de la tarea, SSH desde Windows y
  Tailscale. La activación real sigue pendiente.
