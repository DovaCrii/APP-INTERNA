# Informe del encargo H1 — «Motor hidráulico 1D para agua: línea individual y red ramificada»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Ficha: H1 aprobada (ADR 0025, propuesto) · Fecha: 2026-12-10 · Rama local `encargo-8-hid-agua` (desde `main`). Sin push ni PR. Un commit por tarea (T1 a T10; T11 es este informe).
**Efecto sobre coordenadas, unidades y precisión: ninguno.** El motor solo lee E/N/EL (m, float64) del `route-model/1` para longitudes 3D y ΔZ; no transforma ni valida coordenadas (C-15 abierta). No se tocaron `route-model-1`, `common-1`, `reglas.py`, `geo-core`, `.claude/settings.json`, `CLAUDE.md`, `spikes/` ni los ADR existentes. Con autorización del usuario se agregaron 6 esquemas a `contracts/` (aditivo) y se amplió `scripts/lint_schemas.py` (sufijos SI).

## Qué se entregó
- `server/jej_hidraulica/` (Python puro, sin Django): `errores`, `catalogo`, `resultado`, `__main__` (CLI `python -m jej_hidraulica calcular --caso --rutas --salida`), `base/{valores,friccion,red}`, `motor_1d/{solver,calculo}`.
- 6 esquemas: `hid-common-1`, `fluid-1`, `material-1`, `component-catalog-1`, `hydraulic-case-1`, `hydraulic-result-1` y fixtures sintéticos en `contracts/fixtures/hidraulica/` (agua, material, componentes, `caso_linea_fx` sobre `linea_fx_v1.route.json`, `caso_rama_fx`, `caso_malla_fx`, `troncal_fx`/`ramal_a_fx`/`ramal_b_fx`, `negativos_hid.json`). Todo número es FIXTURE con procedencia FIXTURE y `es_fixture: true`.
- Pruebas en `server/tests/hidraulica/` y `server/tests/kernel/test_lint_schemas_hid.py`.
- `bench/run.py`: caso informativo `hid_red_sint_1000` (sin umbral).
- Ejecución: la CLI no tiene tarea pixi; se corre con `PYTHONPATH=server` o desde `server/` (`pixi run python -m jej_hidraulica calcular ...`). Códigos de salida: 0 CALCULADO · 1 NO_EVALUADO o NO_CONVERGIDO (se escribe resultado) · 3 OBSOLETO (se escribe resultado sin cálculo) · 2 error de entrada (no se escribe).

## Verificación (este PC)
| Comando | Resultado |
|---|---|
| `pixi install` / `pixi install --locked` / `pixi install -e s1b` | resuelve; `pixi.lock` consistente (win-64 y linux-64); entorno s1b instalable |
| `pixi run lint` | limpio (ruff, format, `lint_schemas`: 0 hallazgos en 20 esquemas, `tsc`) |
| `pixi run test` | **290 pytest** (+1 omitido: oráculo EPANET, ver abajo), **151 Vitest** |
| `pixi run e2e` | 2 E2E de Django |
| `pixi run build-visor` | ok |
| `pixi run bench` | ok; `hid_red_sint_1000`: mediana ≈ 39 ms, p95 ≈ 43 ms, converge en 10 iteraciones, residuo de continuidad ≈ 2e-13 m3/s (informativo) |
| `git status` | limpio (se borró el JSON que genera `bench` para no commitearlo) |

Conteos antes → después: pytest 163 → 290 (+127: 13 de lint de unidades y 114 hidráulicas) más 1 omitido; Vitest 151 → 151; E2E Django 2 → 2. `e2e-visor` (46) no se re-ejecutó: el encargo no toca el visor [S: sin cambios]. La CI no se pudo ejecutar sin push; localmente `pixi install --locked` resuelve y el entorno s1b se instala.

