#!/usr/bin/env bash
# Reproduce las mediciones del spike E42 T0 (Git Bash). Requiere:
#   GEO=<entorno pixi geo ya instalado>  VENV_PY=<python de un venv desechable con pye57==0.6.0>
#   CONVERTIDOR=<PotreeConverter.exe 2.1.5 fuera del repo>
set -euo pipefail
cd "$(dirname "$0")"
: "${GEO:?}" "${VENV_PY:?}" "${CONVERTIDOR:?}"
export PATH="$GEO/Library/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
geo() { "$GEO/python.exe" -B "$@"; }
rm -rf files
"$VENV_PY" -I e57_poses.py crear files
"$VENV_PY" -I e57_poses.py leer files/dos_estaciones.e57 files/e57.npz
for escala in 0.001 '2^-17'; do
  s=""; [ "$escala" = 0.001 ] || s="_b17"
  for n in 2000000 20000000; do geo generar.py sintetica "$n" files "$escala"; done
  geo generar.py desde-npz files/e57.npz files "$escala"
  for nube in "nube_2000000$s" "nube_20000000$s" "e57$s"; do
    echo "== $nube"
    python -I medir.py "$CONVERTIDOR" "files/$nube.laz" -o "files/potree/$nube" --attributes rgb intensity
    punto="500123.456 6300234.567 512.345"; case $nube in e57*) punto="500040.123 6300050.456 503.789";; esac
    geo verificar.py "files/potree/$nube" "files/$nube.verdad.npz" "files/$nube.laz" $punto || true
  done
done
echo "== todos los atributos y BROTLI (2M)"
python -I medir.py "$CONVERTIDOR" files/nube_2000000.laz -o files/potree/todos
python -I medir.py "$CONVERTIDOR" files/nube_2000000.laz -o files/potree/brotli --encoding BROTLI --attributes rgb intensity
du -b files/potree/todos/octree.bin files/potree/brotli/octree.bin
echo "== casos C2: desfasado y extensión máxima"
geo casos.py crear files/casos
for caso in desfasado ext8191 ext8193; do
  "$CONVERTIDOR" "files/casos/$caso.laz" -o "files/potree/$caso" --attributes intensity >/dev/null
  geo casos.py verificar "files/potree/$caso" "files/casos/$caso.npz"
done
