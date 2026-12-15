# ADR 0043 — Aislamiento entre proyectos y membresías

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: ficha O-5 «revisión en bloque de ADR» (Opus 5.5), decisiones D-43 (a) y D-43b (a); ficha E-B T3. Fichas no versionadas en `main` (rama `docs-fichas-piloto-lan` o informe del planner); NV
- Relación: cita ADR 0029 (incidencias), 0030 (visibilidad del Mandante), 0040 (códigos HTML) y 0042 (presentación del Mandante)

## Contexto
- [H] La API de Registro y la de Seguimiento responden 403 igual a «no es miembro» y a «proyecto o entregable desconocido» (`server/registro/api.py`: `_proyecto` y `_entregable` lanzan `SinPermiso`; `server/seguimiento/api.py`: `_proyecto` y `_perfil`, docstring «403 sin permiso (rol o no miembro)»). Con eso no se revela qué existe, pero un 403 sí confirma que la ruta existe y el HTML tendrá 404 (ADR 0040).
- [H] `asignar_membresia` exige `administracion.membresias`, que hoy tiene solo el rol ADMIN (`server/accounts/roles.py`); cualquier ADMIN de un proyecto puede otorgar ADMIN.
- [H] `User` no tiene campo `tipo` (`server/accounts/models.py`: `class User(AbstractUser): pass`); nada impide dar un rol interno a una cuenta de cliente.
- [H] `Membership.clasificacion_max` existe, pero solo aparece en su definición y migraciones: ningún código de `server/` la lee ni la aplica como filtro.

## Decisión
1. **D1 — 404 para el no miembro.** Un usuario autenticado que no es miembro, o que pide un proyecto inexistente, recibe 404 con cuerpo idéntico en el HTML y en las dos API (Registro y Seguimiento). 403 queda solo para un miembro sin permiso para la acción. Sin sesión, 401 en la API y 302 en el HTML (ADR 0040).
2. **D2 — quién otorga ADMIN.** Solo «Dirección global», definida en el piloto como `is_superuser`, otorga el rol ADMIN. «Dirección global» **no** es el rol `DIRECCION` de `server/accounts/roles.py` (ese es un rol por proyecto, tratado como Coordinador BIM). Un ADMIN de proyecto conserva `administracion.membresias` y por tanto asigna los demás roles (hoy `asignar_membresia` permite cualquier rol de `roles.ROLES`; el bloqueo de ADMIN es parte de lo decidido aquí y NV hasta su implementación); el resto de sus permisos (registro, lectura de diseño y topografía) no cambia (NV: no se revisó el catálogo completo). No se quita el último ADMIN de un proyecto. La auditoría de membresías guarda `antes` y `despues`. Revocar es una acción explícita, nunca un efecto lateral.
3. **D3 — tipo de usuario.** `User.tipo` toma los valores interno o externo. Una cuenta externa solo puede recibir el rol `CLIENTE_OBSERVADOR`; cualquier otro da 422. Se mantiene una matriz rol × endpoint × {no miembro, anónimo} como control (ficha E-B T3).
4. **Fuera de este ADR:** `clasificacion_max` (compuerta aparte).

## Consecuencias
- Las pruebas que hoy esperan 403 para «no miembro» o «proyecto desconocido» cambian a 404 y se declaran.
- Se necesita una migración para `User.tipo`; el valor de las cuentas existentes lo decide el usuario (no se asume).
- Tensión declarada: para un Mandante miembro que pide una acción que su rol no permite, la API da 403 (D1) y la vista HTML da 404 (ADR 0040 y 0030). Es deliberado, pero distinto; el ADR 0040 lo recoge.
- Reversible hasta que existan datos reales.

## Alternativas descartadas
- 403 uniforme: confirma la existencia de la ruta y no coincide con el 404 del HTML.
- Que cualquier ADMIN otorgue ADMIN: escala privilegios sin control de la dirección.

## Qué NO se afirma
- Aislamiento completo entre proyectos más allá de lo que cubra la matriz de pruebas.
- Que `clasificacion_max` esté aplicada.
