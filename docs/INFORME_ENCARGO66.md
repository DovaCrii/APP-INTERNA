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

# Encargo 66, T0: compuerta «PotreeConverter en Linux» (2026-12-31)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6, 2026-12-31. Rama `encargo-66-potree`; local, sin push ni PR, sin CI.
- **Resultado: la compuerta NO se cumple. Vuelve a Opus.**
- Efecto en coordenadas, unidades y precisión: ninguno en el producto. No cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: solo FIXTURE. No se usó el servidor.

## Resultado
1. **2.1.5 sin modificar el código no compila en Linux.** Además de `__debugbreak` (resuelto por definición del preprocesador), `Converter/src/indexer.cpp` tiene 4 asignaciones `std::string = json` ambiguas en C++23 (líneas 1301, 1319, 1400 y 1401).
   - Probado sin éxito: GCC 14.2, 14.3, 14.4, 15.3 y 16.2; clang 18 y 20 sobre la misma libstdc++; C++20 (aparecen 20 errores: el código usa C++23).
   - El PR 698 del autor, en su contenido actual, agrega la macro de `__debugbreak` en `unsuck.hpp` y no toca `indexer.cpp`.
2. **Respaldo de la ficha, binario oficial 2.1.2:** pasa las pruebas, pero **falló la comparación punto por punto** en 1 de 4 corridas de 20 M (`las coordenadas o atributos publicados no coinciden con el origen`, 4 CPU, segunda corrida). No se publicó nada: el control funcionó. No cumple el criterio (c). La causa no se investigó; puede ser la carrera del issue 696 (NV).
3. La ficha manda: «Si también falla, detenerse y volver a Opus».

## Diagnóstico para decidir (no entra al repositorio)
Parche desechable de 2.1.5: `.get<std::string>()` en esas 4 líneas. Compiló, `ldd` sin faltantes, 113 pruebas pasadas y 7 de 7 corridas de 20 M con conteo y huella iguales. Siete corridas no descartan una carrera poco frecuente.

## Mediciones (WSL2 Ubuntu 24.04, PC de oficina de 20 hilos, nube FIXTURE de 20 M, LAZ de 296 MB)
Tope de 10 GB por `systemd-run` para todo el proceso, prioridad mínima, con otra carga pesada en el mismo equipo: los tiempos no son de referencia.

| Binario | CPU | Corridas | Tiempo por corrida | RAM convertidor | Hilos | RAM Python | Disco máximo |
|---|---|---|---|---|---|---|---|
| 2.1.2 oficial | 4 (afinidad 4-7) | 1 bien, 1 **falla** | 202 s | 2,29 GB | 44 | 0,68 GB | 1,29 GB |
| 2.1.2 oficial | 20 | 2 de 2 | 154 a 165 s | 2,37 GB | 47 | 0,67 GB | 1,27 GB |
| 2.1.5 parchado | 4 (afinidad 4-7) | 5 de 5 | 161 a 186 s en las corridas 2 a 5 | 1,50 a 1,57 GB | 44 | 0,71 GB | 1,29 GB |
| 2.1.5 parchado | 20 | 2 de 2 | 144 a 148 s | 1,64 a 1,71 GB | 44 | 0,67 GB | 1,28 GB |

- El tiempo y el disco son de `preparar` completo. RAM y disco salen de muestreo: son mínimos. El disco incluye el original.
- Con afinidad a 4 CPU el convertidor sigue usando unos 44 hilos: la afinidad no los reduce.

## Lo entregado
| Archivo | Estado |
|---|---|
| `pixi.toml`, `pixi.lock`: entorno `conversion` (linux-64) | Instalado en WSL2. `default`, `servidor`, `geo` y `s1b` sin cambios |
| `deploy/sofosviewer/instalacion/compilar-potree` | Obtiene y verifica el commit; **falla al compilar** por el punto 1 |
| `bench/medir_potree.py` | Medidor de los criterios (c) y (d) con el camino de producción |
| `.github/workflows/ci.yml`: trabajo `conversion-linux` | **Saldrá en rojo** mientras 2.1.5 no compile. Commit aparte |
| `server/tests/docs/test_instalacion_viewer.py` | El inventario de guiones suma `compilar-potree` |

Versiones de `conversion`: GCC 14.4, CMake 3.31 (CMake 4 rechaza el `brotli` incluido), TBB 2023.2, PDAL 2.10.2, IfcOpenShell 0.8.5, pye57 0.6.0. Los mismos números de versión que `geo` en PDAL e IfcOpenShell, con compilaciones de paquete más nuevas.

## Criterios de T0
| Criterio | Estado |
|---|---|
| (a) compila y `ldd` sin faltantes | No (solo con el parche) |
| (b) pruebas reales de nube y E57 | Sí con 2.1.2 y con el parchado. Las de E57 usan un convertidor de prueba |
| (c) 20 M y 200 M, 5 corridas cada una | 2.1.2 falla en 20 M. 200 M: NV |
| (d) RAM, disco, tiempo e hilos, con y sin límite de CPU | Solo 20 M y afinidad; sin `AllowedCPUs` ni cuota de 400 %: NV |
| (e) otras resoluciones sin cambios | Sí |

