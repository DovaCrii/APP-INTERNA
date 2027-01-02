# Instalación y operación de SOFOS Viewer en el servidor (encargos 58 y 63)

La ejecuta la persona encargada del servidor. **La lista corta de comandos está en
[`INSTALAR_VIEWER_PASOS.md`](INSTALAR_VIEWER_PASOS.md)**; aquí está el porqué, las comprobaciones y la operación.
Nada de esto se ha probado en un servidor: Hyper-V, el formateo, nginx, systemd, PostgreSQL, Tailscale, `scp` y el
montaje al arrancar están **NV** (no verificados). Instalar requiere la autorización del dueño; publicar en internet
requiere **otra autorización** y no está en esta guía.

`<nombre público>` es el nombre del servidor, sin puerto. No escriba nombres reales, IP, usuarios ni claves en el
repositorio. Las contraseñas y claves las escribe usted en el servidor.

```
Red privada → Tailscale :8443 → nginx propio 127.0.0.1:8020 → uvicorn 127.0.0.1:8021 → PostgreSQL propio
                                             └ estáticos y /_paquetes/
```

No hay el worker de la plataforma. La aplicación es la de `config.settings.viewer_prod` (ADR 0054). Tres tareas
diarias propias (respaldo, comprobación de paquetes y control de espacio) y, con la carga web (ADR 0055), dos
servicios más: la cola y el conversor aislado.

Cada bloque dice en qué equipo se escribe. Indicadores: SERVIDOR `<cuenta>@<servidor>:~$`, ANFITRIÓN
`PS C:\Users\<usuario>>` (como administrador), OFICINA `PS <carpeta del repositorio>>`.

## 0. Reglas y requisitos

**Manda sobre toda la guía: no afectar a lo que ya corre en el servidor (AeroControl ni ningún otro proyecto).**
- No instale ni actualice paquetes del sistema, ni reinicie la máquina.
- No toque el nginx ni el PostgreSQL del sistema, ni archivos, usuarios o unidades de otras aplicaciones.
- Las carpetas de respaldos de AeroControl **no se tocan**: ni permisos, ni contenido, ni nombre.
- `/srv/datos` es un recurso de otro equipo: no se usa para el visor ni se toca.
- Todo lo nuestro lleva el prefijo `sofosviewer`. Solo se inician, detienen o recargan unidades `sofosviewer-*` y
  nuestro clúster de base.
- En Tailscale solo se agrega y se quita el puerto 8443. El visor va solo en la red privada.
  Nunca `reset`, ni nada sobre otros puertos.
- El 8443 queda para SOFOS Viewer (ADR 0054 §5). `docs/operacion/DESPLIEGUE.md` usa el mismo puerto para la
  plataforma, que por ahora no se publica: no se pueden publicar las dos así.

**Antes de instalar:**
- [ ] Aprobación del dueño del servidor para: usuario y carpetas `sofosviewer`, clúster PostgreSQL propio, unidades
  systemd, regla de logrotate, disco nuevo (si corresponde) y puerto 8443 en la red privada.
- [ ] `pixi` instalado en la cuenta operadora (lo instala usted; no está en el servidor). El entorno `servidor`
  descarga unos 174 MB de conda-forge, más PyPI y npm (ADR 0010, anexo).
- [ ] PostgreSQL 15 o superior ya presente, con `pg_createcluster`, `pg_dump` y `pg_restore`.
- [ ] En el nombre público no se sirve nada por HTTP sin cifrar (HSTS vale para todo el nombre; ver sección 6).
- [ ] La versión a instalar es un commit aprobado que trae esta carpeta `deploy/sofosviewer/`.

## 1. Dónde queda cada cosa

| Lugar | Qué | Dueño y permisos |
|---|---|---|
| `/srv/sofosviewer/.sofosviewer-disco` | marca; sin ella no arranca nada | root 644 |
| `/srv/sofosviewer/recepcion/` | lo que llega de la oficina por `scp` | cuenta operadora 750 |
| `/srv/sofosviewer/entrada/` | copia que se está publicando | root:sofosviewer 750 |
| `/srv/sofosviewer/{paquetes,almacen,estaticos}/` | datos publicados y estáticos | sofosviewer 750 |
| `/srv/sofosviewer/fuentes/` | originales guardados | root 700 |
| `/srv/sofosviewer/respaldos/` | respaldos diarios | sofosviewer 700 |
| `/srv/sofosviewer/apartado/` | lo que se aparta sin borrar | root 700 |
| `/srv/sofosviewer/publicaciones.tsv` | registro de lo publicado | root 600 |
| `/srv/sofosviewer/cargas/` | lo que se sube, originales, órdenes y fichas de copia | sofosviewer:sofosviewer-conv 2750 |
| `/srv/sofosviewer/cargas/copia/{confirmadas,conexion}/` | lo que escribe la cuenta de copia | sofosviewer:sofosviewer-copia 2770 |
| `/srv/sofosviewer/conversion/` | trabajo del conversor | sofosviewer-conv:sofosviewer 2770 |
| `/var/lib/sofosviewer-copia/` | acceso SSH de la copia | root |
| `/opt/sofosviewer-versiones/<commit>/` | cada versión compilada | root |
| `/opt/sofosviewer` | enlace a la versión en uso | root |
| `/etc/sofosviewer.env`, `/etc/sofosviewer-instalacion.env` | claves y ajustes; parámetros | root 600; 644 (sin secretos) |

