# ADR 0055 — Carga desde la web, proyectos desde la web y conversión en el servidor

- Estado: aceptado por el usuario el 2026-12-31 (decisiones 1 a 7 de la ficha; implementación por bloques, sin despliegue hasta cerrar los tres)
- Fecha: 2026-12-31
- Origen: ficha del encargo 66 «Cargar proyecto» (Opus 5.6, 2026-12-31), su ajuste de recursos y su adenda «disco del sistema y copia nocturna de originales»; aprobación del usuario en el chat. La ficha es material de trabajo fuera del repositorio.
- Relación: enmienda 0048 (§1 y §3) y 0054 (§2, §3, §8, §14 y §15), solo para SOFOS Viewer. No cambia 0004, 0032 ni 0043. Anexo de licencias en 0010.

## Contexto
El ADR 0054 («No decide») dejó fuera la carga web, crear proyectos desde la web y convertir originales en el servidor. El ADR 0048 §3 fija la conversión en un PC de la oficina y el §1 no sube el original. Con eso, publicar exige una persona técnica y comandos. Además, cualquier ADMIN de un proyecto puede aprobar e invitar cuentas: si cada creador fuera ADMIN del suyo, la aprobación del dueño quedaría anulada.

## Decisión
Primera entrega, completa antes del primer despliegue: todo desde la página (crear proyecto, administrar miembros, subir nube LAS, LAZ o E57, IFC u octree preparado, ver avance y errores, dejar «Por emitir» y emitir). Los scripts actuales instalan las dependencias. Se construye en tres bloques (proyectos y personas; subida, cola y pantallas; despliegue).

1. **Quién crea proyectos.** Toda cuenta aprobada (activa e INTERNO). Quien crea un proyecto queda como su ADMIN y administra solo el suyo.
2. **Administrador general.** Campo `User.administra_viewer`, que se otorga y se quita solo por comando (`cuenta administrador`, `cuenta quitar-administrador`) y la plataforma no usa. Recibe membresía ADMIN en cada proyecto, existente o nuevo: no hay excepción al aislamiento del ADR 0043. **Solo el administrador general aprueba, rechaza e invita cuentas nuevas**; al aprobar puede hacerlo sin asignar proyecto. Los demás Administradores agregan a personas ya aprobadas y cambian roles en sus proyectos.
3. **Dónde se convierte** (opción C). El servidor convierte lo habitual; para nubes muy grandes se sube el octree ya preparado (exactamente `paquete.json`, `metadata.json`, `hierarchy.bin` y `octree.bin`). La publicación por comando desde la oficina se conserva.
4. **PotreeConverter 2.1.5 compilado para Linux**, desde el commit exacto de la etiqueta y con `-D__debugbreak=__builtin_trap`, sin modificar el código fuente. La comprobación punto por punto (conteo y huella) no cambia. La compuerta (T0) decide si la versión sirve; si no, se prueba la 2.1.2 y, si también falla, se vuelve a planificar. **Resultado de la compuerta y cambios a este punto: enmienda «compuerta T0».**
5. **El original se guarda en el servidor solo hasta que hay una copia comprobada en la oficina** (punto 8). Mientras está, cuenta en la cuota y permite rehacer la conversión.
6. **Límites.** `MEMORIA_MAX=16G` y `CPU_MAX=500%` para todo el visor (tope, no reserva). Conversión de a una, hasta 12 GB y 400 % de CPU dentro de lo anterior y con plazo de 6 h; 80 GB de reserva de disco, 15 GB por archivo, 80 GB por proyecto, 2 subidas abiertas por persona que vencen a las 72 h. Las cifras de conversión y de disco son un punto de partida [E] que se ajusta con las mediciones de T0 y con el espacio libre real del disco del sistema. Van como ajustes obligatorios del servidor, sin valor por defecto en el código.
7. **Datos.** Se ensaya con datos de prueba y se pasa a reales con la base limpia.
8. **Copia nocturna de originales.** Cada noche, a las 02:00, una tarea de Windows copia a una unidad USB montada como D: (carpeta `SOFOS`) los originales ya publicados, con una cuenta del servidor restringida a tres órdenes (`listar`, `leer`, `confirmar`). Vuelve a leer lo escrito y calcula el SHA-256; el servidor borra el original solo si coincide con el suyo. Habrá una **segunda copia** de esa carpeta. El octree preparado no tiene original en el servidor. Los octrees publicados no se copian.
9. **Disco.** Los datos van en el disco del sistema (`DATOS=sistema`) y **D: no aloja discos de la VM**.
10. **Códigos de proyecto.** Se rechaza un código que Windows no admita como nombre de carpeta (nombres reservados como `CON`, `NUL` o `COM1`, o terminados en punto).

Reglas de la carga (detalle en la ficha): subida reanudable por partes con SHA-256, validación del tipo por contenido, cola en la base (sin `django-tasks-db`), conversor como proceso aparte sin red ni claves, y `publicar()` revalida todo antes de publicar.

## Enmiendas
- **0048 §1:** el original se sube y se guarda en el servidor (solo cuando se sube por la web).
- **0048 §3:** la conversión puede hacerse en el servidor o en la oficina.
- **0054 §2:** SOFOS Viewer deja de ser solo visualizador: crea proyectos y carga archivos.
- **0054 §3:** proyectos y cuentas también se crean desde la web.
- **0054 §8:** el ADMIN se otorga por comando al administrador general o por crear el proyecto; los demás se siguen administrando por comando.
- **0054 §14:** aprobar o rechazar una cuenta registrada es del administrador general, no de cualquier Administrador de un proyecto activo, y se puede aprobar sin proyecto.
- **0054 §15:** el disco propio de datos en D: queda sin efecto (punto 9).

