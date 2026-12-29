# ADR 0049 — Segundo factor para las cuentas sin clasificar

- Estado: propuesto (2026-12-29; decide el usuario)
- Fecha: 2026-12-29
- Origen: auditoría de seguridad previa a la publicación (tarea T3)
- Relación: cambia el punto 5 de la enmienda del 2026-12-28 del ADR 0043

## Contexto
El segundo factor solo se exigía a las cuentas INTERNO. Una cuenta antigua sin clasificar (`tipo` nulo) entraba solo con la contraseña y conservaba sus membresías.

## Decisión
Se exige el segundo factor a toda cuenta que no sea EXTERNO, en la web y en la API. Una cuenta sin clasificar sigue sin recibir roles nuevos.

La regla para EXTERNO no cambia (opcional); queda pendiente de decisión del usuario, igual que el cierre por inactividad.

## Consecuencias
- Al actualizar, una cuenta sin clasificar debe activar el segundo factor en su siguiente petición.
- Quien sea externa y esté sin clasificar se clasifica con `cuenta clasificar` antes de publicar.

## Alternativas descartadas
- Mantener la regla y depender de que la guía obligue a clasificar todas las cuentas: un olvido deja una cuenta solo con contraseña.
