# ADR 0054 — SOFOS Viewer como aplicación independiente

- Estado: aceptado por el usuario el 2026-12-30 (implementado en la rama local `encargo-59-viewer-integrado`, sin PR; no instalado en ningún servidor)
- Fecha: 2026-12-30
- Origen: fichas «independizar SOFOS Viewer» y «SOFOS Viewer solo para ver y revisar» (encargo 56, Opus 5.6, 2026-12-30), opción A, y decisiones del usuario en el chat del mismo día (incluida «Acepto las tres»: el Administrador también carga y emite, sin CSV del Perfil y primeros revisores solo internos). Las fichas son material de trabajo fuera del repositorio; la aprobación consta en el chat.
- Relación: enmienda 0040 (entrada y navegación), 0043 (acceso por emisión), 0048 (emisión y ver sin bajar), 0050 (alcance, regreso y emisor del segundo factor) y 0053 (sin CSV), solo para el viewer; no cambia 0049, 0051 ni 0052; 0034 y 0045 siguen en la plataforma; 0047 (reservado): la publicación en p340 parte por el viewer; el ADR 0055 enmienda §2, §3, §8, §14 y §15 (carga web, proyectos desde la web, administrador general y disco de datos)

## Contexto
- La web no procesa AeroGeo hoy: Topografía solo muestra y la única tarea en cola es la revisión de diseño.
- El visor comparte proyecto Django con módulos que no usa, con cuatro amarras: `visor` importa Topografía; las pantallas de entrada importan Seguimiento y Topografía; quitar una persona consulta Seguimiento; el respaldo consulta Diseño.
- Las migraciones de `accounts`, `core`, `projects` y `visor` solo dependen entre sí.

## Decisión
1. **Mismo repositorio, aplicación aparte.** SOFOS Viewer tiene ajustes, rutas y pantallas de entrada propios. No se borra código y la plataforma no cambia sus rutas ni respuestas.
2. **Solo visualizador.** Ingresar, inicio, usuarios, vincular proyectos, emitir y compartir archivos para revisar. **Sin descarga** por ahora, para controlar el flujo. No instala Topografía, Seguimiento, Registro, Diseño ni el servicio worker.
3. **Datos limpios.** Base vacía; proyectos y cuentas se crean por comando y los paquetes ya preparados se publican de nuevo, sin convertirlos. Lo anterior no se borra.
4. **Aislamiento.** Cuentas, segundo factor, base, carpetas, unidades, nginx, PostgreSQL y clave secreta propios, con prefijo `sofosviewer`. Las cookies no se separan por puerto: el viewer usa nombres propios (`__Host-sofosviewer_*`).
5. **Dirección.** `https://<servidor>:8443`; la plataforma no se publica por ahora.
6. **AeroGeo.** Su código queda guardado en la plataforma y no se instala en el viewer. Retirarlo sería otra decisión.
7. **Cargar no es emitir.** Una versión cargada queda «Por emitir» (la ven Administrador y Publicador); al emitirla se eligen revisores entre las membresías del proyecto y queda «En revisión»; se puede «Cerrar», «Reabrir» y «Retirar» con motivo. Emitir la versión N+1 cierra la anterior como reemplazada. Hay a lo más una versión en revisión por archivo: si existe una posterior ya emitida y no retirada (aunque esté cerrada o dañada), la anterior no se emite ni se reabre; retirada la posterior, sí. El paquete no cambia: emisión y destinatarios son registros aparte, atados a la membresía (quitarla quita el acceso) y todo queda en auditoría.
8. **Roles.** En el viewer se invita como Publicador (`COORDINADOR`) o Revisor (`REVISOR`); ADMIN se otorga por comando y **también carga y emite**, solo en el viewer. Los primeros revisores son solo internos.
9. **Ver sin bajar.** Sin botón ni enlace de descarga ni enlaces anónimos; todas las rutas de datos del paquete sin apertura directa (`Sec-Fetch-Dest` presente y distinto de `empty`; la miniatura queda fuera porque se muestra como imagen) y `octree.bin` además solo por rango cerrado; es disuasión, no barrera: un rango cerrado que cubra todo el archivo se entrega; cada rechazo queda en el registro de seguridad como `ACCESO_DENEGADO`; datos con `private, no-store`; marca de agua para revisores; registro de aperturas. Sin exportación CSV del Perfil.
10. **Estilo de las pantallas** (enmienda 0050 §6 y §7). Los títulos usan Bahnschrift del sistema, sin copiar ni publicar la fuente (en teléfono, Inter). El rojo de marca `#D44959` se usa en esquinas, trazos y la tubería, nunca en texto.
11. **Respuesta del revisor** (enmienda aprobada el 2026-12-30). Cada destinatario responde «Revisado» o «Con observaciones» (texto obligatorio) mientras la versión esté en revisión, y puede corregir. Cada envío es un registro inmutable y vale el último. Se conserva al cerrar, reemplazar, retirar o quitar el acceso, y no pasa a la versión siguiente. La ven su autor, mientras tenga acceso, y quienes publican. No aprueba ni cierra la versión.
12. **Cambio de rol** (enmienda del 2026-12-30). Quien deja de ser Revisor en un proyecto, por cambio de rol o por quedar sin acceso, pierde lo que le habían emitido; volver a ser Revisor no lo devuelve. Las respuestas enviadas se conservan. Antes de guardar en «Accesos» se avisa. La plataforma no cambia.
13. **Segundo factor opcional en el servidor** (enmienda temporal del 2026-12-30, decisión del dueño, a retomar). Solo en `viewer_prod`, `JEJ_SEGUNDO_FACTOR=0` deja de obligar a activarlo; si falta vale `1` y otro valor impide iniciar. Las cuentas que ya lo activaron lo siguen pidiendo. El archivo de ejemplo lo trae en `0`: se vuelve a `1` antes de cargar datos reales o de publicar en internet. La plataforma no cambia.