Con `DATOS=disco`, `/srv/sofosviewer` es un disco aparte (VHDX fijo en D: del anfitrión). Con `DATOS=sistema` es una
carpeta del disco del sistema, con la misma marca; se puede pasar después al disco (sección 9). En ambos casos, sin
la marca los servicios y `sofosviewer-manage` no arrancan (código 78): así un disco sin montar no se llena por
debajo. Las unidades `sofosviewer-*` (web, nginx, cola, conversor, tareas y compilación) quedan bajo
`sofosviewer.slice`, con `MEMORIA_MAX` y `CPU_MAX`. **El clúster PostgreSQL propio queda fuera de ese tope.**
El conversor tiene además topes propios, menores (`CONVERSION_*` en `instalacion.env`).

## 2. Parámetros y revisión previa

`instalacion.env` no tiene valores por defecto: si falta uno, el guion sale con código 2. Se lee como texto.
`preflight` **solo lee**: muestra sistema, memoria, CPU, discos, PostgreSQL, `pixi`, Tailscale, hora, HSTS actual,
consumo por servicio y choques; termina en `APTO` o en líneas `FALTA:`. Se ejecuta **antes** de preparar el disco
(después, los choques informan que `/srv/sofosviewer` ya existe: es esperado). Si `ssh` o Tailscale no responden,
no siga.

Antes y después de instalar, saque la foto y compárela (pasos 4 y 11 de la lista): `comparar` debe decir que todo lo
anterior sigue igual, **incluida la respuesta de AeroControl**.

## 3. Disco de datos

`preparar-disco formatear` solo acepta un disco que no estaba en la foto, con los bytes y el LUN que imprimió el
anfitrión, sin particiones, montaje, swap, dependientes ni firmas, y con el primer MiB en ceros. Pide escribir
`FORMATEAR /dev/sdX <bytes>`. Crea `ext4` sobre el disco completo, agrega una línea a `/etc/fstab`
(`nofail,nosuid,nodev,noexec`), guarda el `fstab` anterior en `/root/sofosviewer-antes/` y lo restaura si
`findmnt --verify` empeora. **No reinicie para probar el montaje al arranque**: queda NV hasta el próximo reinicio
planificado.

En el anfitrión, `2-crear-disco.ps1` se niega si la ruta no está en D:, no termina en `.vhdx` o ya existe; si la
máquina no existe, no tiene SCSI o tiene puntos de control o réplica; o si no queda la reserva pedida en D:. Nunca
apaga la máquina. Si el anfitrión bloquea el guion por venir de otro equipo, use `Unblock-File` sobre él.

## 4. Programa y base

`instalar programa` comprueba el SHA-256, extrae en `/opt/sofosviewer-versiones/<commit>`, **compila sin
privilegios** (`npm ci` y `vite build` ejecutan código de terceros) dentro del slice y deja el enlace
`/opt/sofosviewer`. Si una compilación falla, mueva la carpeta a medias (`mv <carpeta> <carpeta>.fallida`) y repita.

`instalar base` crea un clúster PostgreSQL propio y vacío en `PG_PUERTO`; nada del clúster existente se lee, cambia
ni reinicia. La clave de la base la escribe usted.

`instalar programa` y `actualizar` compilan además el entorno de conversión y PotreeConverter 2.1.5 con el parche de
SOFOS: tarda y descarga más paquetes. Si la compilación falla, la versión anterior sigue en uso; mueva la carpeta a
medias a `<carpeta>.fallida` y repita una vez.

## 5. Claves y ajustes

`instalar ajustes` crea `/etc/sofosviewer.env` desde el ejemplo y se detiene. Complételo con `sudoedit` y repita: no
sigue mientras falte algo o quede `@HOST@`. La clave de Django se genera en el servidor con
`python3 -c 'import secrets; print(secrets.token_urlsafe(50))'`. Después ejecuta `check --deploy`, `migrate` y `collectstatic`.
`check --deploy` avisa que falta `JEJ_CLAVE_SEUDONIMO`: es esperado.

## 6. Decisiones que van en el archivo de ajustes

- `JEJ_DISCO_RESERVA_GB`: GB que deben quedar libres, decididos según `df -h`; la aplicación no inicia sin ella y
  rechaza publicar un paquete que la dejaría por debajo.