## Criterios de la ficha
| Tarea | Resultado |
|---|---|
| T1 | `scipy` 1.18.1 (BSD-3-Clause) y `fluids` 1.3.1 (MIT) en el entorno por defecto; licencias leídas de `conda-meta`; `docs/VERSIONES.md` actualizado. |
| T2 | Sufijos `_pa _m3_s _m_s _kg_m3 _pa_s _m2_s _k _w _rad_s _frac _adim`; esquemas previos con 0 hallazgos; control negativo (`presion` sin sufijo = 1 hallazgo). |
| T3 | 6 esquemas + fixtures. Positivos validan; negativos de esquema (sin fuente, unidad incorrecta, procedencia inválida, SDR en acero) fallan con el texto esperado; los de red (route_sha distinto, unión lejana, nodo aislado) son válidos por esquema y los rechaza `base/red.py` (verificado en `test_red.py` y `test_motor_cli.py`). |
| T4 | `DatoSinFuente` al cargar un catálogo sin fuente (ausente, vacía o en blanco); `ProcedenciaIncoherente` si `es_fixture` contradice la procedencia; `es_fixture` se propaga al resultado. |
| T5 | Newton sobre 1/√f (Swamee-Jain solo semilla). Colebrook vs `fluids` en grilla Re 4e3–1e8 × ε/D 1e-6–5e-2: error relativo máx. medido 2,9e-14 (cota ≤ 1e-9). ΔP laminar vs Hagen-Poiseuille ≤ 1e-12. Derivada analítica vs diferencias finitas ≤ 1e-5 (laminar, transición, turbulento). Transición → ADVERTENCIA con la fórmula usada; límites no declarados → NO_EVALUADO. |
| T6 | Longitudes 3D igual al oráculo de la prueba (`math.dist`) ≤ 1e-9 m; `CasoObsoleto`; `UnionLejana`; subred sin carga fija → NO_EVALUADO (las demás subredes se calculan); CODO sin K → NO_EVALUADO. |
| T7 | GGA con `scipy.sparse`. Línea vs suma analítica con Colebrook de `fluids` ≤ 1e-9; árbol con continuidad por nodo ≤ tolerancia declarada (1e-13 m3/s) y cargas por suma de caminos; malla de dos tubos iguales 50/50 (≤ 1e-12); malla asimétrica de 2 lazos vs Hardy Cross propio (`oraculo_hardy_cross.py`): ΣΔH por lazo ≤ 1e-9 m y diferencia de caudales ≤ 1e-9 m3/s; caso de la red del fixture `caso_malla_fx` también vs Hardy Cross. Sin carga fija → `SinCargaFija`; `max_iteraciones = 1` → NO_CONVERGIDO. |
| T8 | La salida valida contra `hydraulic-result-1` (se valida antes de escribir); dos corridas dan los mismos bytes y el mismo SHA (también en un proceso aparte, sin Django cargado). |
| T9 | Prueba AST: `jej_hidraulica` sin `django` y del kernel solo `contratos`, `ruta`, `canonico`; el kernel no importa `jej_hidraulica`; los `motor_*` no se importan entre sí y `base` no importa motores; con controles negativos del verificador. |
| T10 | `hid_red_sint_1000` en `bench/run.py`, sin umbral. |
| T11 | Este informe y `knowledge/ESTADO.md`. |

## Oráculos usados y su fuente
| Oráculo | Para qué | Fuente |
|---|---|---|
| `fluids` 1.3.1 (MIT) `friction.Colebrook` | Colebrook-White y pérdidas de la línea | instalada en pixi; solo pruebas |
| Hagen-Poiseuille analítico (ΔP = 128 μ L Q / (π D⁴)) | fricción laminar | ecuación clásica, escrita en la prueba |
| Hardy Cross propio (`tests/hidraulica/oraculo_hardy_cross.py`) | mallas | escrito en este encargo; derivada numérica, sin código compartido con el solver |
| Balance por nodo y sumas de caminos | árbol, red de fixtures | calculados en la prueba |
| EPANET 2.x vía WNTR 1.5.0 (BSD) | malla asimétrica | **opcional**: `test_oraculo_wntr.py` se omite si WNTR no está instalado (no está en `pixi.toml`). Se corrió una vez en un venv aparte: diferencia máx. de caudal 5,5e-6 m3/s y de carga 4,1e-3 m; cota de la prueba 1e-5 m3/s y 1e-2 m (diferencia de fórmula: EPANET usa Swamee-Jain y sus propias constantes). |

## Citas NO verificadas (NV)
- Cota publicada de Swamee-Jain (~1 %, 5e3 ≤ Re ≤ 1e8, 1e-6 ≤ ε/D ≤ 5e-2): solo vista en el docstring de `fluids` (que cita a Winning y Coole, 2013); no se contrastó con el artículo original. La prueba usa la cota **medida** en la grilla: máx. 2,82 % → 3 %. SJ no se usa como resultado.
- Referencias de ecuaciones citadas en los docstrings (Colebrook 1939, J. Inst. Civil Eng. 11(4):133-156; Swamee y Jain 1976, J. Hydraulics Div. ASCE 102(HY5):657-664; Todini y Pilati 1988): las dos primeras coinciden con lo que cita `fluids`; la de Todini y Pilati está citada de memoria. Ninguna se consultó en la fuente primaria.
- Ejemplo publicado con respuesta numérica: **no se incluyó** ninguno (no se pudo verificar una cita con cifras); no se inventó.
- Determinismo entre plataformas: el SHA es idéntico entre corridas en este PC; entre Windows y Linux no se verificó (diferencias de último bit posibles).

