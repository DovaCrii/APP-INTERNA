# ADR 0010 — Licencias de código y componentes de terceros

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: ADR 0025 (lista esta ADR como pendiente antes de H8); ADR 0028; decisiones por delegación del 2026-12-10 (betaSigmaSlurryFoam, MFiX, OpenFOAM).

## Contexto
APP-INTERNA incorpora código portado de repositorios del propio autor y puede usar librerías y programas de terceros con licencias distintas.

## Decisión
- MIT (o equivalente permisivo): se puede portar el código al repositorio, conservando el aviso de autoría al inicio de cada archivo y registrándolo en `docs/PROCEDENCIA.md`. Código propio del usuario: aviso «MIT © 2026 Cristóbal Muñoz — DovaCrii».
- LGPL: solo como librería enlazada dinámicamente o como proceso aparte, sin copiar su código al repositorio.
- GPL y AGPL: solo como servicio o proceso separado (p. ej. OpenFOAM), sin enlazar ni versionar su código en el repositorio; la comunicación es por archivos o protocolos.
- Sin licencia declarada: no se usa (betaSigmaSlurryFoam) hasta tener permiso escrito del autor.
- Licencia por verificar (MFiX): se verifica antes de usarla, dentro del spike correspondiente.
- Código ajeno que exige conservar avisos de terceros (AeroPlanner: aviso de Ferran Basora): se conservan ambos avisos.
- Repositorios Aero* sin autorización para portar (AeroNexo, AeroLink): solo ideas, nunca código.

## Consecuencias
- Cualquier PR que porte código declara el repositorio, commit y ruta de origen, y actualiza `docs/PROCEDENCIA.md`.
- Revisar la licencia de cada dependencia nueva antes de agregarla a `pixi.toml`.

## Alternativas descartadas
- Copiar sin registro de procedencia (impide auditar el origen).
- Prohibir todo copyleft incluso como proceso separado (descarta OpenFOAM sin necesidad).

## Anexo (2026-12-29): componentes del entorno `servidor` (encargo 36)

Entorno solo `linux-64`, desde conda-forge, resuelto con el grupo `producto` (mismas versiones que `default`).
Versiones y licencias tomadas de los metadatos registrados en `pixi.lock`; no se instaló ni ejecutó ninguno.

| Componente | Versión | Licencia declarada | Forma de uso |
|---|---|---|---|
| nginx | 1.31.11 | BSD-2-Clause | proceso separado |
| psycopg y psycopg-c | 3.3.11 | LGPL-3.0-only | librería enlazada dinámicamente |
| psycopg-pool | 3.3.4 | LGPL-3.0-or-later | librería |
| libpq | 19.0 | PostgreSQL | librería (cliente) |

Dependencias que arrastran (mismas reglas):
- LGPL: `libiconv` 1.18 (LGPL-2.1-only), `keyutils` 1.6.3 y `libntlm` 1.8 (LGPL-2.1-or-later).
- Doble licencia: `libfreetype` 2.15.0 (GPL-2.0-only **o** FTL); se usa bajo FTL.
- Permisivas: `krb5`, `fontconfig`, `libdeflate`, `libxml2`, `libxslt` (MIT); `lerc` (Apache-2.0); `libedit` (BSD-2-Clause);
  `libwebp-base`, `pcre2` (BSD-3-Clause); `cyrus-sasl` (BSD-3-Clause-Attribution); `openldap` (OLDAP-2.8); `libgd` (GD);
  `libjpeg-turbo` (IJG, BSD-3-Clause y Zlib); `libpng` (zlib-acknowledgement); `libtiff` (HPND).
- Tipografías: `font-ttf-inconsolata` y `font-ttf-source-code-pro` (OFL-1.1), `font-ttf-ubuntu` (Ubuntu-font-1.0),
  `font-ttf-dejavu-sans-mono`, `fonts-conda-forge` y `fonts-conda-ecosystem` (declaradas BSD-3-Clause).

Los binarios no se versionan ni se redistribuyen: se descargan en el servidor según `pixi.lock`.

## Anexo (2026-12-29): recursos de SOFOS Viewer (ADR 0050)

Estado al 2026-12-29: entran los logos, los íconos y la copia local de Inter; `@fontsource/inter` y `dejavu-mono` no se instalan.

| Recurso | Versión | Licencia | Condición |
|---|---|---|---|
| `@fontsource/inter` | 6.0.1 | OFL-1.1 | se sirve localmente con su texto de licencia |
| `@fontsource/dejavu-mono` | 6.0.1 | Bitstream Vera (declarada por el paquete) | entra solo con la licencia completa de DejaVu, incluidos los avisos de Arev; si no, se mantiene IBM Plex Mono |
| Logos SOFOS (tres SVG) | — | marca no inscrita, sin búsqueda de registros; sin licencia de uso definida | publicación autorizada por el usuario el 2026-12-29 (riesgo aceptado, ADR 0050) |
| Íconos SOFOS (SVG usados por el visor de datos) | — | propios; sin licencia de uso para terceros | publicación autorizada por el usuario el 2026-12-29 (ADR 0050); copia byte a byte, SHA-256 en `web-viewer/src/ui/iconos/sofos/LEEME.md` |
| Inter (`Inter.woff2`) | variable | SIL OFL 1.1 | copia local de los recursos de SOFOS (origen: Blender 4.5); copyright 2020 The Inter Project Authors |

Las versiones y licencias de los paquetes vienen del registro npm consultado al planificar (2026-12-29); no se instalaron ni se revisaron sus archivos.

## Nota (2026-12-30): recursos del templo de SOFOS Viewer (encargo 61)

No cambia la decisión de esta ADR. Los recursos del templo del fondo de Inicio (`templo.js`, `templo.bin` y las
imágenes `templo_*.webp`; © 2026 Cristobal Muñoz Montiel) son todos los derechos reservados: excepción decidida por
el titular. El aviso está en `server/viewer_ui/static/ORIGEN.md`.

## Anexo (2026-12-31): conversión en el servidor (encargo 66, ADR 0055)

Solo `linux-64`. Versiones y licencias leídas de `pixi.lock` (entorno `geo`); el entorno de conversión lo fija T0 y este anexo se revisa con él. No se instaló ni ejecutó ninguno.

| Componente | Versión | Licencia declarada | Forma de uso |
|---|---|---|---|
| PDAL y python-pdal | 2.10.2 / 3.5.5 | BSD-3-Clause | librería |
| IfcOpenShell | 0.8.5 | LGPL-3.0-or-later | librería enlazada dinámicamente |
| pye57 | 0.6.0 | MIT (ADR 0048) | librería |
| TBB | 2023.2.0 | Apache-2.0 | librería enlazada dinámicamente |
| libgcc | 16.2.0 | GPL-3.0-only con excepción de GCC | librería de ejecución |
| PotreeConverter | 2.1.5 | BSD-2-Clause (con LASzip, Brotli y json bajo las suyas) | proceso separado, compilado en el servidor |

`pyquaternion` y las herramientas de compilación: licencia NV hasta T0. El binario de PotreeConverter no se versiona ni se redistribuye.
