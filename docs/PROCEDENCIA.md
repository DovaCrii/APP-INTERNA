# Procedencia del código portado

Registro de archivos portados de repositorios externos (ADR 0010, ADR 0028). Cada archivo portado lleva al inicio la línea «Portado de <repo> <commit> <ruta> — MIT © 2026 Cristóbal Muñoz — DovaCrii».

| Archivo en APP-INTERNA | Repositorio | Commit | Ruta de origen | Licencia y aviso | Adaptaciones |
|---|---|---|---|---|---|
| `server/jej_topo/las.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/las.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Sin pyproj: el EPSG del WKT se lee de su estructura (`_epsg_de_wkt` reescrito); campos nuevos `offset_datos` y `longitud_registro`; controles de cabecera truncada; se quitó el tamaño de punto por defecto (34) y una cifra no verificada del docstring |
| `server/jej_topo/tiff.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/tiff.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | `origen` descuenta el píxel (i, j) del punto de atadura cuando hay escala; resto literal (solo formato por ruff) |

Notas:
- `server/jej_topo/cabecera.py` y todo `server/jej_paquete/` son código nuevo de APP-INTERNA (no portado). Los constructores de archivos de `server/tests/topo/constructor.py` se escribieron desde la especificación, no se copiaron de AeroConvert.
- AeroConvert está bajo licencia MIT, © 2026 Cristóbal Muñoz — DovaCrii (archivo `LICENSE` del repositorio, verificado el 2026-12-10). Los dos archivos portados no tenían cambios locales respecto de ese commit (`HEAD` de AeroConvert).
