# Procedencia del código portado

Registro de archivos portados de repositorios externos (ADR 0010, ADR 0028). Cada archivo portado lleva al inicio la línea «Portado de <repo> <commit> <ruta> — MIT © 2026 Cristóbal Muñoz — DovaCrii».

| Archivo en APP-INTERNA | Repositorio | Commit | Ruta de origen | Licencia y aviso | Adaptaciones |
|---|---|---|---|---|---|
| `server/jej_topo/las.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/las.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Sin pyproj: el EPSG del WKT se lee de su estructura (`_epsg_de_wkt` reescrito); campos nuevos `offset_datos` y `longitud_registro`; controles de cabecera truncada; se quitó el tamaño de punto por defecto (34) y una cifra no verificada del docstring |
| `server/jej_topo/tiff.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/tiff.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | `origen` descuenta el píxel (i, j) del punto de atadura cuando hay escala; resto literal (solo formato por ruff) |
| `server/accounts/roles.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/accounts/roles.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | De `Group` + permisos de modelo a una matriz acción → roles por `Membership.rol`; solo se conserva la lección (lista blanca, nunca patrón `view_*`); sin permisos de modelos que APP-INTERNA no tiene |
| `server/registro/almacen.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/storage.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Sin gettext; lista de formatos reducida (sin ifczip/IDS); validación de MIME declarado (nueva); raíz `settings.ALMACEN_DIR`; clave solo por SHA-256 |
| `server/registro/models.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/models.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Solo el esqueleto Entregable → Revision; el archivo vive en `core.SourceFile`; sin idoneidad ISO 19650 ni su tabla de avance (valores sin fuente), sin transmittals/observaciones |
| `server/jej_topo/ifc_georef.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/ifc.py` (L119-225 y L259-288: `_georreferencia`, `_giro_en_grados`, `_nombre_de_crs`, `_situa`, `_numero`, `_grados`) | MIT © 2026 Cristóbal Muñoz — DovaCrii | Python puro sin ifcopenshell; `_grados` corregido (el signo vale para todos los componentes distintos de cero; signos mezclados o fuera de rango dan None); valores ausentes None (nunca 1 ni 0); NaN e infinitos rechazados; `epsg_de_nombre` solo con `EPSG:<dígitos>` exacto; se agregó `parametros_desde_map_conversion` (unidades obligatorias, sin Scale por defecto), código nuevo |
| `worker/jej_worker/ifc_cabecera.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/ifc.py` (lectura de `IfcMapConversion`, `IfcSite` y `_del_tipo` tolerante a IFC2X3) | MIT © 2026 Cristóbal Muñoz — DovaCrii | Solo georreferencia (sin conteos, unidades de masa ni proyecto); lee `TrueNorth` y `IfcProjectedCRS.MapUnit` (nuevo); devuelve {"error"} si el IFC no abre; ifcopenshell (LGPL) enlazado dinámicamente, ADR 0010 |

Notas:
- `server/jej_topo/cabecera.py` y todo `server/jej_paquete/` son código nuevo de APP-INTERNA (no portado). Los constructores de archivos de `server/tests/topo/constructor.py` se escribieron desde la especificación, no se copiaron de AeroConvert.
- Concepto (no código) tomado de AeroBim: bloqueo tras N fallos de `accounts/bloqueo.py` (AXES_FAILURE_LIMIT=5, enfriamiento de 15 min); implementación propia, sin django-axes (ver informe).
- AeroBim: licencia MIT © 2026 Cristóbal Muñoz — DovaCrii (`LICENSE`, verificado el 2026-12-10); los tres archivos portados no tenían cambios locales respecto del commit citado.
- AeroConvert está bajo licencia MIT, © 2026 Cristóbal Muñoz — DovaCrii (archivo `LICENSE` del repositorio, verificado el 2026-12-10). Los dos archivos portados no tenían cambios locales respecto de ese commit (`HEAD` de AeroConvert).
- AeroBim re-verificado el 2026-12-10: `git -C D:\I+D\AeroBim rev-parse HEAD` = `b7ded835434255c1bff86dbffa71ec873d92495e`; `git status --porcelain services/api/apps/documents/ifc.py` vacío (sin cambios locales); último commit que tocó el archivo: `82a9b37ee7b9ba11b9cd18493aa10832bbff6a5c`. Se cita el HEAD (el archivo portado es idéntico en ambos).

## Documentos de rescate (no portan código)

- **AeroGeo (MIT) — documento de rescate del proceso GNSS** (2026-12-15): `docs/topo/PROCESO_GNSS_AEROGEO.md`. Es documentación descriptiva; no se copió código, datos, binarios, catálogo CRS ni valores numéricos de AeroGeo (ADR 0034: integración por manifiesto). Licencia de AeroGeo: MIT, © 2026 Cristóbal Muñoz — DovaCrii (`LICENSE` y `pyproject.toml` L6, verificados el 2026-12-15). AeroGeo no es repositorio Git: la huella citable es `sha256_arbol` de `D:\I+D\AeroGeo` = `b5d98edda17e2aee44deeca7cc07c5c09dce06b78689b4600a26ece7c10559b5` (función `worker/jej_worker/aerogeo_ingerir.py`; excluye cachés, `.git` y `.venv`; calculada dos veces con el mismo resultado).

## Parche sobre código de terceros: PotreeConverter (encargo 66, 2026-12-31)

- Archivo: `deploy/sofosviewer/instalacion/potree-2.1.5-linux.patch`. Reproduce líneas de `Converter/src/indexer.cpp`.
- Origen: https://github.com/potree/PotreeConverter, etiqueta 2.1.5, commit `c2cb61843bf2b901e8e257874b1a6dcf67792fb2`.
- Adaptación: 4 asignaciones `std::string = json` pasan a `.get<std::string>()` para que compile en Linux. Además, al compilar se define `__debugbreak` (sin cambiar el código). Versión declarada: `2.1.5+sofos.1`.
- El repositorio no incluye ni redistribuye el código completo ni el binario: `compilar-potree` obtiene el código y compila en el equipo que lo usa. LASzip, Brotli y json vienen con sus propias licencias.
- Licencia: BSD-2-Clause. Texto del `LICENSE` de ese commit:

```
Copyright 2020 Markus Schütz

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
