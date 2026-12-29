# Instalación y operación en el servidor (encargo 36, parte local)

La ejecuta la persona encargada del servidor, que también da el soporte. Nada de esta guía se ha probado en un
servidor: nginx, systemd, PostgreSQL, Tailscale y todos los comandos de sistema están **NV** (no verificados).

`@HOST@` es el nombre público, sin puerto. No escriba nombres reales, IP, usuarios ni claves en el repositorio.

```
Internet → Tailscale :8443 → nginx propio 127.0.0.1:8010 → uvicorn 127.0.0.1:8011 → PostgreSQL propio
                                    └ estáticos y /_paquetes/          worker (db_worker) ┘
```

## 0. Antes de empezar: lo que falta

**Regla que manda sobre toda la guía: no afectar a lo que ya corre en el servidor.**
- No instale ni actualice paquetes del sistema, ni reinicie la máquina.
- No toque los servicios del sistema, ni archivos, usuarios o unidades de otras aplicaciones.
- Todo lo nuestro lleva el prefijo `plataforma`. Solo se inician, detienen o recargan unidades `plataforma-*` y
  nuestro clúster de base.
- En Tailscale solo se agrega y se quita el puerto 8443. Nunca `reset`, ni nada sobre otros puertos.

**Para instalar:**
- [ ] Aprobación de quien es dueño del servidor para: usuario y carpetas `plataforma` (paso 2), clúster PostgreSQL
  propio (paso 4), unidades systemd y regla de logrotate (paso 7) y puerto 8443 en Tailscale (paso 9).
- [ ] `pixi` disponible (si no está, instalarlo en una carpeta propia, sin `apt`; es una descarga que se aprueba
  antes). El entorno `servidor` descarga unos 174 MB de conda-forge (cifra del `pixi.lock`, comprimidos), más los
  paquetes de PyPI y de npm. Versiones y licencias: ADR 0010, anexo.
- [ ] `pg_createcluster`, `pg_dump` y `pg_restore` ya presentes en el sistema (no se instalan desde aquí).

**Para publicar en internet (pasos 9 en adelante), además:**
- [ ] Comando `salud`, avisos y purga (T3 y T6), y la prueba de despliegue en CI Linux (T8).

Mientras falte algo de la segunda lista, llegue solo hasta el paso 8.

## 1. Comprobación previa (solo lectura)

`deploy/aislamiento.sh` no cambia nada. Cópielo a mano a una carpeta suya (el código aún no está en el servidor) y
defina dos valores que **no** vienen fijados: el puerto libre del clúster propio y la reserva de disco que se le
debe dejar al resto del servidor, según el espacio que muestre `df -h`.

```bash
df -h; free -h; nproc; cat /etc/os-release; timedatectl; pg_lsclusters; tailscale version
sudo sh aislamiento.sh choques <puerto_postgres> <reserva_GB>      # debe terminar en «Sin choques.»
```

Si dice `ABORTAR` o falla por un programa ausente, **no siga**. Luego guarde el estado previo fuera del repositorio.
En `<url>` ponga la dirección de cada ruta que ya esté publicada (las muestra `tailscale serve status`) y de cada
aplicación local que quiera vigilar:

```bash
sudo install -d -m 700 /root/plataforma-antes
sudo sh aislamiento.sh foto <url> <url> | sudo tee /root/plataforma-antes/foto >/dev/null
sudo tailscale serve status --json | sudo tee /root/plataforma-antes/tailscale.json >/dev/null
```

## 2. Usuario y carpetas

```bash
sudo useradd --system --home-dir /srv/plataforma --shell /usr/sbin/nologin plataforma
sudo install -d -o root -g root -m 755 /opt/plataforma
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma/{estaticos,almacen,paquetes}
sudo install -d -o plataforma -g plataforma -m 700 /srv/plataforma/respaldos
```

## 3. Código, entorno y visor

Ponga en `/opt/plataforma` la versión aprobada (un commit o etiqueta, con árbol limpio):

`/opt/plataforma` es de `root`: instale y compile con `sudo`, con las cachés dentro de la misma carpeta (NV).

```bash
cd /opt/plataforma
PIXI=$(command -v pixi)
CACHES="PIXI_CACHE_DIR=/opt/plataforma/.cache/pixi npm_config_cache=/opt/plataforma/.cache/npm"
sudo env $CACHES "$PIXI" install --locked -e servidor
sudo env $CACHES "$PIXI" run --frozen -e servidor npm-ci
sudo env $CACHES "$PIXI" run --frozen -e servidor build-visor
sudo env $CACHES "$PIXI" run --frozen -e servidor sync-estaticos
```

