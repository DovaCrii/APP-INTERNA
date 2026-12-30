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

## Enmienda 2026-12-28 (usuario; encargo 35): superusuario y segundo factor
Decisiones U2 a U5 de la ficha E35/E36, aprobadas el 2026-12-24.
1. **Superusuario.** En producción no ingresa ni conserva sesión por la web y `/admin/` no se publica: opera solo por comandos. Por eso D2 (otorgar ADMIN) se ejerce en producción con `manage.py membresia`.
2. **Segundo factor (TOTP, RFC 6238).** Obligatorio para las cuentas INTERNO; opcional para el resto. Lo exigen la pantalla y la API de ingreso. El secreto se guarda sin cifrar en la base (limitación declarada). Perder el teléfono se resuelve con `cuenta restablecer --quitar-segundo-factor`.
3. **Contraseña.** Mínimo 15 caracteres. La temporal vence a las 72 h y obliga a cambiarla.
4. **`clasificacion_max`.** Eliminado (migración `accounts.0005`): ningún código lo leía.
5. **Sin clasificar.** Una cuenta con `tipo` nulo no recibe roles nuevos y no está obligada al segundo factor; las membresías que ya tenía se mantienen hasta clasificarla.

## Enmienda 2026-12-28 (usuario; encargo 35-ext): invitaciones y «Personas»
El usuario aprobó la maqueta de «Personas» y que solo se invite personal interno con enlace de un solo uso.
1. **Quién invita:** el ADMIN del proyecto (`administracion.membresias`). La matriz no cambia.
2. **Roles ofrecidos:** todos salvo ADMIN y Mandante. ADMIN se sigue otorgando solo por comando.
3. **Cuentas:** además del comando, la invitación crea cuentas, siempre INTERNO y sin clave temporal (la persona elige la suya).
4. **Enlace:** 32 bytes aleatorios; en la base solo su SHA-256. Vence a las 72 h, se muestra una vez y abrirlo no lo consume. Deja de servir si se anula, vence, se crea otro, el proyecto se cierra o quien invitó perdió el permiso.
5. **Riesgo aceptado:** quien intercepte el enlace puede usarlo primero; el invitado verá que ya no sirve y «Personas» muestra la cuenta creada para quitarla.

## Enmienda 2026-12-30 (usuario; ADR 0054): acceso por emisión en SOFOS Viewer
Vale solo para la aplicación viewer.
1. El Revisor ve solo las versiones emitidas a su membresía y en revisión; lo demás responde 404 en lista, página, datos, miniatura e Inicio.
2. El destinatario es la membresía: al quitarla se borra su acceso, y volver a agregarla no lo devuelve.
3. La pantalla «Accesos» solo muestra proyectos donde quien mira es ADMIN.
