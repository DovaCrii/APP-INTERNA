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