## Preguntas para Opus
1. ¿Se autoriza un parche mínimo y versionado sobre 2.1.5 (4 líneas más la definición existente), o se abandona la conversión en el servidor y se lanza con octree preparado e IFC?
2. Ante una falla intermitente de huella, ¿se admite un número acotado de reintentos o la carga queda «Falló»?
3. La ficha supone que el PR 698 corrige la compilación en Linux; no alcanza.

## NV
Trabajo de CI (nunca ejecutado), nubes de 200 M, límite de 12 GB y 400 %, ejecución en el servidor.

## Cómo correrlo
En Linux, desde la raíz del repositorio:

```bash
pixi install --locked -e conversion
pixi run --frozen -e conversion sh deploy/sofosviewer/instalacion/compilar-potree <carpeta nueva>
JEJ_POTREECONVERTER=<carpeta>/build/PotreeConverter pixi run --frozen -e conversion pytest server/tests/topo -k preparar
pixi run --frozen -e conversion python bench/medir_potree.py --convertidor <ruta> --puntos 200000000 --corridas 5 --carpeta <carpeta nueva> --cpus 4-7
```

En CI, el trabajo `conversion-linux` corre en cada PR y en `main`. La nube de 200 M no está en CI: necesita un Ubuntu desechable.

## Verificación local (Windows)
| Comando | Resultado |
|---|---|
| `lint-py` | Sin hallazgos |
| `test-py` | 3078 pasadas, 42 omitidas, 1 falla (este informe faltaba en `knowledge/INDEX.md`; corregido y repetidas las pruebas de `server/tests/docs`) |
| `test-viewer` | 177 pasadas |
| `e2e` | 2 pasadas, 10 omitidas |

Omitidos: `lint-ts`, Vitest y los Playwright (no se tocó `web-viewer/`).

---

# Encargo 66, T9: unidades systemd y guiones de instalación (2026-12-31)

Rama `encargo-66-instalador`, local, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`. No se instaló ni se conectó a ningún servidor.

## Qué cambió
- Unidades nuevas `sofosviewer-cola` y `sofosviewer-conversion` (usuario `sofosviewer-conv`, sin red, claves ni base; `OOMPolicy=continue`). La web escribe solo en `cargas/recibiendo`; las demás unidades no ven `cargas` ni `conversion`.
- `instalar carpetas` y `actualizar` crean las cuentas `sofosviewer-conv` y `sofosviewer-copia` y las carpetas. `copia/confirmadas` y `copia/conexion` son del grupo `sofosviewer-copia`: así el conversor, que comparte `sofosviewer-conv` para leer, no puede confirmar copias.
- `instalacion.env`: cuatro `CONVERSION_*` sin valor por defecto, con rechazo si no son menores que el conjunto o nombran CPU inexistentes. `/etc/sofosviewer.env`: variables de la carga web, con `JEJ_CONVERSION_NUBES=0`.
- `compilar` instala el entorno `conversion` y ejecuta `compilar-potree` en cada versión. `actualizar` y `revertir` detienen la cola y el conversor; `preflight` avisa de la memoria y de `AllowUsers`; `desinstalar` quita `authorized_keys` de la copia.

## Coordenadas, unidades y precisión
Sin efecto. No se tocan `contracts/`, `reglas.py`, `geo-core/` ni `web-viewer/`.

## Pruebas (local, Windows)
`server/tests/docs`: 378 pasadas, 7 omitidas; `ruff` sin hallazgos; `lint_schemas` 0. En WSL solo `sh -n`, `systemd-analyze verify` (sin las rutas instaladas) y `aislamiento.sh choques` con dobles.

## No probado (T11)
Instalación real, permisos entre usuarios, `install -m 2750/2770`, sandbox de systemd (`SystemCallFilter`, `AllowedCPUs`, `PrivateNetwork`), compilación dentro de `instalar programa`, conversión con `PROJ_DATA` sin activar pixi, `preflight` completo, entrada SSH de la copia y Tailscale SSH. No hay `shellcheck`.

## T9 (correcciones de Opus) y T10. Guías

- `instalar encender` termina con `restart` de web, nginx y, con carga web, cola y conversor; avisa antes si hay una
  conversión a medias. Prueba con dobles: cambia la reserva, repite `encender` y el «proceso» del conversor la tiene.
- `preflight`: `AllowUsers`/`AllowGroups` que excluye la copia es `AVISO`, no `FALTA`.
- `INSTALAR_VIEWER_PASOS.md` y `DESPLIEGUE_VIEWER.md`: paso 10 con `cuenta administrador` y proyecto en la página;
  primera instalación con `JEJ_CONVERSION_NUBES=0`; repetir `encender` tras cambios; compilación fallida; PostgreSQL
  fuera del tope; copia de originales en la sección 16; base nueva para pasar a `PRODUCCION`.
- Desviaciones: las guías usan `<cuenta>@<servidor>` y `PS C:\Users\<usuario>>` en vez de los nombres reales (regla de
  `DESPLIEGUE_VIEWER.md` §0: no escribir nombres reales en el repositorio). `ci.yml` y `RECORRIDO_VIEWER.md` no se tocan.
- NV: nada ejecutado en el servidor ni en el anfitrión; la sección 16 no se ha probado en equipos reales.
  `JEJ_IFC_ELEMENTOS_POR_BLOQUE` no tiene valor decidido registrado.
