# Instalación y operación en el servidor (encargo 36, parte local)

La ejecuta la persona encargada del servidor, que también da el soporte. Nada de esta guía se ha probado en un
servidor: nginx, systemd, PostgreSQL, Tailscale y todos los comandos de sistema están **NV** (no verificados).

`@HOST@` es el nombre público, sin puerto. No escriba nombres reales, IP, usuarios ni claves en el repositorio.

```
Internet → Tailscale :8443 → nginx propio 127.0.0.1:8010 → uvicorn 127.0.0.1:8011 → PostgreSQL propio
                                    └ estáticos y /_paquetes/          worker (db_worker) ┘
```

## 0. Antes de empezar: lo que falta

**Para instalar:**
- [ ] El entorno `servidor` de `pixi.toml` (solo linux-64: psycopg, pool y nginx; ficha E36 T1) **no existe**.
  Agregarlo cambia dependencias y requiere aprobación. Las unidades esperan
  `/opt/plataforma/.pixi/envs/servidor/`.

**Para publicar en internet (pasos 9 en adelante), además:**
- [ ] Cookies `__Host-` y mensajes en sesión (T2). Hoy `sessionid` y `csrftoken` **chocan** con los de otra
  aplicación Django del mismo nombre de host, aunque use otro puerto.
- [ ] Rutas de Documentos cerradas en `prod` hasta el encargo 37 (T2b).
- [ ] Comando `salud`, avisos y purga (T3 y T6), y la prueba de despliegue en CI Linux (T8).

Mientras falte algo de la segunda lista, llegue solo hasta el paso 8.

## 1. Comprobación previa (solo lectura)

```bash
tailscale version; tailscale funnel status; tailscale serve status
sudo ss -ltnp | grep -E ':(443|8443|8010|8011|5432|5433|80)\b'
ls /etc/nginx/sites-enabled
nproc; free -h; df -h; cat /etc/os-release; timedatectl
pg_lsclusters
sudo ufw status; journalctl --disk-usage
getent passwd plataforma; ls -ld /opt/plataforma /srv/plataforma /etc/plataforma.env
```

Siga solo si 8443, 8010 y 8011 están libres y no existen el usuario ni las carpetas `plataforma`.
**Guarde la salida de `funnel status`**: sirve para comprobar después que 443 no cambió.

## 2. Usuario y carpetas

```bash
sudo useradd --system --home-dir /srv/plataforma --shell /usr/sbin/nologin plataforma
sudo install -d -o root -g root -m 755 /opt/plataforma
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma
sudo install -d -o plataforma -g plataforma -m 750 /srv/plataforma/{estaticos,almacen,paquetes}
sudo install -d -o plataforma -g plataforma -m 700 /srv/plataforma/respaldos
```

## 3. Código, entorno y visor

Ponga en `/opt/plataforma` la versión aprobada (un commit o etiqueta, con árbol limpio). Con el entorno
`servidor` ya definido (paso 0):

```bash
cd /opt/plataforma
pixi install --locked -e servidor
pixi run --frozen npm-ci && pixi run --frozen build-visor && pixi run --frozen sync-estaticos
```

`pixi run` se usa solo para instalar. Los servicios llaman directo al Python del entorno.

## 4. PostgreSQL propio

Un clúster aparte, en otro puerto, para no compartir reinicios ni conexiones (Debian o Ubuntu; `<v>` es la
versión instalada). `pg_dump` y `pg_restore` deben ser de esa versión o posterior.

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
- HSTS vale para todo el nombre de host: debe ser igual a lo que ya envíe la otra aplicación que use ese nombre.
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

Clasifique **todas** las cuentas antes de publicar: a una cuenta sin clasificar no se le exige segundo factor.

## 7. nginx propio y servicios

No toque el nginx del sistema.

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
Los límites de memoria de las unidades (`MemoryMax=`) están sin fijar: dependen de la capacidad medida en el paso 1.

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
sin `Content-Encoding`. Al recargar, 304. Reinicie la máquina y confirme que todo vuelve solo.

## 9. Publicar (solo con la lista del paso 0 completa)

```bash
sudo tailscale serve  --bg --https=8443 http://127.0.0.1:8010   # primero: solo la red privada
sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8010   # después: público
sudo tailscale funnel --https=8443 off                          # reversa: solo este puerto
```

**Nunca** use `tailscale funnel reset`, `tailscale serve reset` ni `--https=443 off`: afectan a las otras
aplicaciones.

Lista de apertura:
1. Desde un teléfono con datos móviles aparece el ingreso.
2. Las demás aplicaciones responden igual y `funnel status` conserva sus líneas de 443.
3. `/admin/`, `/api/docs` y `/_e2e/login/x/` dan 404.
4. Con la otra aplicación abierta en el mismo navegador, ambas sesiones funcionan.
5. Los intentos fallidos repetidos bloquean, y el registro muestra la IP real del visitante.
6. Hay un respaldo del día fuera de la máquina y la restauración se ensayó.
7. No hay cuentas `fx-*`, sin clasificar ni con clave temporal vencida (`plataforma-manage cuenta listar`), y todas
   las `INTERNO` muestran «2.º factor».
8. La reversa se probó: 8443 deja de responder y 443 sigue igual.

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

Ensayo, sin tocar lo que está en uso: cree la base `plataforma_ensayo` y la carpeta
`/srv/plataforma/ensayo/almacen`; copie `/etc/plataforma.env` a `/etc/plataforma-ensayo.env` (600) y cambie ahí
`JEJ_DB_NAME` y `JEJ_ALMACEN_DIR`.

```bash
sudo PLATAFORMA_ENV=/etc/plataforma-ensayo.env /opt/plataforma/deploy/plataforma-manage \
  restaurar /srv/plataforma/respaldos/<respaldo>
```

Compara filas por tabla, `route_sha256` de cada versión y el SHA-256 de cada documento. Anote cuánto tardó.
Ante `INTEGRIDAD_ROTA` no use esa copia: pruebe la anterior.

Real: detenga `plataforma-web`, `plataforma-worker` y `plataforma-respaldo.timer`; **renombre** (no borre) la base
y la carpeta `almacen`; créelas vacías; restaure; copie los paquetes desde la oficina a `paquetes/`; ejecute
`plataforma-manage visor verificar`; inicie los servicios.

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
