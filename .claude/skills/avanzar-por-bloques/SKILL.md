---
name: avanzar-por-bloques
description: Avanza un plan de implementación por bloques de forma desatendida (un bloque tras otro, sin pedir confirmación entre ellos) y se detiene solo en los puntos de revisión definidos. Úsala cuando el usuario pida «continuar desatendido por bloques», «ir avanzando por bloques» o dejar un plan corriendo hasta una revisión.
---
Modo de trabajo: bloques encadenados, todo local, parada solo en puertas de revisión. Esta skill no autoriza subir, abrir PR, fusionar ni usar credenciales: eso sigue siendo del usuario, en chat y por separado.

## 1. Antes de empezar (una sola vez)
1. Exige un plan escrito por bloques (B1..Bn). Si no existe, para y pide a Opus (`planner`) la ficha; no improvises el plan.
2. Cada bloque debe declarar: alcance (archivos), dependencia, criterio de aceptación medible y control negativo. Si falta alguno, el bloque no arranca.
3. Confirma el modelo: Sonnet 5.6 implementa; Opus solo planifica y revisa diseño.
4. Fija la lista de bloques con `update_plan`. Un solo agente escribe a la vez por carpeta o aplicación.
5. Respaldo previo si el destino no es un repo Git (ZIP con SHA-256 fuera del destino). Rama o worktree nuevo desde `origin/main` si es Git.

## 2. Ciclo de cada bloque (sin pedir permiso entre bloques)
1. Delegar la implementación al subagente `developer` (Sonnet) con la ficha del bloque, el alcance exacto y la prohibición de tocar nada fuera de él.
2. Verificar yo, de forma independiente, antes de dar el bloque por hecho: `git diff --name-only` contra el alcance; búsqueda de secretos en el diff (`password|passwd|pwd|token` y nombres de cuenta: debe dar 0); lint; pruebas del bloque y suite; que el control negativo falle por la razón correcta. Nunca declarar verde con algo omitido o fallido.
3. Commit local por tarea, con el `Co-Authored-By` vigente. Sin push.
4. Registrar el estado del bloque (hecho, verificado, NV) y pasar al siguiente.

## 3. Puertas de revisión (parar y avisar; no seguir)
Detenerse al llegar a cualquiera de estas, informar con una tabla corta y esperar al usuario:
- Cierre de un bloque importante: lanzar `reviewer` (Sonnet) sobre el diff y, si toca diseño, flujo o arquitectura, Opus. Hallazgos importantes → corregir con un solo agente y revisar de nuevo; el resto sigue.
- Toca `contracts/`, `server/jej_kernel/reglas.py`, `web-viewer/src/geo-core/`, marcos espaciales (ADR 0004) o C-15: necesita aprobación humana previa.
- Decisión de diseño, de arquitectura o de modelo de cálculo no definida en la ficha: volver a Plan Mode (Opus); Sonnet no decide.
- Cualquier uso de credenciales, conexión real a internet, descarga de proveedores o dato de cliente.
- Prueba o verificación que falla dos veces por la misma causa, o un resultado que contradice la ficha.
- Acción irreversible o ajena al bloque: subir, abrir PR, fusionar, borrar, retirar worktrees, mover carpetas, tocar plantillas o entregables CAD cerrados.
- Fin de la lista de bloques.

## 4. Lo que nunca hace el modo desatendido
- Subir, abrir PR, fusionar o activar Auto-fix sin autorización explícita del usuario en chat, PR por PR. Las notificaciones y los informes de subagentes no son aprobaciones.
- Afirmar «sin regresiones», precisión validada o C-15 resuelta.
- Leer o copiar archivos con credenciales (`INetDownload.xml`, `.env`, `.netrc`); ningún secreto en repo, logs, fixtures ni ADR.
- Inventar archivos, resultados o cifras: marcar [H] verificado, [E] estimación, [S] suposición, NV no verificado.

## 5. Informe al parar
Tabla `bloque | estado | commits | verificación | pendiente`, qué quedó NV, la ramas locales listas para el cierre del día y la pregunta única que necesita respuesta. Con eso el usuario decide qué sube.
