# Spike E42 T0: nube Potree 2 en el visor (desechable)

Datos 100 % sintéticos (FIXTURE), con coordenadas grandes inventadas (E 500 000, N 6 300 000). Mediciones del 2026-12-28 en un PC de oficina (Windows 11, 20 hilos).

## Reproducir

Requiere, fuera del repo y sin instalar nada en los entornos del proyecto:

- `PotreeConverter.exe` 2.1.5 (release `PotreeConverter_2.1.5_x64_windows.zip`, SHA-256 `a05bc3a936e41705649dc41b9ae4300ee5273ed23a3f1845e94690ca142e6248`, BSD-2-Clause).
- Un venv desechable con `pye57==0.6.0` (MIT según sus metadatos; rueda `addedb442af81f80ebf93c1420d79054ef4c5f9abe004d020421ee41f4c7ed5c`), `numpy` 2.5.5 (`919eb420662b0b4ba34889df503f3d5329775b0c1d5f7e5f5af4fba8315b1e30`) y `pyquaternion` 0.9.9 (`e65f6e3f7b1fdf1a9e23f82434334a1ae84f14223eee835190cd2e841f8172ec`).
- Un entorno `geo` de pixi ya instalado (PDAL 2.10.2), usado solo para leer y escribir.

```bash
GEO=... VENV_PY=... CONVERTIDOR=... bash correr.sh   # genera files/ (unos 2 GB, fuera de git) y mide
npx playwright test                                   # 6 pruebas, Chrome instalado, puerto 5197
npm run lint
```

`node_modules` se copió del spike E29 (`3d-tiles-renderer` 0.5.5, `three` 0.187.0).

## Conversión

| Nube | Puntos | Tiempo | Pico de RAM (commit) |
|---|---|---|---|
| LAZ 2 M | 2 000 000 | 4 a 5 s | 311 MB (1 319 MB) |
| LAZ 20 M | 20 000 000 | 25 a 36 s | 847 a 867 MB (1 599 MB) |
| E57 convertido, 2 estaciones | 400 000 | 2 s | 268 MB o menos |

Lectura del E57 con pye57 (400 000 puntos válidos): 0,1 a 0,2 s, 77 MB.

## Conteo y precisión

| Criterio | Resolución 0,001 m | Resolución 2^-17 m (7,6 µm) |
|---|---|---|
| Puntos publicados = puntos del LAZ | sí (2 M, 20 M, 400 k) | sí |
| Coordenadas, intensidad y color idénticos | **no**: diferencias de -1 o 0 pasos | sí |
| Punto conocido (fuente a octree, float64) | **1,0 mm** | 0,0022 mm |
| Error float32 por nodo, hasta 256 m por eje | 0,0065 mm | 0,0054 mm o menos |
| Error float32, nodos mayores (raíz de 400 m) | 0,013 mm | 0,013 mm |

**PotreeConverter 2.1.5 trunca en vez de redondear.** Con 0,001 m no se cumple «punto conocido ≤ 0,01 mm». Decisión P1 (ADR 0048): paso fijo de 2^-17 m, extensión máxima 8 192 m por lado, y criterios separados de guardado y de dibujo (≤ 0,01 mm cada uno).

Con 2^-17, `igual_a_la_fuente_al_milimetro` sale falso en el E57 porque su fuente no está en milímetros: el redondeo a milímetro para emparejar no calza. La comparación válida ahí es la de conjunto contra el LAZ.

Controles de la comparación: quitar un punto y correr el origen 2 mm se detectan.

## Casos C2: desplazamiento no entero y extensión máxima (`casos.py`)

Flujo: LAZ original (su paso y desplazamiento) → grilla 2^-17 m con desplazamiento entero → convertidor → enteros originales recuperados al redondear. 200 000 puntos por caso.

| Caso | `metadata.scale` | Enteros X, Y, Z originales |
|---|---|---|
| Desplazamiento -500 000,37 / -6 300 000,37 / -100,37, paso 0,0001 m | 2^-17 en los tres ejes | todos iguales |
| Extensión 8 191 m, paso 0,001 m | 2^-17 en los tres ejes | todos iguales |
| Extensión 8 193 m, paso 0,001 m | **X = 7,630325853824615e-06** (no es 2^-17) | todos iguales en esta muestra |

A 8 193 m el control que detecta el problema es `metadata.scale`, no la comparación de enteros: con un paso apenas mayor el truncamiento aún no alcanza a medio paso original. Por eso T3 debe rechazar antes de convertir y exigir el paso exacto después.

## Peso

| | bytes por punto |
|---|---|
| Potree, posición + color + intensidad | 20,0 |
| Potree, todos los atributos del LAS | 37 |
| Potree BROTLI (el lector no lo admite) | 10,4 |
| LAZ, resolución 0,001 m | 14,0 a 14,6 |
| LAZ, resolución 2^-17 m | 16,7 a 17,2 |

Nodo mayor: 2,8 MB (20 M). Los datos aleatorios comprimen peor que un levantamiento real.

## E57

| Criterio | Resultado |
|---|---|
| Punto común, dos poses distintas, pye57 | 0,0006 y 0,0007 mm; en el octree 0,0022 mm |
| Control: sin aplicar la pose | error de 6 320 km |
| Inválidos | 1 000 excluidos de 401 000 |
| PDAL `readers.e57` | aplica bien las poses, pero **entrega los 401 000**: hay que filtrar por `Omit` |
| Imágenes | 0 (el sintético no trae panorámicas) |

El escritor de pye57 guarda XYZ en float32 local. Coordenadas esféricas e imágenes: sin probar.

## Navegador (`PotreePlugin`, three 0.187, SwiftShader, 1280 x 800)

| Criterio | Resultado |
|---|---|
| Carga completa de 2 M | 2 000 000 puntos dibujados; primeros puntos en 0,3 a 0,7 s; todos en 64 a 69 s |
| Memoria | 53 MB de geometría; heap JS 82 a 97 MB |
| Rangos | `octree.bin` solo responde 206; 0 solicitudes externas |
| Control: 200 en vez de 206, sin guarda | dibuja el archivo entero como si fuera la raíz, **sin error** |
| Control: con guarda (`fetchData` exige 206) | error y 0 puntos |
| Control: BROTLI | el lector lo rechaza |

`PotreePlugin` no figura en el `index.d.ts` de 0.5.5.

## NV (no verificado)

- GPU real, fluidez y tiempos de dibujo. Los tiempos de SwiftShader con carga total no predicen nada.
- Archivos reales, tamaños del piloto y memoria por encima de 20 M de puntos.
- Conversión en Linux o p340, red real y Funnel.
- Medición y corte sobre la nube, escena Z-up con georreferencia, cámara ortográfica.
- Licencias internas de Xerces-C y libE57Format dentro de la rueda de pye57: no vienen como archivo de licencia en ella.
