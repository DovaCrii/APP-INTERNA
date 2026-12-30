# Imagen del ingreso

Archivo: `inicio_sofos_v04.png` (1464 x 1074, sin modificar; SHA-256 `5a5bafb45b8d7758218bdbdd9dad4a29a77e2f9f3c78405e9ed12787daf5483b`).
Origen: material propio de SOFOS.
El usuario autorizó incluirla en este repositorio público el 30-12-2026 («Sí, autorizo»). No recortar ni recolorear.

# Templo del fondo de Inicio (FIXTURE)

Material propio y sintético: un templo dórico inventado, que no reproduce ningún edificio.

© 2026 Cristobal Muñoz Montiel. Todos los derechos reservados. Alcanza a `templo.js`, `templo.bin` y las imágenes `templo_*.webp`.

Archivos en `viewer/`:

| Archivo | Origen | SHA-256 |
|---|---|---|
| `templo.bin` (mallas; la nube la muestrea `templo.js`) | `python scripts/gen_templo_fx.py --web` | `817c828d01ff76d8909a17f32add5d7afee693fa75f73a7df1e5d44c4de075a8` |
| `templo_1600.webp` (1600 x 1000, con transparencia) | `node scripts/afiche-templo.mjs` desde `web-viewer` | `e9b3cabb3c5b44f06232b07a43b88dc55eac57ad4eb037265d046613cd47ee99` |
| `templo_800.webp` (800 x 500, con transparencia) | la misma orden | `49a8f85a23aa2685d6ec874ae6d7c6991e18a2835ac9d5feb474196fdbd65459` |

`templo.js` lo dibuja con WebGL2. Al regenerar, actualizar estas huellas (lo comprueba `test_gen_templo_fx.py`).
