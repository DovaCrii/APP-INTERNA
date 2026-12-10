# Procedencia del código portado

Registro de archivos portados de repositorios externos (ADR 0010, ADR 0028). Cada archivo portado lleva al inicio la línea «Portado de <repo> <commit> <ruta> — MIT © 2026 Cristóbal Muñoz — DovaCrii».

| Archivo en APP-INTERNA | Repositorio | Commit | Ruta de origen | Licencia y aviso | Adaptaciones |
|---|---|---|---|---|---|
| `server/jej_topo/las.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/las.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Sin pyproj: el EPSG del WKT se lee de su estructura (`_epsg_de_wkt` reescrito); campos nuevos `offset_datos` y `longitud_registro`; controles de cabecera truncada; se quitó el tamaño de punto por defecto (34) y una cifra no verificada del docstring |
| `server/jej_topo/tiff.py` | AeroConvert | `f47f588a0b9d871b602322e1e841168f5a263cb3` | `apps/formats/tiff.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | `origen` descuenta el píxel (i, j) del punto de atadura cuando hay escala; resto literal (solo formato por ruff) |
| `server/accounts/roles.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/accounts/roles.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | De `Group` + permisos de modelo a una matriz acción → roles por `Membership.rol`; solo se conserva la lección (lista blanca, nunca patrón `view_*`); sin permisos de modelos que APP-INTERNA no tiene |
| `server/registro/almacen.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/storage.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Sin gettext; lista de formatos reducida (sin ifczip/IDS); validación de MIME declarado (nueva); raíz `settings.ALMACEN_DIR`; clave solo por SHA-256 |
| `server/registro/models.py` | AeroBim | `b7ded835434255c1bff86dbffa71ec873d92495e` | `services/api/apps/documents/models.py` | MIT © 2026 Cristóbal Muñoz — DovaCrii | Solo el esqueleto Entregable → Revision; el archivo vive en `core.SourceFile`; sin idoneidad ISO 19650 ni su tabla de avance (valores sin fuente), sin transmittals/observaciones |

Notas:
- `server/jej_topo/cabecera.py` y todo `server/jej_paquete/` son código nuevo de APP-INTERNA (no portado). Los constructores de archivos de `server/tests/topo/constructor.py` se escribieron desde la especificación, no se copiaron de AeroConvert.
- Concepto (no código) tomado de AeroBim: bloqueo tras N fallos de `accounts/bloqueo.py` (AXES_FAILURE_LIMIT=5, enfriamiento de 15 min); implementación propia, sin django-axes (ver informe).
- AeroBim: licencia MIT © 2026 Cristóbal Muñoz — DovaCrii (`LICENSE`, verificado el 2026-12-10); los tres archivos portados no tenían cambios locales respecto del commit citado.
- AeroConvert está bajo licencia MIT, © 2026 Cristóbal Muñoz — DovaCrii (archivo `LICENSE` del repositorio, verificado el 2026-12-10). Los dos archivos portados no tenían cambios locales respecto de ese commit (`HEAD` de AeroConvert).
