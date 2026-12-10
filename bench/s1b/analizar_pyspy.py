"""Resume un volcado `py-spy record --format raw --threads --idle`.

Uso: python analizar_pyspy.py archivo.raw [N]
Muestra muestras por hilo y las N funciones con más tiempo inclusivo y propio (hoja).
"""

import collections
import sys


def main():
    ruta = sys.argv[1]
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    por_hilo = collections.Counter()
    incl = collections.Counter()
    hoja = collections.Counter()
    total = 0
    with open(ruta, encoding="utf-8") as f:
        for ln in f:
            pila, _, n = ln.rstrip("\n").rpartition(" ")
            n = int(n)
            marcos = pila.split(";")
            hilo = marcos[0].split(" (")[0] if marcos else "?"
            por_hilo[hilo] += n
            total += n
            for m in set(marcos[1:]):
                incl[m] += n
            if len(marcos) > 1:
                hoja[marcos[-1]] += n
    print(f"muestras totales: {total}")
    print("por hilo:")
    for h, n in por_hilo.most_common(8):
        print(f"  {n:8d}  {h}")
    print(f"\ntop {top} inclusivo:")
    for m, n in incl.most_common(top):
        print(f"  {n:8d}  {m[:150]}")
    print(f"\ntop {top} hoja (donde está parado el hilo):")
    for m, n in hoja.most_common(top):
        print(f"  {n:8d}  {m[:150]}")


main()
