# Instalar SOFOS Viewer: pasos en orden

Hay tres máquinas. **OFICINA** es su PC con el repositorio. **ANFITRIÓN** es el Windows con Hyper-V. **SERVIDOR** es la
máquina virtual Ubuntu (entra por SSH con su cuenta). Nada de esto se ha probado en el servidor.

Reemplace lo que está entre `< >`. Si un paso termina con error, deténgase y lea el mensaje: no lo repita a ciegas.
El detalle está en `DESPLIEGUE_VIEWER.md`.

## A. Preparar el envío

**1. OFICINA** (PowerShell, raíz del repositorio, sin cambios sin guardar)

```powershell
.\deploy\sofosviewer\oficina\empaquetar.ps1 -Commit <commit aprobado> -Destino D:\<carpeta>
scp D:\<carpeta>\sofosviewer-<commit>.tar.gz <cuenta>@<servidor>:
```

Anote el SHA-256 que imprime.

**2. SERVIDOR**

```bash
mkdir ~/sofos-instalador
tar -xzf ~/sofosviewer-<commit>.tar.gz -C ~/sofos-instalador
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
cp instalacion.env.ejemplo ~/instalacion.env
nano ~/instalacion.env          # complete todos los valores; DATOS=sistema o DATOS=disco
```

**3. SERVIDOR**: instalar `pixi` en su cuenta (no está instalado). Descarga un programa de internet: revise el guion
antes de ejecutarlo.

```bash
curl -fsSL -o ~/pixi-install.sh https://pixi.sh/install.sh
less ~/pixi-install.sh
PIXI_NO_PATH_UPDATE=1 sh ~/pixi-install.sh
~/.pixi/bin/pixi --version      # ponga esta ruta completa en PIXI= de instalacion.env
```

**4. SERVIDOR**: revisión que no cambia nada. Debe terminar en `APTO`.

```bash
sudo sh preflight ~/instalacion.env
sudo install -d -m 700 /root/sofosviewer-antes
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/foto >/dev/null
```

## B. Disco nuevo (solo con `DATOS=disco`; con `DATOS=sistema` salte a C)

**5. SERVIDOR**: foto de los discos ANTES de crear el nuevo.

```bash
sudo sh preparar-disco foto
```

**6. ANFITRIÓN** (PowerShell como administrador; copie antes la carpeta `deploy\sofosviewer\anfitrion`)

```powershell
.\1-mirar.ps1 -VM <vm>
.\2-crear-disco.ps1 -VM <vm> -Ruta D:\<carpeta>\sofosviewer.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n> -WhatIf
.\2-crear-disco.ps1 -VM <vm> -Ruta D:\<carpeta>\sofosviewer.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n>
```

Anote los `--bytes` y `--lun` que imprime.

**7. SERVIDOR**: identifique el disco nuevo y formatéelo. **Borra ese disco.**

```bash
lsblk -o NAME,SIZE,TYPE,HCTL,FSTYPE,MOUNTPOINT
sudo sh preparar-disco formatear /dev/sdX --bytes <n> --lun <n>
```

## C. Instalar

**8. SERVIDOR** (en `~/sofos-instalador/deploy/sofosviewer/instalacion`)

```bash
sudo sh instalar carpetas ~/instalacion.env
sudo sh instalar programa ~/sofosviewer-<commit>.tar.gz <sha256>     # compila; tarda
sudo sh instalar base                                                # escriba la clave de la base
sudo sh instalar ajustes                                             # crea el archivo y se detiene
```

**9. SERVIDOR**: complete las claves y decisiones, y siga.

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(50))'        # clave de Django
sudoedit /etc/sofosviewer.env
sudo sh instalar ajustes
sudo sh instalar encender
```

En el archivo complete `JEJ_SECRET_KEY`, `JEJ_DB_PASSWORD`, los tres `JEJ_HSTS_*` (segundos: 1 o más) y
`JEJ_REGISTRO_DOMINIO` (el dominio real del correo de la oficina, sin @; obligatorio con el registro libre en `1`, y
solo se escribe en ese archivo del servidor, nunca en el repositorio). Guarde las dos claves fuera del servidor.

El segundo factor queda apagado (`JEJ_SEGUNDO_FACTOR=0`, decisión del dueño); para activarlo después, ver la sección
6 de `DESPLIEGUE_VIEWER.md`.

**10. SERVIDOR**: primer proyecto y Administrador.

```bash
M=/opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage
sudo $M proyecto crear <CODIGO> --nombre "<nombre>" --unidad <METRO|MILIMETRO|PIE_INTERNACIONAL|PIE_TOPOGRAFICO_EEUU> --fuente-unidad "<de dónde sale>"
sudo $M cuenta crear <usuario> --tipo INTERNO                        # muestra la clave temporal una sola vez
sudo $M membresia asignar <usuario> <CODIGO> ADMIN
sudo $M visor carpeta --proyecto <CODIGO> --ruta <carpeta> --usuario <usuario>
```

**11. SERVIDOR**: abrirlo **solo en la red privada**. Nunca lo abra a internet.

```bash
sudo tailscale serve status                                          # anote lo que ya hay
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8020
sudo tailscale serve status                                          # el 8443 NO debe decir que es público
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/despues >/dev/null
sudo sh ../../aislamiento.sh comparar /root/sofosviewer-antes/foto /root/sofosviewer-antes/despues
```

## D. Publicar un archivo

**12. OFICINA**

```powershell
.\deploy\sofosviewer\oficina\enviar.ps1 -Paquete D:\<paquetes>\<n> -Servidor <cuenta>@<servidor> -Fuente D:\<original>
```

**13. SERVIDOR** (quite `--guardar-fuente` si no envió el original)

```bash
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/publicar <n> --proyecto <CODIGO> --carpeta <carpeta> \
    --nombre "<nombre>" --usuario <usuario> --guardar-fuente
```

Queda «Por emitir»: se emite desde la página.

## Después

- Actualizar: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/actualizar <tar> <sha256>`
- Volver atrás: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/revertir <commit>`
- Quitar sin borrar datos: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/desinstalar`
- Pasar del disco del sistema al disco nuevo: `DESPLIEGUE_VIEWER.md`, sección 9.
