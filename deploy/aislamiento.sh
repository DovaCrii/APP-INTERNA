#!/bin/sh
# Comprobaciones de aislamiento (encargo 36): lo nuestro no debe afectar a nada de lo que ya corre en el servidor.
# SOLO LECTURA: no crea, cambia, detiene ni reinicia nada; escribe solo en su salida.
#   aislamiento.sh choques <puerto_postgres> <reserva_GB>   aborta (1) si algo nuestro ya está ocupado o falta disco
#   aislamiento.sh foto [URL ...]                           puertos, servicios, publicaciones y respuestas HTTP
#   aislamiento.sh comparar <antes> <despues>               aborta (1) si algo de <antes> ya no está
# Con `--sofosviewer` como primer argumento revisa SOFOS Viewer (ADR 0054); sin él, la plataforma.
# Las fotos traen nombres del servidor: guárdelas fuera del repositorio.
set -eu
export LC_ALL=C

APP=plataforma
PUERTOS="8010 8011 8443"
if [ "${1:-}" = "--sofosviewer" ]; then
    APP=sofosviewer
    PUERTOS="8020 8021 8443"
    shift
fi
UNIDADES="$APP-web.service $APP-nginx.service $APP-respaldo.service $APP-respaldo.timer"
if [ "$APP" = plataforma ]; then
    UNIDADES="$UNIDADES $APP-worker.service"
else
    UNIDADES="$UNIDADES $APP-verificar.service $APP-verificar.timer $APP-disco.service $APP-disco.timer $APP-aviso@.service $APP.slice"
    UNIDADES="$UNIDADES $APP-cola.service $APP-conversion.service"
fi
RUTAS="/opt/$APP /srv/$APP /etc/$APP.env /etc/$APP-ensayo.env /etc/$APP-nginx.conf /etc/logrotate.d/$APP /var/log/$APP-nginx /var/cache/$APP-nginx"
CUENTAS="$APP"
# versiones por enlace y parámetros de instalación (encargo 63); cuentas de la carga web (encargo 66)
if [ "$APP" = sofosviewer ]; then
    RUTAS="$RUTAS /opt/$APP-versiones /etc/$APP-instalacion.env /var/lib/$APP-copia"
    CUENTAS="$APP $APP-conv $APP-copia"
fi

exigir() {
    for programa in "$@"; do
        command -v "$programa" >/dev/null 2>&1 || { echo "Falta «$programa»: no se puede comprobar" >&2; exit 2; }
    done
}

entero() {
    case "$1" in '' | *[!0-9]*) echo "No es un número entero: «$1»" >&2; exit 2 ;; esac
}

hay_choque=0
choque() {
    echo "CHOQUE: $*"
    hay_choque=1
}

choques() {
    [ $# -eq 2 ] || { echo "Uso: aislamiento.sh [--sofosviewer] choques <puerto_postgres> <reserva_GB>" >&2; exit 2; }
    entero "$1"
    entero "$2"
    exigir ss systemctl tailscale getent pg_lsclusters df awk

    # cada lectura que falle detiene el guion (`set -e`): sin dato no se declara «sin choques»
    escuchas=$(ss -ltnH)
    ocupados=$(printf '%s\n' "$escuchas" | awk '{print $4}' | sed 's/.*://')
    for puerto in $PUERTOS "$1"; do
        if printf '%s\n' "$ocupados" | grep -qx "$puerto"; then choque "puerto $puerto en uso"; fi
    done
    publicaciones=$(tailscale serve status)
    if printf '%s\n' "$publicaciones" | grep -q ':8443'; then choque "Tailscale ya publica en 8443"; fi

    for cuenta in $CUENTAS; do
        if getent passwd "$cuenta" >/dev/null; then choque "ya existe el usuario $cuenta"; fi
        if getent group "$cuenta" >/dev/null; then choque "ya existe el grupo $cuenta"; fi
    done
    for unidad in $UNIDADES; do
        if systemctl cat "$unidad" >/dev/null 2>&1; then choque "ya existe la unidad $unidad"; fi
    done
    for ruta in $RUTAS; do
        if [ -e "$ruta" ]; then choque "ya existe $ruta"; fi
    done
    clusteres=$(pg_lsclusters -h)
    # un clúster detenido no aparece en `ss`, pero su puerto ya está asignado
    asignados=$(printf '%s\n' "$clusteres" | awk '{print $3}')
    for puerto in $PUERTOS "$1"; do
        if printf '%s\n' "$asignados" | grep -qx "$puerto"; then choque "puerto $puerto asignado a un clúster PostgreSQL"; fi
    done
    if printf '%s\n' "$clusteres" | awk '{print $2}' | grep -qx "$APP"; then
        choque "ya existe un clúster PostgreSQL llamado $APP"
    fi

    # en /var quedan el clúster de base y los registros
    for punto in /opt /srv /var; do
        uso=$(df -Pk "$punto")
        libre=$(printf '%s\n' "$uso" | awk 'NR==2 {print int($4 / 1048576)}')
        entero "$libre"
        if [ "$libre" -lt "$2" ]; then choque "en $punto quedan $libre GB; la reserva pedida es $2 GB"; fi
    done

    if [ "$hay_choque" -ne 0 ]; then
        echo "ABORTAR: resuelva los choques antes de instalar."
        exit 1
    fi
    echo "Sin choques."
}

foto() {
    exigir ss systemctl tailscale curl awk sort
    escuchas=$(ss -ltnH)
    servicios=$(systemctl list-units --type=service --state=running --no-legend --plain)
    publicaciones=$(tailscale serve status)
    {
        printf '%s\n' "$escuchas" | awk 'NF {print "puerto " $4}' | sort -u
        printf '%s\n' "$servicios" | awk 'NF {print "servicio " $1}'
        printf '%s\n' "$publicaciones" | awk 'NF {print "publicacion " $0}'
        for url in "$@"; do
            codigo=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$url" || true)
            echo "respuesta $url $codigo"
        done
    } | sort
}

comparar() {
    [ $# -eq 2 ] || { echo "Uso: aislamiento.sh comparar <antes> <despues>" >&2; exit 2; }
    exigir comm
    [ -s "$1" ] && [ -s "$2" ] || { echo "Falta una de las dos fotos o está vacía" >&2; exit 2; }
    faltan=$(comm -23 "$1" "$2")
    if [ -n "$faltan" ]; then
        echo "ABORTAR: esto estaba antes y ya no está (o cambió):"
        printf '%s\n' "$faltan"
        exit 1
    fi
    echo "Todo lo anterior sigue igual. Agregado:"
    comm -13 "$1" "$2"
}

[ $# -ge 1 ] || { echo "Uso: aislamiento.sh [--sofosviewer] choques|foto|comparar ..." >&2; exit 2; }
accion=$1
shift
case "$accion" in
    choques | foto | comparar) "$accion" "$@" ;;
    *) echo "Acción desconocida: $accion" >&2; exit 2 ;;
esac