`pixi run` se usa solo para instalar. Los servicios llaman directo al Python del entorno.

## 4. PostgreSQL propio

**Clúster propio en otro puerto** (decisión U7), no una base dentro del clúster que ya usa el sistema:
- nada del clúster existente se lee ni se cambia (roles, `pg_hba.conf`, TLS, memoria, extensiones) ni se reinicia;
- un problema o una actualización de nuestra base no toca las otras, y la marcha atrás lo elimina completo;
- cuesta memoria y disco propios: por eso se miden y se limitan (pasos 1 y 7).

La alternativa (rol y base propios en el clúster existente) ahorra memoria, pero comparte conexiones, configuración y
reinicios: **no la use sin que el dueño del servidor la apruebe y se cambie U7**. Crear el clúster propio también
requiere su aprobación (paso 0). `<v>` es la versión de PostgreSQL ya instalada; `pg_dump` y `pg_restore` deben ser
de esa versión o posterior.

```bash
sudo pg_createcluster <v> plataforma --port <puerto> --start
sudo -u postgres createuser -p <puerto> --pwprompt plataforma
sudo -u postgres createdb -p <puerto> --owner plataforma plataforma
sudo -u postgres psql -p <puerto> -Atc "SHOW ssl"     # debe decir on
```

## 5. Variables

```bash
sudo install -o root -g root -m 600 /opt/plataforma/deploy/plataforma.env.ejemplo /etc/plataforma.env
sudoedit /etc/plataforma.env
python3 -c 'import secrets; print(secrets.token_urlsafe(50))'   # una vez para cada clave de Django
```

- Complete `@HOST@`, el puerto de la base, `JEJ_DB_POOL_MIN` y `JEJ_DB_POOL_MAX` (sin valor por defecto; el spike
  S1b midió de 4 a 20 como referencia) y `JEJ_SOPORTE_CONTACTO`.
- HSTS (`JEJ_HSTS_*`) viene **vacío** y hay que decidirlo aquí: vale para todo el nombre de host, lo comparten los
  demás servicios que lo usen y el navegador lo recuerda. Mire qué se envía hoy
  (`curl -sI https://@HOST@/ | grep -i strict`) y no prometa más que eso. No active subdominios ni precarga sin la
  aprobación de quien administra el nombre.
- Guarde `JEJ_SECRET_KEY` y `JEJ_CLAVE_SEUDONIMO` **fuera del servidor**: no van en el respaldo.

## 6. Base y estáticos

```bash
M=/opt/plataforma/deploy/plataforma-manage
sudo $M check --deploy
sudo $M migrate
sudo $M collectstatic --noinput
```

Las siembras `sembrar_*_fx` son solo de desarrollo: no las ejecute aquí.

**Instalación nueva: primeras cuentas.** En producción el superusuario no entra por la web y `/admin/` no se publica:
todo parte por comandos, desde un terminal interactivo (el comando lo exige para mostrar la clave temporal).

```bash
sudo $M proyecto crear <CODIGO> --nombre "<nombre>"
sudo $M cuenta crear <usuario> --tipo INTERNO           # muestra UNA vez la clave temporal (vence en 72 h)
sudo $M membresia asignar <usuario> <CODIGO> ADMIN
```

Al ingresar, la persona cambia la clave (15 caracteres o más) y, si es `INTERNO`, activa el segundo factor con su
teléfono; el servidor necesita la hora correcta (`timedatectl`, paso 1). Quien tiene ADMIN en un proyecto puede
después invitar, agregar y quitar personas desde «Personas»; el rol ADMIN se otorga y quita solo por comando.
El Mandante es una cuenta `EXTERNO` creada por comando.

### Migraciones de cuentas (`accounts` 0003 a 0006) sobre una base con datos

Solo si la base ya existía con una versión anterior. **Respalde y compruebe la copia antes de traer el código
nuevo**; sin eso no migre:

