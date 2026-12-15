# ADR 0025 — Motores de cálculo hidráulico

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: requerimiento del usuario (motor hidráulico modular para piping); ficha H0/H1 de Opus 5.5. Decisiones D-H1, D-H2, D-H3, D-H5, D-H6 y D-H7 aprobadas por el usuario el 2026-12-10; D-H4 (sufijos SI y esquemas nuevos) autorizada para el encargo H1.

## Contexto
Se requieren cuatro motores independientes (hidráulica 1D de agua, transporte de pulpas, transitorio y CFD 3D), además de optimización e informes, que compartan geometría y catálogos de materiales, componentes, fluidos y condiciones, y que corran sin interfaz gráfica.

## Decisión
- Paquete `server/jej_hidraulica` en Python puro, sin Django. Puede importar de `jej_kernel` solo `contratos`, `ruta` y `canonico`; el kernel nunca lo importa. Los subpaquetes `motor_1d`, `motor_pulpa`, `motor_transitorio` y `motor_cfd` comparten solo `base/`. CLI: `python -m jej_hidraulica`. Una prueba de importaciones lo hace cumplir.
- El resultado es un derivado del trazado (ADR 0012): lleva `route_sha256` por línea y `caso_sha256`, y queda OBSOLETO al cambiar la DesignVersion. Las redes de varias líneas se definen en `hydraulic-case/1` mediante `uniones`; `route-model/1` no cambia.
- Ningún valor de ingeniería en el código, incluidos g, los límites de régimen y las tolerancias del solver. Cada dato lleva procedencia (`FIXTURE | INFORMADO_PERSONA | REFERENCIA_PUBLICADA | ENSAYO`) y fuente. Si falta un dato, el resultado es `NO_EVALUADO`. El diámetro interno sale siempre del catálogo con fuente.
- Pérdidas por Darcy-Weisbach con Colebrook-White; sin Hazen-Williams salvo pedido expreso.
- Física implementada en código propio (NumPy y SciPy, BSD). Fluids (MIT), WNTR (BSD) y TSNet (MIT) se usan solo como oráculos de prueba, nunca como solver de producción.
- Catálogos reales fuera del repositorio público (en el repo solo FIXTURE y casos de verificación con cita).
- OpenFOAM (GPLv3) solo como proceso separado, con la capacidad de jobs `cfd-linux`, sin enlazarlo ni versionarlo. betaSigmaSlurryFoam no se usa sin una licencia explícita del autor (el repositorio no la declara). La licencia de MFiX está por verificar.
- Los resultados de pulpas, transitorios y CFD quedan en estado SIN_CALIBRAR mientras no haya datos de ensayo o de planta; todo resultado incluye `que_no_demuestra`.

## Consecuencias
- Contratos nuevos (`hid-common`, `fluid`, `material`, `component-catalog`, `hydraulic-case`, `hydraulic-result`) y sufijos SI nuevos en `scripts/lint_schemas.py`; todos con aprobación humana (concedida para H1).
- Las reglas hidráulicas no entran a `publicable` sin una ADR; `reglas.py` y `route-model/1` no cambian.
- Antes de H8 (CFD integrado) hay que escribir las ADR 0007 (jobs con capacidades) y 0010 (licencias), hoy solo listadas en el plan v2.
- Los resultados dependen de la C-15 (EPSG/datum) para longitudes y NPSH; mientras esté abierta se declara en `que_no_demuestra`.
- Hoja de ruta: H0 decisiones → H1 1D agua → H2 bombas, válvulas y NPSH → H4 reología → H10 informe de agua → H3 integración Django/visor (tras S1b, ADR 0002 y revisión integral) → H5 pulpas → H6 transitorio → H7 spike CFD → H8 CFD → H9 optimización.

## Alternativas descartadas
- Paquete dentro de `jej_kernel` (cargaría scipy y mezclaría dominios con `reglas.py`).
- `route-model` como grafo (rompe `cadena`, R-CONT y R-PEND y la ADR 0012).
- pandapipes o Fluids como solver de producción (orientación a gas/calor, dependencia de un solo autor; el control de unidades y procedencia se pierde).