- `JEJ_SEGUNDO_FACTOR=0` (decisión del dueño, 2026-12-30: «seguir sin él»): la clave sola basta para entrar, **también
  con datos reales, solo dentro de la red privada Tailscale**, hasta que el dueño decida retomarlo (ADR 0054 §15).
  Para activarlo: `JEJ_SEGUNDO_FACTOR=1` en `/etc/sofosviewer.env` y `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender`; desde
  entonces toda cuenta debe tener segundo factor. Antes de publicar en internet vuelve a `1`. Si falta, vale `1`.
- `JEJ_REGISTRO_LIBRE=1` (decisión del dueño, 2026-12-30): cualquiera que llegue a la página puede crear su cuenta,
  sin ver nada hasta que se le asigne un proyecto (sección 7). Para apagar el registro, `0` y
  `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender`; las cuentas ya creadas se siguen atendiendo.
  `JEJ_REGISTRO_MAX_PENDIENTES` (opcional, 20) limita las cuentas que esperan.
- `JEJ_REGISTRO_DOMINIO`: el dominio real del correo de la oficina, sin @ (uno solo). Lo escribe quien instala, **solo
  en `/etc/sofosviewer.env`, nunca en el repositorio**. Con el registro en `1` es obligatorio: `instalar` y
  `actualizar` se detienen sin él y la aplicación no inicia (también en un servidor ya instalado).
- HSTS (`JEJ_HSTS_*`) viene vacío y hay que decidirlo: vale para **todo el nombre de host** (todos sus puertos), lo
  comparten las demás aplicaciones y el navegador lo recuerda. `preflight` muestra lo que se envía hoy: use **el mismo
  valor**. `JEJ_HSTS_SECONDS` debe ser 1 o más (la aplicación no admite 0 ni vacío); si hoy no se envía nada, el
  valor lo decide el dueño antes de instalar.
- Guarde `JEJ_SECRET_KEY` y la contraseña de la base **fuera del servidor**: no van en el respaldo.
- **Carga desde la página** (`JEJ_CARGA_WEB=1`): las variables `JEJ_CARGA_*`, `JEJ_CONVERSION_*` y `JEJ_IFC_*` son
  obligatorias; la tabla con los valores decididos está en el paso 9 de la lista. Primera instalación con
  `JEJ_CONVERSION_NUBES=1` (probado en ensayo), máximo 200 millones de puntos por nube. Con `0` solo se suben IFC y
  octree preparado.
- **Después de cambiar `/etc/sofosviewer.env` o un límite, repita `instalar encender`**: reinicia web, nginx, cola y
  conversor, y avisa si hay una conversión en curso. Los límites se cambian en `/etc/sofosviewer-instalacion.env`.
- No copie el archivo de otra aplicación. `con-entorno-propio` corta el arranque si la base, el usuario o las carpetas
  no son las del viewer.

## 7. Primer administrador y primer proyecto

En el SERVIDOR (`<cuenta>@<servidor>:~$`), desde un terminal interactivo (el comando lo exige para mostrar la clave
temporal). En producción no hay ingreso de superusuario ni `/admin/`.

```bash
M=/opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage
sudo $M cuenta crear <usuario> --tipo INTERNO           # muestra UNA vez la clave temporal (vence en 72 h)
sudo $M cuenta administrador <usuario>
```

El administrador general aprueba cuentas, invita y entra en todos los proyectos. El primer proyecto **se crea en la
página** («Cargar proyecto»), con código, nombre, **unidad de las nubes** y de dónde sale. Toda cuenta aprobada puede
crear proyectos y administra los suyos. No se puede dejar el sistema sin administrador general.

Al ingresar, la persona cambia la clave (10 caracteres o más en el viewer) y, con `JEJ_SEGUNDO_FACTOR=1`, activa el segundo
factor con su teléfono; el servidor necesita la hora correcta (`timedatectl`), también para quien lo active por su
cuenta. El ADMIN también carga y emite (ADR 0054 §8).

**Cuentas creadas por la propia persona** (registro libre). Solo un administrador general las ve en Inicio,
«Cuentas por asignar». **Confirme quién es antes de asignar**: el nombre lo escribió la persona y la aplicación no
verifica identidad. El correo es declarado, sin verificar: **escriba a ese correo y pida que le confirmen el
usuario**; si no responde o no lo reconoce, no asigne. Una cuenta creada antes de pedir correo dice «Sin correo
declarado»: confírmela por un medio que usted reconozca. «Asignar» le da el rol Revisor o
Publicador en un proyecto, o «Solo aprobar, sin proyecto»; «Rechazar cuenta» la desactiva y ese usuario no se puede volver a registrar (se
reactiva con `sudo $M cuenta reactivar <usuario>`; queda de nuevo por asignar). El correo de una cuenta rechazada
se puede volver a registrar; si después la reactiva, dos cuentas activas pueden quedar con el mismo correo.

## 8. Encender, abrir y comprobar

