# Encargo 33: vista del Mandante (2026-12-24)

Ficha: `docs/ux/FICHA_E33_VISTA_MANDANTE.md` (T0 a T8), aprobada por el usuario el 2026-12-24 (M1 = A, M2 = B, M3 a M6 = A). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-33-vista-mandante`, desde `origin/main`. Sin push, PR ni fusión.

**Estado: implementado y verificado en local. Sin medida de CI. Falta la revisión de capturas y diseño por Opus.**

## 1. Commits
`git log origin/main..encargo-33-vista-mandante`: un commit por tarea (T0 a T8), más el ajuste de la revisión rutinaria y el de cierre.

## 2. Qué hay
- Pantallas del Mandante: `/proyectos/<codigo>/seguimiento/compartidas/` y `.../compartidas/R-<10 hex>/`, con lista blanca de campos. Puede comentar.
- Referencia `R-` derivada con HMAC de la clave `JEJ_CLAVE_SEUDONIMO`; no expone el número interno `INC-`.
- Compartir y dejar de compartir desde el detalle interno (solo Coordinador y Dirección), con vista previa y casilla de lectura.
- Comentario visible u oculto para el Mandante; marca y filtro «sin respuesta».
- La API de Seguimiento responde 403 al Mandante y no le entrega notificaciones.
- Entrada de menú y panel en el Resumen.

## 3. Despliegue
Cada servidor necesita la variable de entorno `JEJ_CLAVE_SEUDONIMO` (32 caracteres o más), propia y secreta. Sin ella no hay entrada de menú, las pantallas del Mandante responden 404 y no se puede compartir (sí dejar de compartir). Cambiar la clave cambia todas las referencias `R-`. Las claves de prueba y desarrollo son FIXTURE.

## 4. Verificación (local, Windows 11; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `lint-py`, `lint-ts` | verde | `lint_schemas`: 0 hallazgos |
| `test-py` | 2188 pasan, 13 omitidas, 2 deseleccionadas | base de la rama: 2133 / 15. Las omitidas: pdal, wntr, ifcopenshell, PostgreSQL y enlaces simbólicos |
| `test-ts` | 809 Vitest | igual que la base |
| `e2e` | 2 pasan, 7 omitidas | |
| `e2e-gestion` | 249 pasan (6,2 min) | base de la rama: 241. Corrió antes del ajuste de §5; después se repitió `vista-mandante` (8 pasan) |
| `e2e-visor`, `build-visor` | no ejecutados | en `web-viewer/` solo se agregó un archivo de `e2e-gestion`; el visor no cambió |
| `makemigrations --check --dry-run` | sin cambios | |
| `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css` | vacío | |

Las tareas JS se corrieron con `--skip-deps`: `npm ci` sin red falla y borra `node_modules`. `node_modules` se copió del árbol `e32` (mismo `package-lock.json`) y `e2e-gestion` usó una configuración temporal (no versionada) que levanta `dev-fx` sin dependencias.

Controles negativos ejecutados en T4: al quitar `solo_mandante` fallan 3 pruebas; al quitar el filtro de visibilidad fallan 2; se restauraron.

Capturas (no versionadas): `web-viewer/capturas/gestion/e33/`, a 360 y 1280 px, ambos temas y colores forzados emulados.

Efecto en coordenadas, unidades y precisión: ninguno. El Mandante no recibe coordenadas.

## 5. Revisión rutinaria (`reviewer`, estática)
Apta con observaciones; no encontró fugas en la lectura del código, lo que no demuestra que no existan. Corregido: el servidor ahora exige que la vista previa se pueda construir antes de compartir. El resto queda en §6 y §7.

## 6. Desviaciones y decisiones al implementar (para Opus)
- «Lista vacía»: la siembra ya comparte una incidencia, así que la prueba va al final del archivo y deja de compartir todo, incluido lo sembrado. Depende de que ese archivo corra último.
- El título de página conserva el sufijo «· Plataforma J.E.J.»; el panel de la lista se titula «Incidencias».
- El aviso «Hay contenido que no se puede mostrar» también aparece si dos referencias colisionan.
- Las pantallas del Mandante no llevan marca FIXTURE (`es_fixture` no está en la lista blanca).
- Íconos elegidos: `users` (visible y «Compartida»), `file-text` (interno), `alert-triangle` («sin respuesta»).
- «Sin respuesta» persiste si se deja de compartir, porque ya no se puede responder.
- El límite de 4000 caracteres aplica solo al comentario del Mandante. La lista del Mandante pagina de a 50.
- La vista previa incluye comentarios compartidos con anterioridad.
- El Resumen no muestra el aviso de elementos ocultos: si nada se puede mostrar, dice que no hay contenido compartido.
- La enmienda del ADR 0030 conserva el condicional «Si se aprueba la enmienda del ADR 0042».

## 7. Límites y no verificado
- Los nombres o datos internos escritos en texto libre (incluidas resoluciones y motivos previos a compartir) se muestran tal cual.
- Lo ya leído no se puede retirar.
- Sin límite de comentarios por minuto.
- NV: diferencias de tiempo de respuesta, rendimiento con miles de incidencias, concurrencia en PostgreSQL (la prueba comprueba que la fila se relee, no que se bloquea), lector de pantalla y cumplimiento de WCAG.
- La brecha B17 queda cerrada solo para la API de Seguimiento (M2 = B).