## Enmienda 2026-12-31 (adenda 2 de la ficha del encargo 66)
El dueño confirmó en el chat las tres decisiones marcadas con (D).

**Unidad de las nubes, fijada en el proyecto.** La unidad y su fuente se declaran al crear el proyecto (obligatorias en SOFOS Viewer, también por comando). La carga web ya no las pide y rechaza que se envíen. Publicar una nube (conversión, octree o comando) exige el factor del proyecto. La preparación contrasta lo que declara el archivo y nunca convierte según el CRS ni valida EPSG o datum (C-15 sigue abierta). Sin unidad, el Administrador la fija una vez. (D) Con unidad, solo el administrador general la corrige, con motivo y sin nubes vigentes ni cargas sin descartar.

**Organizar y centro del proyecto.** Mover o renombrar un archivo y crear o renombrar carpetas desde la web, con auditoría; no cambian versiones, emisiones, respuestas ni permisos, ni el nombre del original en la oficina. La carga guarda su destino por identificador. El nombre del proyecto se puede cambiar; el código no. La pantalla de Archivos 3D pasa a llamarse «Proyecto» y concentra cargas, archivos y acciones. (D) Al subir no se elige carpeta (nubes a «Nubes», IFC a «Modelos»; «Cargar aquí» usa la carpeta elegida). (D) Quien solo mira ve únicamente lo emitido a él: ni cargas, ni borradores, ni sus cantidades.

## Enmienda 2026-12-31 (compuerta T0)
El dueño aprobó un parche mínimo sobre 2.1.5 (no compila en Linux sin él). Reemplaza el «sin modificar el código fuente» y el respaldo 2.1.2 del punto 4.

1. **Convertidor:** PotreeConverter 2.1.5 compilado desde el commit `c2cb61843bf2b901e8e257874b1a6dcf67792fb2` (`c2cb618`) más el parche versionado de 4 líneas `deploy/sofosviewer/instalacion/potree-2.1.5-linux.patch`. Versión declarada `2.1.5+sofos.1`; cada manifiesto lleva el SHA-256 del ejecutable.
2. **2.1.2 descartado:** en 1 de 4 corridas de 20 M el octree no coincidió con el origen.
3. **Publicar:** si el conteo o la huella por punto no coinciden, la carga queda «Falló» y no se publica. Reintentos automáticos: decisión abierta (hoy, ninguno).
4. **Distribución:** el binario no se redistribuye. Licencia BSD-2-Clause (`docs/PROCEDENCIA.md`).
5. **Límite verificado:** 200 millones de puntos por nube con 12 GB sin swap, 400 % y una conversión a la vez. Sobre eso, octree preparado.

**Resultado (WSL2 Ubuntu 24.04, datos FIXTURE):** 20 de 20 corridas de 20 M (4 CPU) y 5 de 5 de 200 M; 28 a 46 min por corrida de 200 M; RAM del convertidor 10,9 a 11,4 GB (margen estrecho bajo 12 GB); disco máximo 11,1 GB. CI y Ubuntu nativo: no probados. Si la compuerta deja de cumplirse ahí, se instala con la conversión apagada y se admiten octree preparado e IFC. Detalle: `docs/INFORME_ENCARGO66.md`.

## Consecuencias
- La copia en la unidad USB pasa a ser la única copia administrada del original y puede fallar o perderse. El servidor confía en que Windows calculó bien el SHA-256: no puede comprobar qué hay en la unidad.
- Si el disco virtual de la VM es dinámico (NV), crece con las cargas en el disco del sistema del anfitrión; se revisa antes de instalar.
- El aislamiento reduce el daño de un archivo malicioso, pero no lo elimina. La carga de disco sobre el equipo físico compartido es NV hasta medirla.
- PostgreSQL propio queda fuera del tope del conjunto; su consumo se mide en el ensayo.
- Quitar la condición de administrador general revoca también sus membresías ADMIN, todas o ninguna; el comando permite conservar las de proyectos nombrados (`--conservar <CODIGO>`).
- Sin cambio de cálculo: grilla 2^-17 m, IFC en metros. Cambian el sistema operativo y el compilador; lo cubren la huella por punto y las pruebas en Linux. La unidad de una nube la declara el proyecto con su fuente (enmienda del 2026-12-31): si el archivo no declara CRS, un error de unidad solo se ve en las medidas.
- No cambia `contracts/`, `reglas.py` ni `geo-core/`.
- **Riesgo residual:** el usuario del conversor (`sofosviewer-conv`) lee todos los originales que están en el
  servidor, de todos los proyectos, no solo el de la orden en curso. Un archivo malicioso que logre ejecutar código en
  PDAL, IfcOpenShell o PotreeConverter podría leerlos. Lo acotan el aislamiento de la unidad (sin red, sin claves ni
  base) y que la publicación la hace otro usuario; no lo eliminan. Se acepta mientras solo suban cuentas aprobadas.

## Alternativas descartadas
- Convertir solo en el servidor: sin salida para nubes muy grandes y con toda la carga sobre él.
- Convertir solo en la oficina: exige una persona técnica.
- Binario Linux oficial 2.1.2: era el respaldo; descartado en T0 (enmienda «compuerta T0»).
- Acceso global del administrador sin membresía: abriría una excepción al aislamiento.

## No decide
Cerrar proyectos o cambiar su código desde la web, quitar un ADMIN desde la web, subir paquetes IFC preparados, avisos por correo, borrar originales desde la web y porcentaje exacto de conversión.