`instalar encender` instala unidades, slice con sus límites, nginx, logrotate y el tapado de `RESPALDOS_AJENOS`,
enciende, espera `/health/` en `127.0.0.1:8020` y **solo imprime** la orden de Tailscale. Se niega si el 8443 ya está
abierto a internet.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
systemd-analyze verify /etc/systemd/system/sofosviewer-*.service
sudo logrotate -d /etc/logrotate.d/sofosviewer          # simulación, no rota nada
sudo journalctl -u sofosviewer-disco -n 5               # «Espacio suficiente.»
H='Host: <nombre público>'
curl -si -H "$H" http://127.0.0.1:8020/health/                 # 200
curl -si -H "$H" http://127.0.0.1:8020/_paquetes/x             # 404 (acceso directo)
curl -si -H "$H" http://127.0.0.1:8020/admin/                  # 404
curl -s  -H 'Host: otro.invalid' http://127.0.0.1:8020/        # sin respuesta
curl -si -H "$H" 'http://127.0.0.1:8020/invitacion/?t=MARCA-DE-PRUEBA' >/dev/null
sudo grep -r MARCA-DE-PRUEBA /var/log/sofosviewer-nginx/       # nada
sudo journalctl -u 'sofosviewer-*' | grep MARCA-DE-PRUEBA      # nada
```

Con `RESPALDOS_AJENOS` definido, compruebe que las unidades no pueden leer esa carpeta (las dos primeras deben decir
«Permission denied»; si un `pid` es 0, el servicio no está en marcha y la comprobación no vale):

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
for u in web nginx; do
  pid=$(systemctl show -p MainPID --value sofosviewer-$u)
  sudo nsenter -t "$pid" -m setpriv --reuid=sofosviewer --regid=sofosviewer --clear-groups ls '<carpeta ajena>'
done
sudo -u sofosviewer ls '<carpeta ajena>'                # fuera de las unidades: avise a su dueño si puede leer
```

Abrir en la red privada:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo tailscale serve status                                     # antes: anote las rutas que ya hay
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8020    # solo la red privada
sudo tailscale serve --https=8443 off                           # reversa: solo este puerto
```

**Nunca** use el subcomando de Tailscale que publica en internet, `serve reset`, `--https=443 off`, `up` ni `set`. La
sintaxis cambia entre versiones: confirme con `tailscale serve --help` (NV). Después abra desde otro equipo cada ruta
que ya existía, y al ingresar confirme que el registro de nginx muestra la IP real de la persona. Parta con dos o tres
personas. Mida el consumo con `systemd-cgtop` y ajuste `MEMORIA_MAX`/`CPU_MAX` en
`/etc/sofosviewer-instalacion.env`, seguido de `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender`.

## 9. Disco: pasar del sistema al disco nuevo, y ampliarlo

**Del disco del sistema (`DATOS=sistema`) al disco nuevo, sin borrar el origen.** Antes: respaldo (sección 12) y
`sudo sh preparar-disco foto`; luego cree el disco en el anfitrión. Después:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo systemctl stop sofosviewer-web sofosviewer-nginx sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo systemctl stop sofosviewer-disco.timer sofosviewer-cola sofosviewer-conversion
sudo mv /srv/sofosviewer /srv/sofosviewer-sistema           # los datos quedan intactos con otro nombre
cd /opt/sofosviewer/deploy/sofosviewer/instalacion
sudo sh preparar-disco formatear /dev/sdX --bytes <n> --lun <n>
sudo cp -a /srv/sofosviewer-sistema/. /srv/sofosviewer/
sudo chown root:sofosviewer /srv/sofosviewer && sudo chmod 751 /srv/sofosviewer
sudo diff -r /srv/sofosviewer-sistema /srv/sofosviewer      # solo puede diferir «lost+found»
sudo chown root:root /srv/sofosviewer-sistema && sudo chmod 700 /srv/sofosviewer-sistema   # lleva claves
sudoedit /etc/sofosviewer-instalacion.env                    # DATOS=disco
sudo systemctl start sofosviewer-web sofosviewer-nginx sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo systemctl start sofosviewer-disco.timer
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender    # vuelve a encender cola y conversor
sudo /opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage visor verificar
```

Si `formatear` se niega **antes** de formatear, devuelva el nombre (`sudo mv /srv/sofosviewer-sistema
/srv/sofosviewer`) y encienda.