```bash
sudo systemctl start plataforma-respaldo && sudo journalctl -u plataforma-respaldo -n 5
sudo $M restaurar /srv/plataforma/respaldos/<respaldo> --solo-comprobar
sudo systemctl stop plataforma-web plataforma-worker plataforma-respaldo.timer
# aquí: traer la versión aprobada y repetir el paso 3
sudo $M migrate
sudo $M cuenta listar                                   # «sin clasificar»: cuentas anteriores
sudo $M cuenta clasificar <usuario> --tipo INTERNO      # o EXTERNO; una vez por cuenta
sudo systemctl start plataforma-web plataforma-worker plataforma-respaldo.timer
```

| Migración | Cambio |
|---|---|
| 0003 | agrega a la cuenta `tipo`, cambio de clave obligado y vencimiento de la clave temporal |
| 0004 | tabla del segundo factor |
| 0005 | **elimina** `Membership.clasificacion_max`: su contenido se pierde; revertir solo recrea la columna |
| 0006 | tabla de invitaciones |

Clasifique **todas** las cuentas antes de publicar. Mientras tanto, una cuenta sin clasificar debe activar el segundo
factor (ADR 0049) y no recibe roles nuevos.

## 7. nginx propio y servicios

El nuestro es un nginx aparte: otro proceso, con su configuración y su unidad, y solo escucha en
127.0.0.1:8010. `daemon-reload` solo relee las definiciones; no reinicia servicios.

```bash
cd /opt/plataforma/deploy
sed -e 's#@HOST@#<nombre público>#' -e 's#@ESTATICOS@#/srv/plataforma/estaticos#' \
    -e 's#@PAQUETES@#/srv/plataforma/paquetes#' nginx/plataforma.conf.plantilla | sudo tee /etc/plataforma-nginx.conf >/dev/null
sudo install -m 644 systemd/* /etc/systemd/system/
sudo install -m 644 logrotate/plataforma /etc/logrotate.d/plataforma
sudo systemctl daemon-reload
sudo systemctl enable --now plataforma-web plataforma-worker plataforma-nginx plataforma-respaldo.timer
systemd-analyze verify /etc/systemd/system/plataforma-*.service
/opt/plataforma/.pixi/envs/servidor/bin/nginx -V 2>&1 | tr ' ' '\n' | grep -E 'realip'
```

Si `nginx -V` no lista `http_realip_module`, deténgase: sin él el límite por IP y los registros no sirven.
Compruebe además `sudo logrotate -d /etc/logrotate.d/plataforma` (simulación, no rota nada).

**Aislamiento de nuestras unidades.** Si hay una carpeta que nuestra plataforma no debe poder leer (por ejemplo, los
respaldos de otra aplicación), no cambie sus permisos: tápela desde nuestras unidades. `@RESPALDOS_AJENOS@` es su
ruta real, que solo se escribe en el servidor:

```bash
for u in web worker nginx respaldo; do
  sudo install -d /etc/systemd/system/plataforma-$u.service.d
  printf '[Service]\nInaccessiblePaths=-%s\n' '@RESPALDOS_AJENOS@' |
    sudo tee /etc/systemd/system/plataforma-$u.service.d/aislamiento.conf >/dev/null
done
sudo systemctl daemon-reload && sudo systemctl restart plataforma-web plataforma-worker plataforma-nginx
# dentro del aislamiento de cada servicio en marcha: las tres deben decir «Permission denied»
for u in web worker nginx; do
  pid=$(systemctl show -p MainPID --value plataforma-$u)
  sudo nsenter -t "$pid" -m setpriv --reuid=plataforma --regid=plataforma --clear-groups ls '@RESPALDOS_AJENOS@'
done
systemctl show -p InaccessiblePaths plataforma-respaldo     # tarea puntual: se revisa la propiedad
# nuestros respaldos (llevan las claves del segundo factor) tampoco se leen desde la web: «Permission denied»
sudo nsenter -t "$(systemctl show -p MainPID --value plataforma-web)" -m \
  setpriv --reuid=plataforma --regid=plataforma --clear-groups ls /srv/plataforma/respaldos
sudo -u plataforma ls '@RESPALDOS_AJENOS@'                  # fuera de las unidades (plataforma-manage)
```

Si un `pid` es 0, ese servicio no está en marcha y la comprobación no vale: corríjalo y repita.
`plataforma-manage` corre fuera de esas unidades: si el último comando **no** da «Permission denied», nuestro usuario
puede leer la carpeta por sus permisos actuales. Avise a su dueño: cambiarlos requiere su aprobación.

