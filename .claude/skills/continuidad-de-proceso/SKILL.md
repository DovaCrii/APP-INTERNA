---
name: continuidad-de-proceso
description: Deja y retoma el estado de un proceso largo (bloques, ramas locales, PR, pendientes del usuario, próximo paso) en `knowledge/CONTINUIDAD.md`, para que otra sesión o un compactado pueda seguir sin perder el hilo. Úsala al cerrar un bloque, antes de pausar o subir, y al iniciar o reanudar una sesión («continuar», «retomar», «dónde quedamos»). Va junto con `avanzar-por-bloques`.
---
El archivo `knowledge/CONTINUIDAD.md` es un registro vivo y corto; no reemplaza `knowledge/ESTADO.md` (estado del producto y línea base) ni los ADR. Contiene solo lo necesario para reanudar.

## Al reanudar (primero)
1. Lee `knowledge/CONTINUIDAD.md`, `knowledge/ESTADO.md` y `CLAUDE.md`.
2. Contrasta con la realidad antes de confiar en el archivo: `git fetch origin`, `git worktree list`, `git status -sb` por worktree, `git log --oneline origin/main..<rama>` por rama local y `gh pr list --state open`. Lo que contradiga al archivo manda la realidad; corrige el archivo.
3. Reconstruye la lista de bloques con `update_plan` desde la sección «Bloques» y avisa al usuario de las diferencias encontradas.
4. Nunca retomes una acción irreversible (subir, abrir PR, fusionar, borrar, retirar worktrees) por lo que diga el archivo: solo con autorización explícita del usuario en chat.

## Al cerrar un bloque o pausar (obligatorio)
Actualiza solo estas secciones, con fecha y marcas [H] verificado, [E] estimación, [S] suposición, NV no verificado:
- **Bloques:** tabla `bloque | estado | dónde (rama/carpeta) | commit o huella | verificación`.
- **Ramas y PR:** ramas locales sin subir (con su base), PR abiertos (número, commit final, estado de CI), lo ya fusionado.
- **Pendiente del usuario:** decisiones y acciones que solo él puede hacer (credenciales, términos de proveedores, licencias, aceptar ADR, autorizar PR).
- **Próximo paso:** una sola acción siguiente, con el primer comando o la primera pregunta.
- **No afirmar:** qué no se ha verificado ni demostrado (precisión, aptitud para entregables, C-15, términos de uso).

## Contexto de la sesión
- Antes de compactar la conversación, o cuando el contexto vaya hacia la mitad, actualiza `knowledge/CONTINUIDAD.md` (sección «Próximo paso» incluida): un compactado no debe llevarse el estado.
- Tras compactar o reanudar, aplica «Al reanudar»: contrasta con `git` y `gh`; el resumen de la conversación no reemplaza al registro ni a la realidad.

## Reglas del registro
- Sin secretos: ni contraseñas, ni usuarios de servicio, ni tokens, ni rutas con credenciales, ni contenido de archivos de credenciales. Solo describe que existen y que se custodian fuera del repo.
- Sin datos de clientes ni del piloto.
- Sin inventar: si no se verificó, NV. Las huellas y commits se copian de la herramienta, no de memoria.
- Cambios en `knowledge/CONTINUIDAD.md` van en una rama de documentación y se suben solo con autorización del usuario, con su PR aparte.
- Máximo ~80 líneas: si crece, mueve el historial a `docs/INFORME_ENCARGO<n>.md` y deja un enlace.

## Informe al pausar
Tres líneas: qué quedó hecho y verificado, qué queda en espera y de quién, y la pregunta única que necesita respuesta.
