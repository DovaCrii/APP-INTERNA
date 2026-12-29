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