**Límites de CPU y memoria: POR DEFINIR.** No hay valores medidos. Con la plataforma funcionando y una carga de
prueba, mida con `systemctl show -p MemoryCurrent -p CPUUsageNSec plataforma-web` (y las demás), compare con
`free -h` y `nproc`, y fije `MemoryMax=` y `CPUQuota=` de cada unidad en un archivo `limites.conf` junto al anterior.
Sin límites fijados no se publica (paso 9).

**Reserva de disco.** Nada la impone todavía: antes de cada carga grande y cada semana, repita
`df -h /srv` y deténgase si queda menos que la reserva del paso 1.

## 8. Comprobaciones en el propio servidor

```bash
H='Host: <nombre público>'
curl -si -H "$H" http://127.0.0.1:8010/health/                 # 200
curl -si -H "$H" http://127.0.0.1:8010/_paquetes/x             # 404 (acceso directo)
curl -si -H "$H" http://127.0.0.1:8010/admin/                  # 404
curl -s  -H 'Host: otro.invalid' http://127.0.0.1:8010/        # sin respuesta
curl -si -H "$H" 'http://127.0.0.1:8010/invitacion/?t=MARCA-DE-PRUEBA' >/dev/null
sudo grep -r MARCA-DE-PRUEBA /var/log/plataforma-nginx/        # nada
sudo journalctl -u 'plataforma-*' | grep MARCA-DE-PRUEBA       # nada
sudo systemctl start plataforma-respaldo && sudo journalctl -u plataforma-respaldo -n 5
```

Con un paquete FIXTURE publicado, abra el visor y revise en las herramientas del navegador una petición a
`.../visor/datos/...`: estado 206, `ETag` igual al SHA-256 (64 caracteres), `X-Content-Type-Options: nosniff`,
sin `Content-Encoding`. Al recargar, 304.

**No reinicie la máquina.** `systemctl is-enabled 'plataforma-*'` debe decir `enabled`; que todo vuelva solo tras un
reinicio queda NV hasta que el dueño del servidor reinicie por sus propios motivos.

**Lo que ya estaba sigue igual** (mismas `<url>` del paso 1):

```bash
sudo sh /opt/plataforma/deploy/aislamiento.sh foto <url> <url> | sudo tee /root/plataforma-antes/despues >/dev/null
sudo sh /opt/plataforma/deploy/aislamiento.sh comparar /root/plataforma-antes/foto /root/plataforma-antes/despues
```

Si dice `ABORTAR`, revise cada línea (un puerto efímero puede cambiar solo) y, si la causa es nuestra, aplique la
marcha atrás (paso 15).

## 9. Publicar (solo con la lista del paso 0 completa)

```bash
sudo tailscale serve status                                     # antes: anote las rutas que ya hay
sudo tailscale serve  --bg --https=8443 http://127.0.0.1:8010   # primero: solo la red privada
sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8010   # después: público
sudo tailscale funnel --https=8443 off                          # reversa: solo este puerto
```

**Nunca** use `tailscale funnel reset`, `tailscale serve reset`, `--https=443 off`, `tailscale up` ni
`tailscale set`: afectan a las otras aplicaciones. La sintaxis de `serve`/`funnel` cambia entre versiones: confirme
con `tailscale serve --help` (NV).

Después de cada uno de los dos primeros comandos repita la foto y la comparación del paso 8, y abra desde fuera cada
ruta que ya existía: debe responder igual que antes.

Lista de apertura (además: límites de CPU y memoria fijados, paso 7):
1. Desde un teléfono con datos móviles aparece el ingreso.
2. Las demás aplicaciones responden igual y `funnel status` conserva las líneas que tenía antes.
3. `/admin/`, `/api/docs` y `/_e2e/login/x/` dan 404.
4. Con la otra aplicación abierta en el mismo navegador, ambas sesiones funcionan.
5. Los intentos fallidos repetidos bloquean, y el registro muestra la IP real del visitante.
6. Hay un respaldo del día fuera de la máquina y la restauración se ensayó.
7. No hay cuentas `fx-*`, sin clasificar ni con clave temporal vencida (`plataforma-manage cuenta listar`), y todas
   las `INTERNO` muestran «2.º factor».
8. La reversa se probó: 8443 deja de responder y lo demás publicado sigue igual.

`JEJ_ENTORNO=PRUEBA` hasta que se autoricen datos reales, con base nueva.

