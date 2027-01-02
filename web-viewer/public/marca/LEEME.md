# Marca: Levantamiento Digital · LAB (íconos)

Copia byte a byte de dos archivos del kit de marca interno (`levantamiento_digital/svg/`), copiados el 2026-12-10.
Solo estos dos archivos: el repositorio es público y no incluye nada más del kit (sellos, PNG, firma de correo, script generador).

| Archivo | SHA-256 |
|---|---|
| `LD_icono_claro.svg` | `3F75CA50B8FDA38BCA6122ED56675AA4683714133D48E6BE6F160620694B1864` |
| `LD_icono_oscuro.svg` | `5E7484C6143D7EAB6A3E9BFB5F91C6BD3AF4F55103B5F30350995CD19B5592F6` |

Los SVG llevan `xmlns="http://www.w3.org/2000/svg"`: es un espacio de nombres, no una petición de red.

## Reglas de uso (de `README_USO.md` del kit)
- **Claro u oscuro:** versión **claro** sobre fondos claros; versión **oscuro** sobre fondos oscuros. En el visor: favicon claro; cabecera (siempre azul oscuro en ambos temas) con el ícono oscuro. La cabecera de gestión también usa el ícono oscuro. En SOFOS Viewer, las pantallas de entrada y cuenta usan el ícono oscuro a 32 px (ADR 0050, enmienda 2027-01-01).
- **Tamaño mínimo:** el sello completo 120 px; bajo eso se usa el **ícono** (aquí 28 px).
- **Espacio libre:** alrededor, al menos el alto de la banda del nombre.
- **No deformar ni cambiar los colores** (Blue Marble: océano #0B3D6E / #0B2F57, azul #1F6FA8, atmósfera #58B7E6 / #EAF4FB, tierra #2A9D8F). Sin sombras ni efectos.
- El sello no reemplaza el logo de la empresa ni el rótulo de las láminas.
- En la aplicación, el nombre va en IBM Plex Sans 600 (OFL-1.1, ADR 0046). El kit original usa Space Grotesk Bold, que aquí ya no se distribuye.

# Marca: SOFOS Viewer (solo la página del visor de datos, ADR 0050)

Copia byte a byte de tres SVG de SOFOS, con autorización del usuario (2026-12-29). Marca no inscrita; ver el ADR 0050. No deformar ni recolorear. La letra Inter va con su licencia en `../licencias/OFL-Inter.txt`.

| Archivo | Uso | SHA-256 |
|---|---|---|
| `sofos_atlas_horizontal_oscuro.svg` | cabecera | `b978bf9b427649c9b19c64b9c799fe7bf692fd100e5d21002f92abbbadb2ac33` |
| `sofos_atlas_16px_oscuro.svg` | cabecera en teléfono y favicon con tema oscuro | `433f141c9d6353704e96fc6aff72b169fab53f802e593bebb57ea5118388b3db` |
| `sofos_atlas_16px_claro.svg` | favicon con tema claro | `60b385671b99f17d17bac337f4896ed6cca0b7bd46abec51f4a8266b1382ff72` |
