# Instalar SOFOS Viewer: pasos en orden

Hay tres máquinas. **OFICINA** es su PC con el repositorio. **ANFITRIÓN** es el Windows con Hyper-V. **SERVIDOR** es la
máquina virtual Ubuntu (entra por SSH con su cuenta). Nada de esto se ha probado en el servidor.

Reemplace lo que está entre `< >`. Si un paso termina con error, deténgase y lea el mensaje: no lo repita a ciegas.
El detalle está en `DESPLIEGUE_VIEWER.md`.

Cada paso dice en qué equipo y con qué indicador se escribe. Mire el indicador antes de pegar una orden:

| Equipo | Indicador |
|---|---|
| OFICINA (PowerShell en su PC) | `PS <carpeta del repositorio>>` |
| ANFITRIÓN (PowerShell como administrador) | `PS C:\Users\<usuario>>` |
| SERVIDOR (por SSH) | `<cuenta>@<servidor>:~$` |

**La primera instalación va con la conversión de nubes encendida** (`JEJ_CONVERSION_NUBES=1`, paso 9): además de
IFC y octree preparado se suben nubes LAS, LAZ y E57 y el servidor las convierte (probado en ensayo con datos
sintéticos). El máximo es **200 millones de puntos por nube**; por sobre eso, suba el octree preparado. Si un LAS o
LAZ trae sistema de coordenadas en otra unidad que la del proyecto, la carga falla y dice el motivo.

**No verificado (NV):** los 200 millones se probaron solo con el conversor, no dentro de la instalación. **Vigile la
primera nube grande** (memoria, disco y tiempo) y compruebe que la web sigue respondiendo.

## A. Preparar el envío

**1. OFICINA** (`PS <carpeta del repositorio>>`; raíz del repositorio, sin cambios sin guardar)

```powershell
.\deploy\sofosviewer\oficina\empaquetar.ps1 -Commit <commit aprobado> -Destino D:\<carpeta>
scp D:\<carpeta>\sofosviewer-<commit>.tar.gz <cuenta>@<servidor>:
```

Anote el SHA-256 que imprime.

**2. SERVIDOR** (`<cuenta>@<servidor>:~$`)

```bash
mkdir ~/sofos-instalador
tar -xzf ~/sofosviewer-<commit>.tar.gz -C ~/sofos-instalador
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
cp instalacion.env.ejemplo ~/instalacion.env
nano ~/instalacion.env          # complete todos los valores; DATOS=sistema o DATOS=disco
```

**3. SERVIDOR** (`<cuenta>@<servidor>:~$`): instalar `pixi` en su cuenta (no está instalado). Descarga un programa de internet: revise el guion
antes de ejecutarlo.

```bash
curl -fsSL -o ~/pixi-install.sh https://pixi.sh/install.sh
less ~/pixi-install.sh
PIXI_NO_PATH_UPDATE=1 sh ~/pixi-install.sh
~/.pixi/bin/pixi --version      # ponga esta ruta completa en PIXI= de instalacion.env
```

**4. SERVIDOR** (`<cuenta>@<servidor>:~$`): revisión que no cambia nada. Debe terminar en `APTO`.

```bash
sudo sh preflight ~/instalacion.env
sudo install -d -m 700 /root/sofosviewer-antes
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/foto >/dev/null
```

## B. Disco nuevo (solo con `DATOS=disco`; con `DATOS=sistema` salte a C)

**5. SERVIDOR** (`<cuenta>@<servidor>:~$`): foto de los discos ANTES de crear el nuevo.

```bash
sudo sh preparar-disco foto
```

**6. ANFITRIÓN** (`PS C:\Users\<usuario>>`, PowerShell como administrador; copie antes la carpeta `deploy\sofosviewer\anfitrion`)

```powershell
.\1-mirar.ps1 -VM <vm>
.\2-crear-disco.ps1 -VM <vm> -Ruta D:\<carpeta>\sofosviewer.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n> -WhatIf
.\2-crear-disco.ps1 -VM <vm> -Ruta D:\<carpeta>\sofosviewer.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n>
```

Anote los `--bytes` y `--lun` que imprime.

**7. SERVIDOR** (`<cuenta>@<servidor>:~$`): identifique el disco nuevo y formatéelo. **Borra ese disco.**

```bash
lsblk -o NAME,SIZE,TYPE,HCTL,FSTYPE,MOUNTPOINT
sudo sh preparar-disco formatear /dev/sdX --bytes <n> --lun <n>
```

## C. Instalar

**8. SERVIDOR** (`<cuenta>@<servidor>:~$`, en `~/sofos-instalador/deploy/sofosviewer/instalacion`)

```bash
sudo sh instalar carpetas ~/instalacion.env
sudo sh instalar programa ~/sofosviewer-<commit>.tar.gz <sha256>     # compila; tarda
sudo sh instalar base                                                # escriba la clave de la base
sudo sh instalar ajustes                                             # crea el archivo y se detiene
```