## 10. Respaldo

Diario, 14 copias en `/srv/plataforma/respaldos` (base y documentos, con SHA-256). **No incluye**:
- los paquetes de Archivos 3D: se conservan en la oficina;
- `/etc/plataforma.env`;
- la copia cifrada **fuera de la máquina**, que está pendiente de definir (herramienta y destino). Sin ella, un
  daño del disco pierde los respaldos.

La base respaldada incluye las huellas de las contraseñas y **las claves del segundo factor**: trate cada respaldo
como un secreto y cifre toda copia que salga del servidor.

Todavía no hay aviso si el respaldo falla: revise `systemctl --failed` y la fecha del último.

```bash
sudo /opt/plataforma/deploy/plataforma-manage restaurar /srv/plataforma/respaldos/<respaldo> --solo-comprobar
```

## 11. Restauración (ensayo y real)

Solo escribe sobre una base **sin tablas** y un almacén **vacío**.

La ida y vuelta con PostgreSQL tiene prueba (`test_respaldo_pg.py`, job `linux-pg`), que no reemplaza el ensayo en
el servidor. Los comandos de esta sección están **NV**. `<puerto>` es el de nuestro clúster: confírmelo con `pg_lsclusters`
(fila `plataforma`) antes de cada uso.

**Ensayo**, sin tocar lo que está en uso, con base, carpeta y variables aparte:

```bash
sudo -u postgres createdb -p <puerto> --owner plataforma plataforma_ensayo
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma/ensayo /srv/plataforma/ensayo/almacen
sudo install -o root -g root -m 600 /etc/plataforma.env /etc/plataforma-ensayo.env
sudo sed -i -e 's#^JEJ_DB_NAME=.*#JEJ_DB_NAME=plataforma_ensayo#' \
    -e 's#^JEJ_ALMACEN_DIR=.*#JEJ_ALMACEN_DIR=/srv/plataforma/ensayo/almacen#' /etc/plataforma-ensayo.env
sudo grep -E '^JEJ_(DB_NAME|DB_PORT|ALMACEN_DIR)=' /etc/plataforma-ensayo.env   # revise antes de seguir
sudo PLATAFORMA_ENV=/etc/plataforma-ensayo.env /opt/plataforma/deploy/plataforma-manage \
    restaurar /srv/plataforma/respaldos/<respaldo>
```

Compara filas por tabla, `route_sha256` de cada versión y el SHA-256 de cada documento. Anote cuánto tardó.
Ante `INTEGRIDAD_ROTA` no use esa copia: pruebe la anterior. Al terminar, borre **solo lo del ensayo**:

```bash
sudo -u postgres dropdb -p <puerto> plataforma_ensayo
sudo rm -rf /srv/plataforma/ensayo
sudo rm /etc/plataforma-ensayo.env
```

**Real.** La base y la carpeta actuales se renombran, no se borran:

```bash
sudo systemctl stop plataforma-web plataforma-worker plataforma-respaldo.timer
sudo -u postgres psql -p <puerto> -d postgres -c 'ALTER DATABASE plataforma RENAME TO plataforma_anterior'
sudo -u postgres createdb -p <puerto> --owner plataforma plataforma
sudo mv /srv/plataforma/almacen /srv/plataforma/almacen.anterior
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma/almacen
sudo /opt/plataforma/deploy/plataforma-manage restaurar /srv/plataforma/respaldos/<respaldo>
# copie los paquetes desde la oficina a /srv/plataforma/paquetes/ y compruébelos
sudo /opt/plataforma/deploy/plataforma-manage visor verificar
sudo systemctl start plataforma-web plataforma-worker plataforma-respaldo.timer
```

## 12. Actualizar y revertir

1. `sudo systemctl start plataforma-respaldo` y confirme que terminó bien. Si la versión nueva trae migraciones de
   cuentas, siga además «Migraciones de cuentas» del paso 6.
2. Anote el commit actual, traiga la versión aprobada y repita los pasos 3 y 6.
3. `sudo systemctl restart plataforma-web plataforma-worker plataforma-nginx` y repita el paso 8.

Reversa: vuelva al commit anterior y repita. Si la versión nueva aplicó migraciones, restaure además el respaldo
del punto 1 (paso 11, real).

## 13. Si algo falla

