#!/bin/sh
# Comprobaciones de aislamiento (encargo 36): la plataforma no debe afectar a nada de lo que ya corre en el servidor.
# SOLO LECTURA: no crea, cambia, detiene ni reinicia nada; escribe solo en su salida.
#   aislamiento.sh choques <puerto_postgres> <reserva_GB>   aborta (1) si algo nuestro ya está ocupado o falta disco
#   aislamiento.sh foto [URL ...]                           puertos, servicios, publicaciones y respuestas HTTP
#   aislamiento.sh comparar <antes> <despues>               aborta (1) si algo de <antes> ya no está
# Las fotos traen nombres del servidor: guárdelas fuera del repositorio.
set -eu
export LC_ALL=C

PUERTOS="8010 8011 8443"
UNIDADES="plataforma-web.service plataforma-worker.service plataforma-nginx.service plataforma-respaldo.service plataforma-respaldo.timer"
RUTAS="/opt/plataforma /srv/plataforma /etc/plataforma.env /etc/plataforma-ensayo.env /etc/plataforma-nginx.conf /etc/logrotate.d/plataforma /var/log/plataforma-nginx /var/cache/plataforma-nginx"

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
    [ $# -eq 2 ] || { echo "Uso: aislamiento.sh choques <puerto_postgres> <reserva_GB>" >&2; exit 2; }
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

    if getent passwd plataforma >/dev/null; then choque "ya existe el usuario plataforma"; fi
    if getent group plataforma >/dev/null; then choque "ya existe el grupo plataforma"; fi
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
    if printf '%s\n' "$clusteres" | awk '{print $2}' | grep -qx plataforma; then
        choque "ya existe un clúster PostgreSQL llamado plataforma"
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

[ $# -ge 1 ] || { echo "Uso: aislamiento.sh choques|foto|comparar ..." >&2; exit 2; }
accion=$1
shift
case "$accion" in
    choques | foto | comparar) "$accion" "$@" ;;
    *) echo "Acción desconocida: $accion" >&2; exit 2 ;;
esac
