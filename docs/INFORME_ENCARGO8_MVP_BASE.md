# Informe — MVP-1 primera parte (rama `encargo-11-mvp-base`)

Modelo ejecutor: `claude-sonnet-5-5`. Rama local `encargo-11-mvp-base` (worktree `D:\I+D\APP-INTERNA-mvp`, desde `origin/main` con visor v2 y H1/H1b). Sin push ni PR. Alcance: T0, T1, T3, T4 y T8 de la ficha (T2, T5 a T7 no se tocaron). `web-viewer/` no cambia.

## Línea base y resultado

| Verificación | Antes (T0) | Después |
|---|---|---|
| `pixi run lint` (ruff, formato, `lint_schemas`, `tsc`) | verde, 0 hallazgos | verde, 0 hallazgos |
| `pixi run test` pytest sin e2e | 341 pasan, 1 omitida | 408 pasan, 2 omitidas |
| `pixi run test` Vitest | 409 | 409 |
| `pixi run e2e` (Django) | 2 | 2 |
| `pixi run build-visor` | verde | verde |
| `pixi run e2e-visor` (Playwright) | no concluyente (nota 1) | 111 pasan, 0 fallan |

Nota 1 (Playwright): la primera corrida de línea base dio 94 pasan y 17 fallan porque el worktree `APP-INTERNA-v3` corría Playwright a la vez en el mismo puerto 5174 (`reuseExistingServer: true`), de modo que parte de las pruebas apuntó al servidor del otro worktree. Esa corrida no sirve como línea base. La corrida final se hizo con el puerto libre: dio 111 pasan y 0 fallan (1,9 min), sobre el mismo `web-viewer/` que la línea base. Como la línea base válida no se pudo medir sin colisión, el «antes» de Playwright es el 111 de `ESTADO.md`.

Conciliación con `ESTADO.md`: cita 168 pytest (línea base del visor v2, sin H1/H1b) y 336 tras H1b; con ambas ramas fusionadas la corrida real da 341 pytest. No se desglosó la diferencia de 5 pruebas respecto de 336 (NV). Vitest 409 y Playwright 111 en total coinciden con `ESTADO.md`.

Las 67 pruebas Python nuevas: 31 en `server/tests/paquete/` y 36 en `server/tests/topo/` (una omitida: oráculo `pdal info`, `pdal` no está instalado en el entorno por defecto).

## Qué se hizo

- **T1** `docs/adr/0028-mvp-aero-p340.md` (PROPUESTO), `docs/adr/0010-licencias.md` (PROPUESTO) y `docs/PROCEDENCIA.md`. No se ejecutó nada en p340.
- **T3** `contracts/schemas/project-package-1.schema.json` (único cambio de `contracts/`, aprobado como D6) y `contracts/fixtures/paquete_fx/` con el positivo y tres negativos (SHA mal formado, `modelo.glb` faltante en una versión, `es_fixture` ausente). `lint_schemas` 0 hallazgos sin tocar `lint_schemas.py` (las claves numéricas usan `numero` y `tamano_bytes`, ya en la lista blanca). `test_contratos.py`: el conteo de esquemas pasa de 20 a 21.
- **T4** `server/jej_paquete/` (`visor_fx.py`, `armar.py`, `__main__.py`): `python -m jej_paquete armar --fx --salida DIR` y `validar --paquete DIR`. La lógica de `scripts/gen_visor_fx.py` se movió a `visor_fx.py` y el script la invoca; se comprobó que las salidas son byte a byte idénticas a las de la versión anterior (diff recursivo de las 4 versiones, comparación y georef). `armar` valida contra `project-package/1`, recalcula SHA y tamaño de cada archivo, rechaza archivos no declarados o ausentes y confirma que `comparacion-v1-v2.json` coincide con `comparar_c1` y con `c1_esperado_v1_v2.json`.
- **T8** `server/jej_topo/` (`las.py` y `tiff.py` portados de AeroConvert; `cabecera.py` nuevo): versión, formato de punto, conteo, bounds, SHA y CRS declarado (`POR_VERIFICAR`, o `PENDIENTE` si el archivo no trae CRS; nunca `VALIDADO`). Rechaza firma inválida, cabecera truncada, puntos truncados, límites no finitos y TIFF incoherente.