**9. SERVIDOR** (`<cuenta>@<servidor>:~$`): complete las claves y decisiones, y siga.

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(50))'        # clave de Django
sudoedit /etc/sofosviewer.env
sudo sh instalar ajustes
sudo sh instalar encender
```

En el archivo complete `JEJ_SECRET_KEY`, `JEJ_DB_PASSWORD`, los tres `JEJ_HSTS_*` (segundos: 1 o más) y
`JEJ_REGISTRO_DOMINIO` (el dominio real del correo de la oficina, sin @; obligatorio con el registro libre en `1`, y
solo se escribe en ese archivo del servidor, nunca en el repositorio). Guarde las dos claves fuera del servidor.

Con la carga desde la página (`JEJ_CARGA_WEB=1`, ya escrito en el archivo) complete además las variables de abajo.
Los valores entre paréntesis son los decididos el 2026-12-31, como ejemplo y no como valor por defecto:

| Variable | Valor |
|---|---|
| `JEJ_CARGA_MAX_GB`, `JEJ_CARGA_CUOTA_PROYECTO_GB` | GB por archivo (15) y por proyecto (80) |
| `JEJ_CARGA_ABIERTAS_MAX`, `JEJ_CARGA_VENCE_H` | cargas abiertas por persona (2) y horas para que venza (72) |
| `JEJ_CONVERSION_NUBES`, `JEJ_CONVERSION_MAX_PUNTOS` | `1` (nubes LAS, LAZ y E57); máximo de puntos por nube (200000000) |
| `JEJ_IFC_TOLERANCIA_LINEAL_M`, `JEJ_IFC_TOLERANCIA_ANGULAR_RAD` | los de ADR 0048, «Teselas IFC» |
| `JEJ_IFC_FUENTE_TOLERANCIAS` | en `PRUEBA`, `FIXTURE` |
| `JEJ_IFC_ELEMENTOS_POR_BLOQUE` | entero mayor que 0; no hay valor decidido registrado: pregunte al dueño |

`JEJ_DISCO_RESERVA_GB` ya viene de `RESERVA_GB` (80).

**Si cambia después `/etc/sofosviewer.env` o un límite, repita `sudo sh instalar encender`**: reinicia los servicios
(una conversión en curso queda «Falló» y se reintenta desde la página). Los límites (`MEMORIA_MAX`, `CPU_MAX`,
`CONVERSION_*`) se cambian en `/etc/sofosviewer-instalacion.env`, no en `~/instalacion.env`.

**Si falla la compilación** (`instalar programa` o `actualizar`), la versión anterior sigue en uso. Mueva la carpeta
que quedó a medias (`sudo mv /opt/sofosviewer-versiones/<commit> /opt/sofosviewer-versiones/<commit>.fallida`) y
repita **una vez**; si vuelve a fallar, deténgase y guarde el mensaje.

El segundo factor queda apagado (`JEJ_SEGUNDO_FACTOR=0`, decisión del dueño); para activarlo después, ver la sección
6 de `DESPLIEGUE_VIEWER.md`.

**10. SERVIDOR** (`<cuenta>@<servidor>:~$`): crear la cuenta del administrador general.

```bash
M=/opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage
sudo $M cuenta crear <usuario> --tipo INTERNO                        # muestra la clave temporal una sola vez
sudo $M cuenta administrador <usuario>
```

El primer proyecto **se crea en la página** (pestaña «Cargar proyecto»), con su código, nombre y **unidad de las
nubes**; la unidad no se puede cambiar después sin retirar antes las nubes.

**11. SERVIDOR** (`<cuenta>@<servidor>:~$`): abrirlo **solo en la red privada**. Nunca lo abra a internet.

```bash
sudo tailscale serve status                                          # anote lo que ya hay
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8020
sudo tailscale serve status                                          # el 8443 NO debe decir que es público
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/despues >/dev/null
sudo sh ../../aislamiento.sh comparar /root/sofosviewer-antes/foto /root/sofosviewer-antes/despues
```

`comparar` debe terminar en «Todo lo anterior sigue igual». Algunos servicios de Ubuntu arrancan cuando alguien los
pide y después se apagan solos (`systemd-timedated`, que arranca el propio `preflight`, `packagekit` y `polkit`): si
lo que falta son **solo** esos, no es una falla. Si falta cualquier otra cosa, deténgase y avise.

## D. Publicar un archivo

Lo habitual es subirlo en la página («Cargar»). Los pasos 12 y 13 son la vía alternativa, para un paquete preparado
en la oficina.

**12. OFICINA** (`PS <carpeta del repositorio>>`)

```powershell
.\deploy\sofosviewer\oficina\enviar.ps1 -Paquete D:\<paquetes>\<n> -Servidor <cuenta>@<servidor> -Fuente D:\<original>
```

**13. SERVIDOR** (`<cuenta>@<servidor>:~$`; quite `--guardar-fuente` si no envió el original)

```bash
sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/publicar <n> --proyecto <CODIGO> --carpeta <carpeta> \
    --nombre "<nombre>" --usuario <usuario> --guardar-fuente
```

Queda «Por emitir»: se emite desde la página.

## Después

En el SERVIDOR (`<cuenta>@<servidor>:~$`):

- Actualizar: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/actualizar <tar> <sha256>`
- Volver atrás: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/revertir <commit>`
- Quitar sin borrar datos: `sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/desinstalar`
- Pasar del disco del sistema al disco nuevo: `DESPLIEGUE_VIEWER.md`, sección 9.
- Copia de originales a la oficina: **después** y aparte, `DESPLIEGUE_VIEWER.md`, sección 16.
- No cambie `PRUEBA` a `PRODUCCION` sobre la base de ensayo: `DESPLIEGUE_VIEWER.md`, sección 12.
