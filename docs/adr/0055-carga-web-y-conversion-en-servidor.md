# ADR 0055 — Carga desde la web, proyectos desde la web y conversión en el servidor

- Estado: aceptado por el usuario el 2026-12-31 (decisiones 1 a 7 de la ficha; implementación por bloques, sin despliegue hasta cerrar los tres)
- Fecha: 2026-12-31
- Origen: ficha del encargo 66 «Cargar proyecto» (Opus 5.6, 2026-12-31) y su ajuste de recursos; aprobación del usuario en el chat. La ficha es material de trabajo fuera del repositorio.
- Relación: enmienda 0048 (§1 y §3) y 0054 (§2, §3, §8 y §14), solo para SOFOS Viewer. No cambia 0004, 0032 ni 0043. Anexo de licencias en 0010.

## Contexto
El ADR 0054 («No decide») dejó fuera la carga web, crear proyectos desde la web y convertir originales en el servidor. El ADR 0048 §3 fija la conversión en un PC de la oficina y el §1 no sube el original. Con eso, publicar exige una persona técnica y comandos. Además, cualquier ADMIN de un proyecto puede aprobar e invitar cuentas: si cada creador fuera ADMIN del suyo, la aprobación del dueño quedaría anulada.

## Decisión
Primera entrega, completa antes del primer despliegue: todo desde la página (crear proyecto, administrar miembros, subir nube LAS, LAZ o E57, IFC u octree preparado, ver avance y errores, dejar «Por emitir» y emitir). Los scripts actuales instalan las dependencias. Se construye en tres bloques (proyectos y personas; subida, cola y pantallas; despliegue).

1. **Quién crea proyectos.** Toda cuenta aprobada (activa e INTERNO). Quien crea un proyecto queda como su ADMIN y administra solo el suyo.
2. **Administrador general.** Campo `User.administra_viewer`, que se otorga y se quita solo por comando (`cuenta administrador`, `cuenta quitar-administrador`) y la plataforma no usa. Recibe membresía ADMIN en cada proyecto, existente o nuevo: no hay excepción al aislamiento del ADR 0043. **Solo el administrador general aprueba, rechaza e invita cuentas nuevas**; al aprobar puede hacerlo sin asignar proyecto. Los demás Administradores agregan a personas ya aprobadas y cambian roles en sus proyectos.
3. **Dónde se convierte** (opción C). El servidor convierte lo habitual; para nubes muy grandes se sube el octree ya preparado (exactamente `paquete.json`, `metadata.json`, `hierarchy.bin` y `octree.bin`). La publicación por comando desde la oficina se conserva.
4. **PotreeConverter 2.1.5 compilado para Linux**, desde el commit exacto de la etiqueta y con `-D__debugbreak=__builtin_trap`, sin modificar el código fuente. La comprobación punto por punto (conteo y huella) no cambia. La compuerta (T0) decide si la versión sirve; si no, se prueba la 2.1.2 y, si también falla, se vuelve a planificar.
5. **Se guarda el original** en el servidor y cuenta en la cuota: permite rehacer la conversión. No es un respaldo.
6. **Límites.** `MEMORIA_MAX=16G` y `CPU_MAX=500%` para todo el visor (tope, no reserva). Conversión de a una, hasta 12 GB y 400 % de CPU dentro de lo anterior y con plazo de 6 h; 20 GB por archivo, 100 GB por proyecto, 2 subidas abiertas por persona que vencen a las 72 h. Las cifras de la conversión son una propuesta inicial [E] que se ajusta con las mediciones de T0. Van como ajustes obligatorios del servidor, sin valor por defecto en el código.
7. **Datos.** Se ensaya con datos de prueba y se pasa a reales con la base limpia. Antes conviene definir una copia fuera del servidor (hoy no existe).

Reglas de la carga (detalle en la ficha): subida reanudable por partes con SHA-256, validación del tipo por contenido, cola en la base (sin `django-tasks-db`), conversor como proceso aparte sin red ni claves, y `publicar()` revalida todo antes de publicar.

## Enmiendas
- **0048 §1:** el original se sube y se guarda en el servidor (solo cuando se sube por la web).
- **0048 §3:** la conversión puede hacerse en el servidor o en la oficina.
- **0054 §2:** SOFOS Viewer deja de ser solo visualizador: crea proyectos y carga archivos.
- **0054 §3:** proyectos y cuentas también se crean desde la web.
- **0054 §8:** el ADMIN se otorga por comando al administrador general o por crear el proyecto; los demás se siguen administrando por comando.
- **0054 §14:** aprobar o rechazar una cuenta registrada es del administrador general, no de cualquier Administrador de un proyecto activo, y se puede aprobar sin proyecto.

## Consecuencias
- El aislamiento reduce el daño de un archivo malicioso, pero no lo elimina. La carga de disco sobre el equipo físico compartido es NV hasta medirla.
- PostgreSQL propio queda fuera del tope del conjunto; su consumo se mide en el ensayo.
- Quitar la condición de administrador general no quita las membresías ADMIN ya otorgadas.
- Sin cambio de cálculo: grilla 2^-17 m, IFC en metros. Cambian el sistema operativo y el compilador; lo cubren la huella por punto y las pruebas en Linux. La unidad de una nube la declara la persona con su fuente: un error de unidad no se detecta solo.
- No cambia `contracts/`, `reglas.py` ni `geo-core/`.

## Alternativas descartadas
- Convertir solo en el servidor: sin salida para nubes muy grandes y con toda la carga sobre él.
- Convertir solo en la oficina: exige una persona técnica.
- Binario Linux oficial 2.1.2: queda como respaldo, no como primera opción.
- Acceso global del administrador sin membresía: abriría una excepción al aislamiento.

## No decide
Cerrar o renombrar proyectos desde la web, quitar un ADMIN desde la web, subir paquetes IFC preparados, avisos por correo, borrar originales desde la web y porcentaje exacto de conversión.
