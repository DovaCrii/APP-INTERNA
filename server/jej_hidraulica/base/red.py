"""Red hidráulica desde un `hydraulic-case/1` y sus `route-model/1` (ADR 0025, ADR 0012).

Lee E/N/EL (m, float64) solo para longitudes 3D y ΔZ; no transforma coordenadas ni asume EPSG (C-15).
Las uniones (línea·nodo ≡ línea·nodo) deben cumplir la tolerancia declarada: si no, UnionLejana.
Un dato faltante nunca se reemplaza: la subred afectada queda NO_EVALUADO con su motivo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from jej_kernel import canonico, contratos, ruta

from jej_hidraulica.base.friccion import motivo_limites
from jej_hidraulica.base.valores import Motivo, a_dato, verificar_datos
from jej_hidraulica.catalogo import Catalogos, sha256_json
from jej_hidraulica.errores import (
    CasoInvalido,
    CasoObsoleto,
    DatoSinFuente,
    ProcedenciaIncoherente,
    UnionLejana,
)


@dataclass(frozen=True)
class Faltante:
    """Dato ausente: `lineas` vacío = afecta a toda la red; si no, solo a las subredes con esas líneas."""

    motivo: Motivo
    lineas: tuple[str, ...] = ()


@dataclass(frozen=True)
class Parametros:
    gravedad: float | None
    re_laminar_max: float | None
    re_turbulento_min: float | None
    tolerancia_caudal: float | None
    max_iteraciones: int | None
    tolerancia_colebrook: float | None
    max_iteraciones_colebrook: int | None
    tolerancia_union: float | None
    friccion_transicion: str | None  # método declarado (ADR 0026); None = no declarado
    es_fixture: bool


@dataclass
class Tubo:
    linea: str
    tramo: str
    desde_nodo: str
    hasta_nodo: str
    desde: int  # índice de grupo (nodo de la red)
    hasta: int
    longitud_m: float
    delta_z_m: float
    d_m: float | None
    eps_m: float | None
    k_total: float
    di_origen: str | None = None


@dataclass
class Subred:
    indice: int
    grupos: list[int]
    tubos: list[int]
    lineas: frozenset[str]
    tiene_carga_fija: bool


@dataclass
class Red:
    caso_id: str
    caso_sha256: str
    es_fixture: bool
    rutas: dict[str, dict]
    sha_rutas: dict[str, str]
    sha_declarado: dict[str, str]
    catalogos: Catalogos
    parametros: Parametros
    grupos: list[list[tuple[str, str]]]  # miembros (linea, nodo) de cada nodo de la red
    cota_m: list[float]
    indice_nodo: dict[tuple[str, str], int]
    tubos: list[Tubo]
    carga_fija_m: dict[int, float]
    demanda_m3_s: list[float]
    subredes: list[Subred]
    relojes: dict = field(default_factory=dict)
    faltantes: list[Faltante] = field(default_factory=list)

    def motivos_de(self, sub: Subred) -> list[Motivo]:
        """Motivos de NO_EVALUADO que afectan a la subred (los globales incluidos)."""
        out = [f.motivo for f in self.faltantes if not f.lineas or set(f.lineas) & sub.lineas]
        if not sub.tiene_carga_fija:
            out.append(
                Motivo(
                    "NODO_SIN_CARGA_FIJA",
                    ",".join(sorted(sub.lineas)),
                    "la subred no tiene camino a ningún nodo de carga fija",
                )
            )
        return out


def leer_rutas(origenes: list[Path | str]) -> dict[str, dict]:
    """Lee route-models de archivos o carpetas (`*.route.json`); clave = linea.id."""
    archivos: list[Path] = []
    for o in origenes:
        o = Path(o)
        archivos += sorted(o.glob("*.route.json")) if o.is_dir() else [o]
    out: dict[str, dict] = {}
    for a in archivos:
        r = contratos.cargar_json(a)
        lid = r["linea"]["id"]
        if lid in out:
            raise CasoInvalido(f"línea {lid} aparece en más de una ruta ({a})")
        out[lid] = r
    return out


def _parametros(caso: dict) -> tuple[Parametros, list[Faltante]]:
    p = caso["parametros"]
    ref = "parametros"

    def num(clave, unidad):
        d = a_dato(p.get(clave), unidad, f"{ref}/{clave}")
        return None if d is None else d.valor

    ft = p.get("friccion_transicion")
    if ft is not None:
        fx_caso = bool(caso.get("es_fixture"))
        if not isinstance(ft.get("fuente"), str) or not ft["fuente"].strip():
            raise DatoSinFuente(f"{ref}/friccion_transicion")
        if fx_caso != (ft.get("procedencia") == "FIXTURE"):
            raise ProcedenciaIncoherente(
                f"{ref}/friccion_transicion",
                "procedencia FIXTURE y es_fixture del caso deben coincidir",
            )
    par = Parametros(
        gravedad=num("gravedad", "m/s2"),
        re_laminar_max=num("re_laminar_max", "adim"),
        re_turbulento_min=num("re_turbulento_min", "adim"),
        tolerancia_caudal=num("tolerancia_caudal", "m3/s"),
        max_iteraciones=None if "max_iteraciones" not in p else int(p["max_iteraciones"]["valor"]),
        tolerancia_colebrook=num("tolerancia_colebrook", "adim"),
        max_iteraciones_colebrook=(
            None
            if "max_iteraciones_colebrook" not in p
            else int(p["max_iteraciones_colebrook"]["valor"])
        ),
        tolerancia_union=num("tolerancia_union", "m"),
        friccion_transicion=None if ft is None else ft["metodo"],
        es_fixture=any(d.get("procedencia") == "FIXTURE" for d in p.values()),
    )
    falt: list[Faltante] = []
    for clave in (
        "gravedad",
        "tolerancia_caudal",
        "max_iteraciones",
        "tolerancia_colebrook",
        "max_iteraciones_colebrook",
    ):
        if getattr(par, clave) is None:
            falt.append(
                Faltante(Motivo("PARAMETRO_NO_DECLARADO", f"parametros/{clave}", f"falta {clave}"))
            )
    m = motivo_limites(par.re_laminar_max, par.re_turbulento_min)
    if m:
        falt.append(Faltante(m))
    if par.friccion_transicion is None:
        falt.append(
            Faltante(
                Motivo(
                    "METODO_TRANSICION_NO_DECLARADO",
                    f"{ref}/friccion_transicion",
                    "falta parametros/friccion_transicion; no se asume método de fricción en la transición",
                )
            )
        )
    return par, falt


def _dist3(a: dict, b: dict) -> float:
    return math.sqrt(
        (a["e_m"] - b["e_m"]) ** 2 + (a["n_m"] - b["n_m"]) ** 2 + (a["el_m"] - b["el_m"]) ** 2
    )


def construir_red(caso: dict, rutas: dict[str, dict], catalogos: Catalogos) -> Red:  # noqa: C901 (función de ensamblaje lineal, un paso por sección)
    verificar_datos(caso, "caso")
    contratos.validar("hydraulic-case-1", caso)
    par, faltantes = _parametros(caso)

    # --- rutas: existencia, validez y coherencia con el SHA declarado (ADR 0012) ---
    ids_caso = [lin["id"] for lin in caso["lineas"]]
    if len(set(ids_caso)) != len(ids_caso):
        raise CasoInvalido("línea repetida en el caso")
    usadas: dict[str, dict] = {}
    for lid in ids_caso:
        if lid not in rutas:
            raise CasoInvalido(f"el caso declara la línea {lid} y no se entregó su route-model")
        r = rutas[lid]
        contratos.validar("route-model-1", r)
        sem = ruta.validar_semantica(r)
        if sem:
            raise CasoInvalido(f"route-model {lid} inconsistente: {sem[0]}")
        usadas[lid] = r
    sha_actual = {lid: canonico.sha256_route(r) for lid, r in usadas.items()}
    sha_decl = {lin["id"]: lin["route_sha256"] for lin in caso["lineas"]}
    distintos = [
        (lid, sha_decl[lid], sha_actual[lid])
        for lid in ids_caso
        if sha_decl[lid] != sha_actual[lid]
    ]
    if distintos:
        raise CasoObsoleto(distintos)

    # --- nodos y uniones ---
    claves: list[tuple[str, str]] = []
    nodo_de: dict[tuple[str, str], dict] = {}
    for lid in ids_caso:
        for n in usadas[lid]["nodos"]:
            k = (lid, n["id"])
            claves.append(k)
            nodo_de[k] = n
    padre = {k: k for k in claves}

    def raiz(k):
        while padre[k] != k:
            padre[k] = padre[padre[k]]
            k = padre[k]
        return k

    if caso["uniones"] and par.tolerancia_union is None:
        faltantes.append(
            Faltante(
                Motivo(
                    "PARAMETRO_NO_DECLARADO",
                    "parametros/tolerancia_union",
                    "falta tolerancia_union",
                )
            )
        )
    ids_union = set()
    for u in caso["uniones"]:
        if u["id"] in ids_union:
            raise CasoInvalido(f"unión {u['id']} repetida")
        ids_union.add(u["id"])
        a = (u["a"]["linea"], u["a"]["nodo"])
        b = (u["b"]["linea"], u["b"]["nodo"])
        for k in (a, b):
            if k not in nodo_de:
                raise CasoInvalido(f"unión {u['id']}: nodo inexistente {k[0]}·{k[1]}")
        if par.tolerancia_union is not None:
            d = _dist3(nodo_de[a], nodo_de[b])
            if d > par.tolerancia_union:
                raise UnionLejana(u["id"], d, par.tolerancia_union)
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            padre[rb] = ra
    grupos_por_raiz: dict[tuple[str, str], int] = {}
    grupos: list[list[tuple[str, str]]] = []
    indice_nodo: dict[tuple[str, str], int] = {}
    for k in claves:
        r_ = raiz(k)
        if r_ not in grupos_por_raiz:
            grupos_por_raiz[r_] = len(grupos)
            grupos.append([])
        grupos[grupos_por_raiz[r_]].append(k)
        indice_nodo[k] = grupos_por_raiz[r_]
    cota = [nodo_de[g[0]]["el_m"] for g in grupos]  # cota del primer miembro (orden del caso)

    # --- tubos ---
    tubos: list[Tubo] = []
    for lin in caso["lineas"]:
        lid = lin["id"]
        r = usadas[lid]
        idx = ruta.indices(r)
        item_codo = lin.get("codo_catalog_item")
        k_codo: float | None = None
        if any(n["tipo"] == "CODO" for n in r["nodos"]):
            comp = catalogos.componentes.get(item_codo) if item_codo else None
            if comp is None or comp.k is None:
                faltantes.append(
                    Faltante(
                        Motivo(
                            "CODO_SIN_K",
                            lid,
                            "la línea tiene nodos CODO y no hay K de codo en el catálogo "
                            f"(codo_catalog_item={item_codo!r}): pérdidas NO_EVALUADO",
                        ),
                        (lid,),
                    )
                )
            else:
                k_codo = comp.k.valor
        k_extra: dict[str, float] = {}
        for n in r["nodos"]:
            if n["tipo"] == "CODO" and k_codo is not None:
                destino = next(
                    (t for t in r["tramos"] if t["hasta"] == n["id"]),
                    next((t for t in r["tramos"] if t["desde"] == n["id"]), None),
                )
                if destino is not None:
                    k_extra[destino["id"]] = k_extra.get(destino["id"], 0.0) + k_codo
        for t in r["tramos"]:
            g = ruta.geometria_tramo(r, t, idx)
            if g["l3d_m"] <= 0.0:
                raise CasoInvalido(f"tramo {t['id']}: longitud 3D nula")
            tub = catalogos.tuberias.get((t["spec_ref"], float(t["od_mm"])))
            d_m = eps_m = None
            origen = None
            if tub is None:
                faltantes.append(
                    Faltante(
                        Motivo(
                            "TUBERIA_NO_EN_CATALOGO",
                            t["id"],
                            f"({t['spec_ref']}, od {t['od_mm']} mm) no está en el catálogo de tuberías",
                        ),
                        (lid,),
                    )
                )
            else:
                if tub.material != t["material"]:
                    raise CasoInvalido(
                        f"tramo {t['id']}: material {t['material']} distinto del de la spec {tub.material}"
                    )
                d_m, origen = tub.diametro_interno_m(t["sdr"])
                if d_m is None:
                    faltantes.append(
                        Faltante(
                            Motivo(
                                "DIAMETRO_INTERNO_NO_DECLARADO",
                                t["id"],
                                "el catálogo no declara diámetro interno (ni método SDR con norma)",
                            ),
                            (lid,),
                        )
                    )
                if tub.rugosidad is None:
                    faltantes.append(
                        Faltante(
                            Motivo(
                                "RUGOSIDAD_NO_DECLARADA",
                                t["id"],
                                "el catálogo no declara rugosidad",
                            ),
                            (lid,),
                        )
                    )
                else:
                    eps_m = tub.rugosidad.valor / 1000.0
            k = k_extra.get(t["id"], 0.0)
            for c in r["componentes"]:
                if c["tramo"] != t["id"]:
                    continue
                cc = catalogos.componentes.get(c["catalog_item"])
                if cc is None or cc.k is None:
                    faltantes.append(
                        Faltante(
                            Motivo(
                                "COMPONENTE_SIN_K",
                                c["id"],
                                f"{c['catalog_item']} sin K en el catálogo: pérdidas NO_EVALUADO",
                            ),
                            (lid,),
                        )
                    )
                else:
                    k += cc.k.valor
            tubos.append(
                Tubo(
                    linea=lid,
                    tramo=t["id"],
                    desde_nodo=t["desde"],
                    hasta_nodo=t["hasta"],
                    desde=indice_nodo[(lid, t["desde"])],
                    hasta=indice_nodo[(lid, t["hasta"])],
                    longitud_m=g["l3d_m"],
                    delta_z_m=g["d_el_m"],
                    d_m=d_m,
                    eps_m=eps_m,
                    k_total=k,
                    di_origen=origen,
                )
            )

    # --- condiciones de borde ---
    rho = catalogos.fluido.densidad
    visc = catalogos.fluido.viscosidad
    if rho is None:
        faltantes.append(
            Faltante(Motivo("FLUIDO_SIN_DENSIDAD", "fluido/densidad", "falta densidad"))
        )
    if visc is None:
        faltantes.append(
            Faltante(
                Motivo("FLUIDO_SIN_VISCOSIDAD", "fluido/viscosidad_dinamica", "falta viscosidad")
            )
        )
    carga_fija: dict[int, float] = {}
    demanda = [0.0] * len(grupos)
    for c in caso["condiciones"]:
        k = (c["nodo"]["linea"], c["nodo"]["nodo"])
        if k not in indice_nodo:
            raise CasoInvalido(f"condición sobre nodo inexistente {k[0]}·{k[1]}")
        i = indice_nodo[k]
        if c["tipo"] == "CARGA_FIJA":
            if i in carga_fija:
                raise CasoInvalido(f"dos cargas fijas en el nodo {k[0]}·{k[1]}")
            d = a_dato(c["presion_manometrica"], "Pa", "condicion/presion_manometrica")
            if rho is not None and par.gravedad is not None:
                carga_fija[i] = cota[i] + d.valor / (rho.valor * par.gravedad)  # H = z + P/(rho g)
            else:
                carga_fija[i] = float("nan")
        else:
            demanda[i] += a_dato(c["caudal"], "m3/s", "condicion/caudal").valor

    # --- subredes (componentes conexas) ---
    padre_g = list(range(len(grupos)))

    def rg(i):
        while padre_g[i] != i:
            padre_g[i] = padre_g[padre_g[i]]
            i = padre_g[i]
        return i

    for t in tubos:
        a, b = rg(t.desde), rg(t.hasta)
        if a != b:
            padre_g[b] = a
    por_raiz: dict[int, Subred] = {}
    for i in range(len(grupos)):
        r_ = rg(i)
        s = por_raiz.setdefault(r_, Subred(len(por_raiz), [], [], frozenset(), False))
        s.grupos.append(i)
    for j, t in enumerate(tubos):
        por_raiz[rg(t.desde)].tubos.append(j)
    subredes = []
    for s in por_raiz.values():
        s.lineas = frozenset(tubos[j].linea for j in s.tubos)
        s.tiene_carga_fija = any(i in carga_fija for i in s.grupos)
        subredes.append(s)

    es_fx = (
        caso["es_fixture"]
        or catalogos.es_fixture
        or par.es_fixture
        or any(usadas[lid]["es_fixture"] for lid in ids_caso)
    )
    return Red(
        caso_id=caso["id"],
        caso_sha256=sha256_json({k: v for k, v in caso.items() if k != "relojes"}),
        es_fixture=es_fx,
        rutas=usadas,
        sha_rutas=sha_actual,
        sha_declarado=sha_decl,
        catalogos=catalogos,
        parametros=par,
        grupos=grupos,
        cota_m=cota,
        indice_nodo=indice_nodo,
        tubos=tubos,
        carga_fija_m=carga_fija,
        demanda_m3_s=demanda,
        subredes=subredes,
        relojes=caso["relojes"],
        faltantes=faltantes,
    )
