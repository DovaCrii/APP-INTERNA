# Instalar SOFOS Viewer: pasos en orden

Hay tres máquinas. **OFICINA** es su PC con el repositorio. **ANFITRIÓN** es el Windows con Hyper-V. **SERVIDOR** es la
máquina virtual Ubuntu (entra por SSH con su cuenta). La parte C se usó en el servidor el 2027-01-01 (datos en el disco
del sistema); la B (disco nuevo) y las correcciones posteriores a esa instalación no se han probado (NV).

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

**3. SERVIDOR** (`<cuenta>@<servidor>:~$`): instale `pixi` en su cuenta **antes del preflight**, que lo exige. Descarga y
ejecuta el instalador oficial, sin abrir visores ni tocar el `PATH`.

```bash
curl -fsSL https://pixi.sh/install.sh | PIXI_NO_PATH_UPDATE=1 sh
~/.pixi/bin/pixi --version
```

Ponga la ruta completa (`/home/<cuenta>/.pixi/bin/pixi`) en `PIXI=` de `~/instalacion.env`.

**4. SERVIDOR** (`<cuenta>@<servidor>:~$`): revisión que no cambia nada. Debe terminar en `APTO`. Después se saca la foto
de lo que ya existe.

```bash
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
sudo sh preflight ~/instalacion.env
sudo install -d -m 700 /root/sofosviewer-antes
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/foto >/dev/null
sudo wc -l /root/sofosviewer-antes/foto                              # debe dar bastante más de 0 líneas
```

**Compruebe siempre el `wc -l`.** Fuera de la carpeta `instalacion` la ruta `../../aislamiento.sh` no existe: el error
pasa por pantalla, `tee` deja el archivo vacío y la orden parece terminada. Con 0 líneas, repita desde el `cd`.

## B. Disco nuevo (solo con `DATOS=disco`; con `DATOS=sistema` salte a C)

**5. SERVIDOR** (`<cuenta>@<servidor>:~$`): foto de los discos ANTES de crear el nuevo.

```bash
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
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
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
lsblk -o NAME,SIZE,TYPE,HCTL,FSTYPE,MOUNTPOINT
sudo sh preparar-disco formatear /dev/sdX --bytes <n> --lun <n>
```

## C. Instalar

**8. SERVIDOR** (`<cuenta>@<servidor>:~$`)

```bash
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
sudo sh instalar carpetas ~/instalacion.env
sudo sh instalar programa ~/sofosviewer-<commit>.tar.gz <sha256>     # compila; tarda
sudo sh instalar base                                                # escriba la clave de la base
sudo sh instalar ajustes                                             # crea el archivo y se detiene
```

Para la clave de la base use **solo letras y números** (larga): se escribe a mano dos veces y otra en el archivo de
ajustes.

**9. SERVIDOR** (`<cuenta>@<servidor>:~$`): complete las claves y decisiones, y siga.

```bash
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
python3 -c 'import secrets; print(secrets.token_urlsafe(50))'        # clave de Django
sudoedit /etc/sofosviewer.env
sudo sh instalar ajustes
sudo sh instalar encender
```

En el archivo complete `JEJ_SECRET_KEY`, `JEJ_DB_PASSWORD`, los tres `JEJ_HSTS_*` (**los mismos valores que ya envía el
nombre del servidor**, los muestra el `preflight`; nunca menores, porque valen para todas sus aplicaciones) y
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
| `JEJ_IFC_ELEMENTOS_POR_BLOQUE` | entero mayor que 0; instalado con 500, **valor de prueba sin medir** |

`JEJ_DISCO_RESERVA_GB` ya viene de `RESERVA_GB` (80).

**Alternativa sin editor (NV en esta forma).** En vez de `sudoedit`, pegue el bloque siguiente reemplazando cada `<...>`
con los valores de la tabla. Genera en el servidor la clave de Django (si está vacía) y **una clave nueva de la base**,
la cambia en PostgreSQL y la deja solo en `/etc/sofosviewer.env`, sin mostrarlas; cópielas desde ese archivo para
guardarlas fuera del servidor. Cada repetición cambia la clave de la base: siga con `instalar ajustes` y `encender`.

```bash
sudo python3 - \
  JEJ_HSTS_SECONDS=<n> JEJ_HSTS_INCLUDE_SUBDOMAINS=<0|1> JEJ_HSTS_PRELOAD=<0|1> \
  JEJ_REGISTRO_DOMINIO=<dominio> \
  JEJ_CARGA_MAX_GB=<n> JEJ_CARGA_CUOTA_PROYECTO_GB=<n> JEJ_CARGA_ABIERTAS_MAX=<n> JEJ_CARGA_VENCE_H=<n> \
  JEJ_CONVERSION_MAX_PUNTOS=<n> \
  JEJ_IFC_TOLERANCIA_LINEAL_M=<m> JEJ_IFC_TOLERANCIA_ANGULAR_RAD=<rad> JEJ_IFC_FUENTE_TOLERANCIAS=<fuente> \
  JEJ_IFC_ELEMENTOS_POR_BLOQUE=<n> <<'PY'
import re, secrets, subprocess, sys
ruta = "/etc/sofosviewer.env"
texto = open(ruta, encoding="utf-8").read()

def leer(clave):
    m = re.search(r"(?m)^%s=(.*)$" % clave, texto)
    if not m:
        sys.exit("Falta la línea " + clave + ". No se guardó nada.")
    return m.group(1)

def poner(clave, valor):
    global texto
    leer(clave)
    texto = re.sub(r"(?m)^%s=.*$" % clave, lambda m: clave + "=" + valor, texto)

for par in sys.argv[1:]:
    clave, _, valor = par.partition("=")
    if not valor or "<" in valor:
        sys.exit("Falta el valor de " + clave + ". No se guardó nada.")
    poner(clave, valor)
if not leer("JEJ_SECRET_KEY"):
    poner("JEJ_SECRET_KEY", secrets.token_urlsafe(50))
nueva = secrets.token_hex(24)
poner("JEJ_DB_PASSWORD", nueva)
subprocess.run(["sudo", "-u", "postgres", "psql", "-p", leer("JEJ_DB_PORT"), "-q", "-v", "ON_ERROR_STOP=1"],
               input="ALTER ROLE sofosviewer PASSWORD '%s';\n" % nueva, text=True, check=True)
open(ruta, "w", encoding="utf-8", newline="\n").write(texto)
print("AJUSTES GUARDADOS")
PY
```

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

Para entrar a la página, el usuario es el **nombre de cuenta** (`<usuario>`), no el correo.

El primer proyecto **se crea en la página** (pestaña «Cargar proyecto»), con su código, nombre y **unidad de las
nubes**; la unidad no se puede cambiar después sin retirar antes las nubes.

**11. SERVIDOR** (`<cuenta>@<servidor>:~$`): abrirlo **solo en la red privada**. Nunca lo abra a internet.

```bash
cd ~/sofos-instalador/deploy/sofosviewer/instalacion
sudo tailscale serve status                                          # anote lo que ya hay
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8020
sudo tailscale serve status                                          # el 8443 NO debe decir que es público
sudo sh ../../aislamiento.sh --sofosviewer foto <url que ya existe> | sudo tee /root/sofosviewer-antes/despues >/dev/null
sudo wc -l /root/sofosviewer-antes/foto /root/sofosviewer-antes/despues   # ninguno con 0 líneas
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