**Si falla después de formatear** (no repita `formatear`: el disco ya tiene datos de sistema de archivos), termine a
mano. Si la carpeta `/srv/sofosviewer` no existe, créela y protéjala (`sudo mkdir` y `sudo chattr +i`):

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo blkid /dev/sdX                        # anote el UUID
grep sofosviewer /etc/fstab                # si no está la línea, agréguela con sudoedit:
# UUID=<uuid> /srv/sofosviewer ext4 defaults,nofail,nosuid,nodev,noexec 0 2
sudo systemctl daemon-reload && sudo mount /srv/sofosviewer
findmnt /srv/sofosviewer                   # solo si muestra el disco, escriba la marca
printf 'sofosviewer-datos-1\n' | sudo tee /srv/sofosviewer/.sofosviewer-disco
```

**Volver al disco del sistema** después de haber usado el disco nuevo: se copia desde el disco (lo publicado desde la
migración solo está ahí), no desde `-sistema`.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo systemctl stop sofosviewer-web sofosviewer-nginx sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo systemctl stop sofosviewer-disco.timer sofosviewer-cola sofosviewer-conversion
sudo cp -a /srv/sofosviewer/. /srv/sofosviewer-vuelta
sudo diff -r /srv/sofosviewer /srv/sofosviewer-vuelta     # solo puede diferir «lost+found»
sudo umount /srv/sofosviewer
sudoedit /etc/fstab                                       # borre SOLO la línea de /srv/sofosviewer
sudo systemctl daemon-reload                              # sin esto systemd puede volver a montar el disco
findmnt /srv/sofosviewer                                  # no debe mostrar nada
sudo chattr -i /srv/sofosviewer && sudo rmdir /srv/sofosviewer
sudo mv /srv/sofosviewer-vuelta /srv/sofosviewer
sudoedit /etc/sofosviewer-instalacion.env                 # DATOS=sistema
sudo systemctl start sofosviewer-web sofosviewer-nginx sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo systemctl start sofosviewer-disco.timer
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender
```

`/srv/sofosviewer-sistema` se borra **solo** cuando el dueño lo confirme, con los datos ya comprobados.

**Ampliar el disco** (NV): en el anfitrión, `Resize-VHD -Path <ruta> -SizeBytes <n>GB` (disco SCSI, sin apagar) y en el
servidor `echo 1 | sudo tee /sys/class/block/sdX/device/rescan` y `sudo resize2fs /dev/sdX`. Respaldo antes; no hay
particiones que mover.

## 10. Preparar en la oficina, publicar y probar con un FIXTURE

**Preparar (PC de la oficina, no el servidor).** Necesita el comando `python -m jej_worker.preparar` (encargo 57),
el entorno `geo` y `server` y `worker` en `PYTHONPATH`. Desde la raíz del repositorio, en PowerShell:

OFICINA (`PS <carpeta del repositorio>>`):

```powershell
$env:PYTHONPATH = "$PWD\server;$PWD\worker"
pixi run -e geo python -m jej_worker.preparar --help
pixi run -e geo python -m jej_worker.preparar nube <origen> <destino> --id <id> --fixture `
  --unidad <nombre> --factor-a-m <m por unidad> --fuente-unidad "<fuente>" `
  --convertidor <ruta de PotreeConverter.exe> --version-convertidor <versión>
pixi run -e geo python -m jej_worker.preparar ifc <origen> <destino> --id <id> --fixture `
  --tolerancia-lineal-m <m> --tolerancia-angular-rad <rad> --fuente-tolerancias "<fuente>" `
  --elementos-por-bloque <n>
```

En Linux o Git Bash: `export PYTHONPATH="$PWD/server:$PWD/worker"` (separador `:`). La variable vale solo para
esa terminal. `<destino>` no debe existir. Nada tiene valor por defecto; con datos reales es `--real`.
`preparar nube` admite además `--plazo-s <segundos>` (opcional, sin valor por defecto): corta PotreeConverter si lo supera.

**Enviar y publicar.** `enviar.ps1` valida `paquete.json` y cada archivo, exige en el servidor el doble del envío más
la reserva, copia a `recepcion/<n>.parcial` y renombra. `publicar` mueve el paquete a `entrada/`, lo publica, anota
SHA-256 y UUID en `publicaciones.tsv` y borra solo esa copia; si falla, lo devuelve a `recepcion/`. Con
`--guardar-fuente` deja el original en `fuentes/` sin sobrescribir. Si se interrumpe, revise `entrada/` antes de
repetir.

OFICINA (`PS <carpeta del repositorio>>`):

```powershell
.\deploy\sofosviewer\oficina\enviar.ps1 -Paquete <carpeta> -Servidor <cuenta>@<servidor> -Fuente <original>
```

```bash
P=/opt/sofosviewer/deploy/sofosviewer/instalacion/publicar
sudo sh $P <n> --proyecto <CODIGO> --carpeta <carpeta> --nombre "<nombre>" --usuario <usuario> --guardar-fuente
```

La versión queda «Por emitir». En entorno `PRUEBA` un paquete real exige `--confirmo-datos-reales`, que `publicar` no
pasa: para datos reales use `PRODUCCION` (sección 12). En `PRODUCCION` no se publican FIXTURE.

**Anote en la oficina, en cada publicación,** lo que permite reponerla después: `publicar` muestra archivo, versión
y UUID; el UUID es el nombre de la carpeta en `/srv/sofosviewer/paquetes`. Guarde junto a la copia preparada ese
UUID y el SHA-256 de su manifiesto (`sha256sum <paquete>/paquete.json`), o guarde la copia en una carpeta con el
nombre del UUID.

**Probar todo** con un FIXTURE antes de seguir: emitir a un revisor, abrir, quitarle el acceso (la petición
siguiente debe fallar), respaldar y restaurar (sección 12, ensayo).