## Hallazgos
1. **Discontinuidad de f en Re = re_laminar_max.** Con la ficha, f = 64/Re hasta el límite laminar y Colebrook-White sobre él; en Re = 2000 (valor FIXTURE de prueba) f salta de ≈0,032 a ≈0,049, de modo que h(Q) es discontinua. En redes malladas con tubos operando cerca del límite, Newton puede oscilar y el resultado sale NO_CONVERGIDO. Medido en una red sintética de 1000 tubos: con demandas por nodo de 1e-3 a 2e-2 m3/s converge en 8–22 iteraciones en 8 de 9 corridas (3 semillas × 3 rangos; la restante quedó con ΔQ 4,7e-12 > 1e-12); con demandas de 1e-4 a 5e-4 m3/s (≈230 tubos en transición) no converge en 100 iteraciones. Las redes de fixtures convergen. Mitigarlo exige una decisión de modelo (p. ej. interpolación declarada en la banda de transición): **se devuelve al planificador**. **[Resuelto en H1b]: asociado a la opción «interpolación declarada en la banda», método `HERMITE_CUBICA_RE` (ADR 0026 propuesto, `docs/INFORME_H1B.md`).**
2. WNTR 1.5.0 olvida declarar la dependencia `six` (falla al importar); `WNTRSimulator` no soporta Darcy-Weisbach (`NotImplementedError`): el oráculo es EPANET mediante `EpanetSimulator`.
3. `fluids.Colebrook` emite `RuntimeWarning` de desborde con ε/D y Re altos (usa su respaldo numérico); la prueba lo silencia explícitamente.
4. La prueba `test_hay_catorce_esquemas` pasó a `test_hay_veinte_esquemas` (consecuencia directa de los 6 esquemas aditivos).

## Desviaciones y decisiones menores (declaradas)
- Transición de régimen: se usa Colebrook-White (la fórmula turbulenta) sin interpolación y cada tubo en transición lleva una ADVERTENCIA `REGIMEN_TRANSICION` que lo dice. La ficha no fijaba la fórmula de la banda.
- `hydraulic-case/1` define las condiciones de borde (`CARGA_FIJA` con presión manométrica y `DEMANDA` con caudal de consumo) y dos parámetros más que la ficha no listaba: `tolerancia_colebrook` y `max_iteraciones_colebrook` (tolerancia y tope del Newton de fricción, declarados como todo lo demás). Todo parámetro ausente da NO_EVALUADO.
- K de CODO: el K del catálogo (`codo_catalog_item` de la línea) se asigna al tramo que llega al nodo CODO (o al que sale, si es el primero); K de componentes se refiere a la velocidad del tramo que los contiene. Para nodos unidos, la cota de la red es la del primer miembro y cada nodo informa su presión con su propia cota.
- Hashes: `route_sha256` usa `canonico.sha256_route` (jej.canonico/2). `caso_sha256`, `catalogos_sha256` y `resultado_sha256` son SHA-256 de JSON compacto con claves ordenadas (sin `relojes` en el caso), porque jej.canonico/2 redondea por sufijo de clave y hace colisionar valores pequeños (p. ej. viscosidades).
- Archivos no listados en la ficha: `motor_1d/calculo.py` (orquestación por subred), `tests/hidraulica/{helpers_hid,oraculo_hardy_cross,test_catalogo,test_friccion,test_red,test_solver,test_motor_cli,test_oraculo_wntr,test_aislamiento}.py`.
- Un caso OBSOLETO se escribe como resultado con estado `OBSOLETO` (sin cálculo, código de salida 3); una unión lejana o un dato sin fuente son error de entrada (código 2, sin resultado).
- Arranque del solver: Q₀ = 0 (punto de partida algorítmico; exige pendiente finita en Q = 0, que da la rama laminar).

## Límites
- **1D agua validado solo contra los oráculos listados; sin calibración; C-15 abierta** (longitudes y cotas dependen de EPSG y datum aún sin resolver). Cada resultado lo declara en `que_no_demuestra`.
- No hay bombas, válvulas de control, NPSH, transitorios ni carga de velocidad en nodos; sin Hazen-Williams (por diseño).
- Los catálogos reales no están en el repo; todos los datos de este encargo son FIXTURE.
- La integración con Django/visor (H3), el informe de agua (H10) y los demás motores no se tocaron.
- La CI de este encargo no se ejecutó; falta confirmarla en el PR.