14. **Registro libre** (enmienda del 2026-12-30, decisión del dueño). Solo en el viewer, con `JEJ_REGISTRO_LIBRE=1` (si falta, apagado; la plataforma no lee la variable). Una persona crea su cuenta desde «Ingresar»; queda «por asignar» (sin tipo ni proyecto), no recibe roles y no ve ningún archivo hasta que un Administrador de un proyecto activo la asigna a uno de sus proyectos como Revisor o Publicador, o la rechaza (queda desactivada y el usuario no se puede volver a registrar; solo se reactiva por comando). ADMIN no se otorga desde ahí. Hay tope de cuentas pendientes (`JEJ_REGISTRO_MAX_PENDIENTES`, FIXTURE 20) y límite de envíos por origen. **La identidad no se verifica**: el nombre lo escribe la persona. Publicar en internet exige revisar esta enmienda. No incluye correo, recuperación de clave ni CAPTCHA.
    - **Correo de la oficina** (enmienda del 2026-12-30, encargo 65, pedido del dueño). Con el registro encendido `JEJ_REGISTRO_DOMINIO` es obligatoria (un dominio, sin @) o la aplicación no inicia; su valor real vive solo en el servidor. Se pide el correo en «Crear cuenta», debe ser exactamente de ese dominio y no puede usarlo otra cuenta activa (el de una rechazada se puede reutilizar). Es un correo **declarado, no verificado**: la aplicación no envía nada ni lee cabeceras de identidad (`Tailscale-User-Login`); quien administra confirma escribiendo a ese correo antes de asignar. No va a auditoría ni a registros. Sigue sin haber envío de correo ni recuperación de clave. Las invitaciones y la plataforma no cambian.

15. **Despliegue en el servidor** (enmienda del 2026-12-30, encargo 63; nada ejecutado en el servidor):
    - **Disco propio de datos:** VHDX fijo en D: del anfitrión, SCSI, agregado en caliente, `ext4` montado en `/srv/sofosviewer` (las rutas no cambian). Una marca en su raíz es obligatoria para arrancar (código 78). Mientras no exista, se puede instalar con los datos en el disco del sistema (`DATOS=sistema`, misma marca) y pasarlos después sin borrar el origen.
    - **Versiones por enlace:** cada commit se compila en `/opt/sofosviewer-versiones/<commit>` y `/opt/sofosviewer` es un enlace; se revierte solo con las mismas migraciones.
    - **Límites:** todo el visor (servicios, comandos y compilación) queda en `sofosviewer.slice`, con `MemoryMax` y `CPUQuota` fijados al instalar; sin valores por defecto.
    - **Excepción expresa al §13** (decisión del dueño, 2026-12-30: «No, seguir sin él»): el segundo factor queda en `0` **también con datos reales**, solo dentro de la red privada Tailscale, hasta que el dueño decida retomarlo. Antes de publicar en internet vuelve a `1`.
    - El visor se publica solo con `tailscale serve --https=8443`; el 8443 nunca se abre a internet.

## Consecuencias
- Un cambio en el código común puede afectar a ambas aplicaciones: se cubre con pruebas de las dos.
- Se pierden en el viewer los enlaces, versiones, historial y miniaturas anteriores.
- Se puede pasar más adelante a un repositorio propio, con las amarras ya cortadas.
- «Sin descarga» significa que el viewer no ofrece la función; el navegador recibe los datos que muestra, así que no impide técnicamente copiarlos.
- Sin efecto en coordenadas, unidades ni precisión. No cambia `contracts/`, `reglas.py` ni `geo-core/`.

## Alternativas descartadas
- Repositorio nuevo: duplica cuentas, portal, visor, contratos, kernel, frontend y CI, y cada arreglo de seguridad se hace dos veces.
- Perfil que apaga módulos: oculta más que separa; quedan tablas y rutas ajenas.

## No decide
Los límites de CPU y memoria, avisos y copia externa de p340; la publicación a internet (requiere autorización aparte); el retiro del código de AeroGeo; la carga web, crear proyectos desde la web, convertir originales en el servidor, notas sobre el 3D e hilos de comentarios y descargas.

Las notas ancladas sobre el 3D las decide después el ADR 0057.