## 11. Segunda foto y comparación

Con las mismas direcciones de la primera foto, desde `~/sofos-instalador/deploy/sofosviewer/instalacion`:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo sh ../../aislamiento.sh --sofosviewer foto <url> <url> | sudo tee /root/sofosviewer-antes/despues >/dev/null
sudo sh ../../aislamiento.sh comparar /root/sofosviewer-antes/foto /root/sofosviewer-antes/despues
```

Si dice `ABORTAR`, revise cada línea (un puerto efímero puede cambiar solo). Si AeroControl u otra aplicación cambió
por causa nuestra, se deshace (sección 15).

## 12. Respaldo, avisos y restauración

Plazo de `pg_dump` y `pg_restore`: opcional, con `JEJ_RESPALDO_PLAZO_S` (segundos) en el archivo de entorno; sin valor
por defecto y, sin él, no hay plazo.

Diario, 14 copias en `/srv/sofosviewer/respaldos`: base (cuentas, segundos factores, proyectos, emisiones,
auditoría, miniaturas) y almacén, con SHA-256.

**El respaldo NO incluye:**
- **los paquetes de Archivos 3D** (`/srv/sofosviewer/paquetes`): la única otra copia es la de la oficina, así que
  **conserve cada paquete publicado** y su UUID (sección 10). Sin ella, lo publicado no se recupera;
- `/etc/sofosviewer.env` (claves);
- las cargas (`cargas/`): conserve sus archivos originales; la copia de la sección 16 cubre los ya publicados.

**Copia fuera del servidor: POR DEFINIR** (herramienta, destino y cifrado). Mientras no exista, un daño del disco
pierde la base y sus respaldos a la vez. Trate cada respaldo como un secreto.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
M=/opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage
sudo systemctl start sofosviewer-respaldo && sudo journalctl -u sofosviewer-respaldo -n 5
sudo $M restaurar /srv/sofosviewer/respaldos/<respaldo> --solo-comprobar
```

**Avisos.** Si falla el respaldo, la comprobación de paquetes o el control de espacio, `sofosviewer-aviso@` deja
una línea de error en el registro y la unidad queda en `systemctl --failed`. **No se envía nada a nadie** (el canal
está POR DEFINIR): revíselo al menos una vez por semana.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
systemctl --failed
sudo journalctl -p err -u 'sofosviewer-*' --since -7d
systemctl list-timers 'sofosviewer-*'                     # fecha de la última y la próxima corrida
```

`visor verificar` marca **DAÑADO** el paquete cuya copia falta o no coincide, y esa marca no se quita: hay que
retirar la versión o publicar una nueva. Por eso, **antes de mover o reponer carpetas, detenga
`sofosviewer-verificar.timer`**. Si corre durante una publicación puede informar una carpeta parcial: repita.

**Ensayo**, sin tocar lo que está en uso. `<puerto>` es el de nuestro clúster (fila `sofosviewer` de
`pg_lsclusters`). Restaurar solo escribe sobre una base sin tablas y un almacén vacío.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo -u postgres createdb -p <puerto> --owner sofosviewer sofosviewer_ensayo
sudo install -d -o sofosviewer -g sofosviewer -m 750 /srv/sofosviewer/ensayo /srv/sofosviewer/ensayo/almacen
sudo install -o root -g root -m 600 /etc/sofosviewer.env /etc/sofosviewer-ensayo.env
sudo sed -i -e 's#^JEJ_DB_NAME=.*#JEJ_DB_NAME=sofosviewer_ensayo#' \
    -e 's#^JEJ_ALMACEN_DIR=.*#JEJ_ALMACEN_DIR=/srv/sofosviewer/ensayo/almacen#' /etc/sofosviewer-ensayo.env
sudo grep -E '^JEJ_(DB_NAME|DB_PORT|ALMACEN_DIR)=' /etc/sofosviewer-ensayo.env   # revise antes de seguir
sudo SOFOSVIEWER_ENV=/etc/sofosviewer-ensayo.env $M restaurar /srv/sofosviewer/respaldos/<respaldo>
```

Ante `INTEGRIDAD_ROTA` no use esa copia: pruebe la anterior. Al terminar, borre **solo lo del ensayo**:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo -u postgres dropdb -p <puerto> sofosviewer_ensayo
sudo rm -rf /srv/sofosviewer/ensayo
sudo rm /etc/sofosviewer-ensayo.env
```

**Real (recuperar un desastre).** La base y la carpeta actuales se renombran, no se borran. En un servidor nuevo,
haga antes las secciones 2 a 5 (sin `migrate`), omita el renombrado y siga con la 8 al terminar.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo systemctl stop sofosviewer-web sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo -u postgres psql -p <puerto> -d postgres -c 'ALTER DATABASE sofosviewer RENAME TO sofosviewer_anterior'
sudo -u postgres createdb -p <puerto> --owner sofosviewer sofosviewer
sudo mv /srv/sofosviewer/almacen /srv/sofosviewer/almacen.anterior
sudo install -d -o sofosviewer -g sofosviewer -m 750 /srv/sofosviewer/almacen
sudo $M restaurar /srv/sofosviewer/respaldos/<respaldo>
```

