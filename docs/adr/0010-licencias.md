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
