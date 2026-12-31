# Encargo 66, T0: compuerta «PotreeConverter en Linux» (2026-12-31)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha: Opus 5.6, 2026-12-31. Rama `encargo-66-potree`; local, sin push ni PR, sin CI.
- **Resultado: compuerta cumplida en WSL2 con el parche de 4 líneas (`2.1.5+sofos.1`).** Falta ver el trabajo de CI y el ensayo en Ubuntu desechable (T11).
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

## Para el ADR 0055 (está en otra rama; aquí no se toca)
Debe decir:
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
Trabajo de CI (nunca ejecutado), ejecución en el servidor o en un Ubuntu nativo, nubes reales, nubes sobre 200 M, plazo máximo de conversión.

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