Luego reponga los paquetes. La base restaurada dice qué carpeta corresponde a cada uno (UUID, SHA-256 de
`paquete.json`, identificador declarado al preparar, nombre y versión):

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo $M shell -c "from visor.models import PaqueteVisor as P; [print(p.uuid, p.manifiesto_sha256, p.manifiesto['id'], p.archivo.nombre, p.version) for p in P.objects.exclude(estado=P.RETIRADO)]"
```

Envíe cada paquete que falte desde la oficina con `enviar.ps1` y déjelo **con el nombre de su UUID**
(`publicaciones.tsv`, si se conservó, dice qué envío corresponde a cada UUID):

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo cp -r /srv/sofosviewer/recepcion/<n> /srv/sofosviewer/paquetes/<uuid>
sudo chown -R sofosviewer:sofosviewer /srv/sofosviewer/paquetes/<uuid>
```

Con **todos** repuestos:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo $M visor verificar
sudo systemctl start sofosviewer-web sofosviewer-respaldo.timer sofosviewer-verificar.timer
```

### De FIXTURE a datos reales

`PRODUCCION` rechaza paquetes FIXTURE, y los datos de prueba no se mezclan con los reales: **se parte con base y
carpetas nuevas**. Lo de prueba se aparta, no se borra. Requiere la autorización para cargar datos reales. **No cambie `PRUEBA` a `PRODUCCION` sobre la base de ensayo.**

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo systemctl stop sofosviewer-web sofosviewer-nginx sofosviewer-respaldo.timer sofosviewer-verificar.timer
sudo systemctl stop sofosviewer-cola sofosviewer-conversion
sudo -u postgres psql -p <puerto> -d postgres -c 'ALTER DATABASE sofosviewer RENAME TO sofosviewer_fixture'
sudo -u postgres createdb -p <puerto> --owner sofosviewer sofosviewer
# apartado/ es de root 700: los servicios no lo leen (los respaldos llevan claves)
sudo install -d -m 700 /srv/sofosviewer/apartado/fixture
for c in almacen paquetes respaldos cargas conversion; do sudo mv /srv/sofosviewer/$c /srv/sofosviewer/apartado/fixture/$c; done
sudo install -d -o sofosviewer -g sofosviewer -m 750 /srv/sofosviewer/{almacen,paquetes}
sudo install -d -o sofosviewer -g sofosviewer -m 700 /srv/sofosviewer/respaldos
cp /etc/sofosviewer-instalacion.env ~/instalacion.actual.env
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar carpetas ~/instalacion.actual.env   # recrea cargas/
sudoedit /etc/sofosviewer.env                             # JEJ_ENTORNO=PRODUCCION y fuente citada de IFC
sudo $M migrate
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/instalar encender
```

Después repita la sección 7 (cuentas nuevas; los proyectos se crean en la página). La copia de originales de
la sección 16 se hace sobre la instalación real.

## 13. Actualizar y revertir

`actualizar <tar> <sha256>` compila la versión nueva aparte (la que está en uso sigue sirviendo), comprueba los
ajustes, detiene la web, la cola y el conversor, respalda (con la web detenida no se pierden escrituras; si el respaldo falla, la vuelve a
encender y no actualiza), cambia el enlace, migra, copia estáticos, reinstala las unidades y comprueba `/health/`.
Ejecútelo desde la versión nueva extraída o desde la instalada:

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/actualizar ~/sofosviewer-<commit>.tar.gz <sha256>
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/revertir <commit anterior>
```

`revertir` solo vuelve si las dos versiones tienen las **mismas migraciones** (del programa y de sus dependencias). Si difieren, restaure el respaldo hecho
antes de actualizar (sección 12) y luego cambie de versión. Cada versión compilada queda en
`/opt/sofosviewer-versiones/`; ocupan disco del sistema (borrarlas es decisión suya).

## 14. Si algo falla

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
systemctl status 'sofosviewer-*'; systemctl --failed
sudo journalctl -u sofosviewer-web --since -1h
sudo journalctl -u sofosviewer-cola -u sofosviewer-conversion --since -1h
sudo tail /var/log/sofosviewer-nginx/acceso.log /var/log/sofosviewer-nginx/error.log
df -h /srv/sofosviewer
findmnt /srv/sofosviewer                                  # con DATOS=disco debe mostrar el disco
```

`SOFOS Viewer no arranca: …` (código 78) significa que el archivo de variables no es el propio o que falta la marca
del disco de datos: corríjalo, no cree la marca a mano si el disco no está montado. Las cuentas se restablecen como en
`DESPLIEGUE.md` §14, usando `sofosviewer-manage`.