```bash
systemctl status 'plataforma-*'; systemctl --failed
sudo journalctl -u plataforma-web -u plataforma-worker --since -1h
sudo tail /var/log/plataforma-nginx/acceso.log /var/log/plataforma-nginx/error.log
df -h /srv/plataforma
```

`error.log` solo registra fallas críticas, a propósito: en niveles menores nginx escribe la consulta completa, con
los tokens. Si sospecha que alguien entró sin permiso, cierre la publicación (paso 9, reversa) antes de investigar.

## 14. Restablecer el acceso de una persona

1. **Verifique la identidad antes de tocar nada**: en persona, o por videollamada o teléfono a un número que ya
   tenía registrado. No basta un correo o mensaje que pida el cambio, ni datos que la persona le dicte desde él.
   Si la pide un externo, confirme además con quien la invitó. Anote quién pidió, cómo verificó y la fecha.
2. Desde un terminal interactivo (el comando lo exige):

| Caso | Comando (`M=/opt/plataforma/deploy/plataforma-manage`) |
|---|---|
| Bloqueada por intentos fallidos | `sudo $M cuenta desbloquear <usuario>` |
| Perdió la clave | `sudo $M cuenta restablecer <usuario>` |
| Perdió el segundo factor (teléfono) | `sudo $M cuenta restablecer <usuario> --quitar-segundo-factor` |
| Sospecha de cuenta tomada | `sudo $M cuenta desactivar <usuario>`; investigue antes de `reactivar` |

3. `restablecer` muestra **una sola vez** una clave temporal que vence en 72 h, cierra sus sesiones y anula las
   invitaciones que esa cuenta creó. Entréguela por un canal distinto del que usó para pedirla; no la guarde en
   chats, correos ni archivos.
4. La persona ingresa, cambia la clave y, si se le quitó el segundo factor y es `INTERNO`, lo vuelve a activar.
   Confirme con ella.

Una invitación vencida o perdida no se restablece: quien administra el proyecto crea otro enlace en «Personas»
(el anterior deja de servir).

**Contacto de soporte.** `JEJ_SOPORTE_CONTACTO` en `/etc/plataforma.env` es solo una anotación para quien opera: la
aplicación **no la lee ni la muestra**. Entregue ese contacto a cada persona al crear su cuenta.

Si quien pierde el acceso es usted, el mismo procedimiento sirve desde el servidor: proteja su acceso SSH y
Tailscale, porque quien lo tenga puede restablecer cualquier cuenta.

## 15. Marcha atrás (quitar la plataforma sin tocar nada más)

Cada línea nombra solo cosas nuestras. Haga antes un respaldo y sáquelo de la máquina.

```bash
# 1. dejar de publicar (solo nuestro puerto)
sudo tailscale funnel --https=8443 off
sudo tailscale serve --https=8443 off
# 2. detener y quitar nuestras unidades y reglas
sudo systemctl disable --now plataforma-respaldo.timer plataforma-nginx.service plataforma-worker.service plataforma-web.service
sudo rm /etc/systemd/system/plataforma-web.service /etc/systemd/system/plataforma-worker.service
sudo rm /etc/systemd/system/plataforma-nginx.service /etc/systemd/system/plataforma-respaldo.service
sudo rm /etc/systemd/system/plataforma-respaldo.timer
sudo rm -rf /etc/systemd/system/plataforma-web.service.d /etc/systemd/system/plataforma-worker.service.d
sudo rm -rf /etc/systemd/system/plataforma-nginx.service.d /etc/systemd/system/plataforma-respaldo.service.d
sudo rm /etc/logrotate.d/plataforma /etc/plataforma-nginx.conf
sudo systemctl daemon-reload
```

**Borrado de datos: irreversible, paso aparte y solo con confirmación expresa.** Nombre siempre el clúster
`plataforma`; el clúster del sistema no se toca.

```bash
pg_lsclusters                                  # confirme versión, nombre y puerto
sudo pg_dropcluster <v> plataforma --stop
sudo rm /etc/plataforma.env                    # y /etc/plataforma-ensayo.env si existe
sudo rm -rf /opt/plataforma /srv/plataforma /var/log/plataforma-nginx /var/cache/plataforma-nginx
sudo userdel plataforma
```

Termine con la foto y la comparación del paso 8 contra `/root/plataforma-antes/foto` (copie antes `aislamiento.sh`
fuera de `/opt/plataforma` si va a borrarla): todo lo anterior debe seguir ahí.