## Qué se portó y de dónde

| Archivo | Origen | Cambios |
|---|---|---|
| `server/jej_topo/las.py` | AeroConvert `f47f588` `apps/formats/las.py` | sin pyproj (EPSG del WKT por estructura), campos `offset_datos` y `longitud_registro`, controles de truncado, sin tamaño de punto por defecto |
| `server/jej_topo/tiff.py` | AeroConvert `f47f588` `apps/formats/tiff.py` | `origen` descuenta el píxel (i, j) del punto de atadura; resto literal |

Licencia MIT © 2026 Cristóbal Muñoz — DovaCrii, verificada en el `LICENSE` de AeroConvert. Detalle en `docs/PROCEDENCIA.md`. No se portó nada de otros repositorios.

## Efecto sobre coordenadas, unidades y precisión

Ninguno sobre `geo-core`, `reglas.py` ni los marcos del ADR 0004. `jej_topo` devuelve coordenadas tal como están en la cabecera, con `unidades: SIN_VERIFICAR` (no asume metros ni EPSG).

## Controles negativos incluidos

Contrato: tres negativos de fixture, rutas inseguras, reloj con fecha sin fuente, `que_no_demuestra` vacío. Paquete: archivo alterado, ausente, no declarado, extra en disco, `indice_sha256` distinto, `es_fixture` ausente, carpeta con contenido, resultado hidráulico que pasa a OBSOLETO al cambiar `route_sha256`, tres corridas con el mismo hash. Topo: firma inválida, cabecera LAS y LAS 1.4 truncadas, puntos truncados y cuenta declarada de más, límites NaN, 40 000 VLR declarados, TIFF truncado, BigTIFF con offsets distintos de 8, WKT sin autoridad. Aislamiento por AST: ni `jej_kernel` ni `jej_hidraulica` importan `jej_paquete` ni `jej_topo`; `jej_topo` no importa Django, otros paquetes `jej_*` ni pyproj.

## Desviaciones y límites

1. El tercer negativo del contrato («archivo referenciado faltante») es de forma (falta `modelo.glb` en una versión). Que una ruta referenciada esté en `archivos` y que el archivo exista en disco con su SHA lo comprueba `jej_paquete.validar` (con sus propios negativos), no el esquema.
2. `armar` solo implementa `--fx`; no hay modo con datos reales (decisión D3).
3. Los archivos de texto que escribe el generador del visor y el motor hidráulico se escriben con `write_text`, que en Windows usa CRLF: sus SHA son estables entre corridas en la misma plataforma, pero pueden diferir entre Windows y Linux. `paquete.json` sí se escribe con LF. No se cambió el comportamiento previo del generador para no alterar la salida del visor.
4. `datos_locales/` del worktree es un enlace al `datos_locales/` del repositorio principal; `pixi run gen-visor-fx` (y por tanto `e2e-visor`) escribe ahí datos FIXTURE idénticos a los que generaba antes (gitignorados).
5. `jej_topo` lee lo declarado; no valida EPSG, datum ni unidades (C-15 abierta). `candidato_cog` no verifica el orden de los IFD. Los LAZ/COPC de prueba son solo cabecera sintética (no hay datos comprimidos): la verificación de tamaño de la sección de puntos se omite en ellos. El oráculo `pdal info` está escrito y no se ejecutó (sin `pdal` en el entorno por defecto).
6. Los lectores portados se probaron solo con archivos sintéticos; no con archivos de escáneres o fotogrametría reales.
7. No se afirma «sin regresiones»: las pruebas existentes pasan con los conteos de la tabla, y `web-viewer/` no cambió.