## 15. Marcha atrás (quitar SOFOS Viewer sin tocar nada más)

Haga antes un respaldo y sáquelo de la máquina.

SERVIDOR (`<cuenta>@<servidor>:~$`):

```bash
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/desinstalar
```

Pide escribir `QUITAR SOFOSVIEWER`. Quita el 8443, las unidades, el slice, logrotate, la configuración de nginx y el acceso SSH de la copia.
**Conserva** la base, `/srv/sofosviewer`, los archivos de variables, `fstab`, las versiones y el VHDX.

**Borrado de datos: irreversible, paso aparte, a mano y solo con confirmación expresa del dueño.** Ningún guion lo
hace. Nombre siempre el clúster `sofosviewer`; el del sistema no se toca. Termine con la foto y la comparación: todo lo
anterior debe seguir ahí.

## 16. Copia de originales a la oficina (capítulo posterior)

Se activa **después** de instalar y probar. Hasta entonces los originales quedan en el servidor y cuentan en la cuota.
Nada de esto se ha probado en equipos reales (NV).

**Aviso de `AllowUsers` o `AllowGroups` del `preflight`.** No bloquea instalar; bloquea activar la copia. Antes de
seguir, quien administra `sshd` del servidor decide si agrega `sofosviewer-copia`. Esta guía no modifica ni reinicia
`sshd`.

1. ANFITRIÓN (`PS C:\Users\<usuario>>`): mire el espacio libre de C: y de la unidad de cada disco virtual, y
   conecte el disco de originales.

```powershell
.\1-mirar.ps1 -VM <vm>
```

2. ANFITRIÓN (`PS C:\Users\<usuario>>`, como administrador): copie `copia.config.ejemplo.json` a
   `copia.config.json`, complete `servidor` y `hora` (sin claves) y prepare.

```powershell
.\3-preparar-copia.ps1 -Config .\copia.config.json -WhatIf
.\3-preparar-copia.ps1 -Config .\copia.config.json
```

   La tarea corre con la cuenta local de la copia. El permiso «Iniciar sesión como proceso por lotes» normalmente lo
   concede Windows al registrar la tarea, pero una directiva puede impedirlo. NV: no se ha comprobado en un equipo real.

3. SERVIDOR (`<cuenta>@<servidor>:~$`): lleve **solo la clave pública** (`id_ed25519.pub`) y autorícela. Repetirlo con
   otra clave revoca la anterior.

```bash
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/autorizar-copia <archivo.pub>
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub      # huella para comparar en el anfitrión
```

4. ANFITRIÓN (`PS C:\Users\<usuario>>`): guarde la huella y compárela con la del paso 3 (las órdenes exactas las
   imprime `3-preparar-copia.ps1`). Compruebe además en el SERVIDOR que Tailscale SSH esté apagado; debe decir `false`.
   Con `true` podría atender la conexión saltándose la restricción de la clave: deténgase y consulte.

```bash
sudo tailscale debug prefs | grep RunSSH
```

   En cada corrida, antes de listar, la copia pide `id` y el servidor debe negarlo. Si no lo niega, termina con
   `CLAVE_SIN_RESTRICCION` sin listar, leer ni confirmar: desactive la tarea y consulte.

5. Pruebe **con la tarea**, no a mano: `ssh` rechaza la clave si la usa otra cuenta. La primera corrida copia **todo**
   lo pendiente, y el servidor borra los originales que queden verificados: hágala cuando el único original en espera
   sea uno de prueba ya publicado. En el ANFITRIÓN, active, lance y revise; al terminar, `LastTaskResult` 0 (267009: en
   curso):

```powershell
Enable-ScheduledTask -TaskName 'SOFOS copia de originales'
Start-ScheduledTask -TaskName 'SOFOS copia de originales'
Get-ScheduledTaskInfo -TaskName 'SOFOS copia de originales'
```

   La copia debe aparecer en `D:\SOFOS\Proyectos\<código>\` y la página debe mostrar «Original guardado en la
   oficina». Si falla, desactive la tarea:

```powershell
Disable-ScheduledTask -TaskName 'SOFOS copia de originales'
```

**Operación** (ANFITRIÓN):
- Última corrida: `Get-ScheduledTaskInfo -TaskName 'SOFOS copia de originales'` y `D:\SOFOS\registro_copias.csv`.
  La página muestra al administrador general la última conexión y los originales en espera.
- Cambiar de disco: el nuevo necesita la marca `.sofos-originales` (la crea `3-preparar-copia.ps1`); sin ella no se
  escribe. Verifique lo copiado con `4-copiar-originales.ps1 -Config <config> -Verificar`.
- Recuperar un original: está en `D:\SOFOS\Proyectos\<código>\Nubes` o `Modelos`; se sube de nuevo como versión nueva.

Revocar la clave (SERVIDOR): `sudo rm /var/lib/sofosviewer-copia/.ssh/authorized_keys`.

No hay segunda copia del disco de originales decidida: si falla, solo quedan los que conserve cada persona.
