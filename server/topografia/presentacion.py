"""Presentación del detalle del levantamiento (ADR 0035, ficha G-V1): solo LEE; no escribe ni deriva estados.

Las frases de procedencia vienen de `topografia.textos` y del kernel (`georref_estado.FRASE_NO_VALIDADA`); aquí
solo se agregan las etiquetas de interfaz que no existen allí. Ningún valor de ingeniería por defecto: lo que
falta se muestra como «sin dato».

D-U1 (b): NUNCA se lee `Levantamiento.cabecera_archivo` salvo para saber si existe; su EPSG no se muestra.
"""

from __future__ import annotations

from accounts.models import User
from core import estados, formato
from core.formato import SIN_DATO
from core.modulos import ETIQUETA_ROL  # noqa: F401  (tabla única, también la usa la barra)
from django.db.models import OuterRef, Q, Subquery
from django.urls import NoReverseMatch, reverse
from jej_kernel import georref_estado

from topografia.models import DerivadoTopo, Levantamiento, MarcoLevantamiento

ETIQUETA_GEORREF = {
    "PENDIENTE_DECLARAR": "Sin declarar",
    "SIN_GEOREFERENCIA": "Sin georreferencia",
    "LOCAL_DECLARADO": "Local declarado",
    "VINCULADO": "Vinculado",
    "EPSG_DECLARADO": "EPSG declarado",
    "EPSG_VALIDADO": "Georreferencia validada",
}
assert set(ETIQUETA_GEORREF) == set(georref_estado.ESTADOS)

ETIQUETA_TIPO = {
    "LAS": "LAS",
    "LAZ": "LAZ",
    "COPC": "COPC",
    "GEOTIFF": "GeoTIFF",
    "MANIFIESTO": "Manifiesto AeroGeo",
}
ETIQUETA_DERIVADO = {
    "COPC": "COPC",
    "MDT_COG": "MDT COG",
    "CURVAS": "Curvas",
    "VOLUMEN": "Volumen",
    "QA": "QA",
}
#: nivel de estado y palabra de cada estado de ejecución del derivado (el detalle de un fallo siempre se muestra)
ESTADO_DERIVADO = {
    "PENDIENTE": ("informacion", "Pendiente"),
    "EN_CURSO": ("informacion", "En curso"),
    "TERMINADO": ("correcto", "Terminado"),
    "FALLIDO": ("error", "Falló"),
}
assert set(ESTADO_DERIVADO) == {e for e, _ in DerivadoTopo.ESTADOS}

#: canal por el que se declaró la georreferencia: texto legible; el enum se muestra aparte en monoespaciada
ETIQUETA_CANAL = {"ASISTENTE_WEB": "asistente web", "API": "API", "IMPORTACION": "importación"}

ETIQUETA_USO = {"AJUSTE": "Ajuste", "COMPROBACION": "Comprobación"}

NO_APLICA = "No aplica"
MOTIVO_SIN_VISOR = "Sin derivados para el visor: procese el MDT."
AVISO_FILTRO_INVALIDO = "Filtro no reconocido: se muestran todos los derivados."
TEXTO_SIN_NORMA = "Este control no afirma cumplimiento de ninguna norma."
TODOS = "Todos"
#: máximo de filas de levantamientos en la barra lateral (FIXTURE: valor de interfaz, no de ingeniería)
MAX_FILAS_BARRA = 6


def estado_georref(estado: str | None) -> dict:
    """Argumentos de `{% estado %}` para el estado de georreferencia. Solo `EPSG_VALIDADO` queda sin franja."""
    if estado is None:
        return {"nivel": "sin-dato", "texto": SIN_DATO, "detalle": "", "no_verificado": False}
    if estado == "EPSG_VALIDADO":
        return {
            "nivel": "correcto",
            "texto": ETIQUETA_GEORREF[estado],
            "detalle": estado,
            "no_verificado": False,
            "mono": True,
        }
    return {
        "nivel": "advertencia",
        "texto": georref_estado.FRASE_NO_VALIDADA,
        "detalle": estado,
        "no_verificado": True,
        "mono": True,
    }


def linea_marco(
    lev: Levantamiento,
    marco: MarcoLevantamiento | None,
    marco_coord: MarcoLevantamiento | None = None,
) -> dict:
    """Línea de marco (encargo 28, T5): marco, EPSG, datum vertical, unidad y georreferencia.

    `marco_coord` es el marco en que están las coordenadas mostradas cuando no es el propio (pestaña Control de un
    vinculado: `destino_m`, siempre en metros). El estado de georreferencia es siempre el del propio levantamiento.
    Los valores salen solo de la declaración del marco, nunca de la cabecera del archivo.
    """
    descrito = marco_coord or marco
    datos = descrito.datos if descrito else {}
    h = datos.get("crs_horizontal") or {}
    v = datos.get("crs_vertical") or {}
    vertical = _valor(v.get("descripcion"))
    if vertical != SIN_DATO and v.get("epsg"):
        vertical = f"{vertical} (EPSG {v['epsg']})"
    nivel = estado_georref(marco.estado if marco else None)["nivel"]
    palabra = {"correcto": "validada", "advertencia": "NO validada"}.get(nivel, SIN_DATO)
    return {
        "marco": descrito.marco_id if descrito else SIN_DATO,
        "epsg": _valor(h.get("epsg")),
        "datum": vertical,
        "unidad": "m"
        if marco_coord
        else _valor((datos.get("unidades_lineales") or {}).get("valor")),
        "nivel": nivel,
        "georref": f"Georreferencia {palabra}",
        "url": reverse(
            "topografia:levantamiento", kwargs={"codigo": lev.project.codigo, "pk": lev.pk}
        )
        + "?pestana=georreferencia",
    }


def estado_derivado(d: DerivadoTopo) -> dict:
    nivel, palabra = ESTADO_DERIVADO[d.estado]
    return {
        "nivel": nivel,
        "texto": palabra,
        "detalle": d.detalle if d.estado == "FALLIDO" else "",
        "no_verificado": False,
    }


def persona_legible(persona: str | None) -> str:
    """«U-0003» -> «nombre (U-0003)»; si la persona no existe, solo el identificador."""
    if not persona:
        return SIN_DATO
    try:
        usuario = User.objects.filter(pk=int(persona.rsplit("-", 1)[-1])).first()
    except ValueError:
        usuario = None
    return f"{usuario.get_username()} ({persona})" if usuario else persona


def persona_partes(persona: str | None) -> tuple[str, str]:
    """«U-0003» -> («nombre», «U-0003»); sin usuario, («», «U-0003»); sin persona, («sin dato», «»)."""
    if not persona:
        return SIN_DATO, ""
    try:
        usuario = User.objects.filter(pk=int(persona.rsplit("-", 1)[-1])).first()
    except ValueError:
        usuario = None
    return (usuario.get_username() if usuario else ""), persona


def _valor(v) -> str:
    return SIN_DATO if v in (None, "", "PENDIENTE") else str(v)


def celdas_cajetin(lev: Levantamiento, marco: MarcoLevantamiento | None) -> list[dict]:
    """Celdas del cajetín de certezas, en orden de lectura. `estado` y `sha` son tipos de celda especiales.

    Las dos celdas con estado (Georreferencia, Procedencia) van contiguas y tras un par: a 360 px ocupan fila completa
    y así no dejan huecos en el borde del cajetín (T10-2). Número de celdas: múltiplo de 5 (rejilla 5×2).
    """
    datos = marco.datos if marco else {}
    decl = datos.get("declaracion") or {}
    h = datos.get("crs_horizontal") or {}
    v = datos.get("crs_vertical") or {}
    unidad = (datos.get("unidades_lineales") or {}).get("valor")
    georref = estado_georref(marco.estado if marco else None)
    declaro, declaro_id = persona_partes(decl.get("persona"))
    vertical = _valor(v.get("descripcion"))
    if vertical != SIN_DATO and v.get("epsg"):
        vertical = f"{vertical} (EPSG {v['epsg']})"
    return [
        {"etiqueta": "Tipo", "valor": ETIQUETA_TIPO.get(lev.tipo, lev.tipo)},
        {"etiqueta": "SHA-256", "sha": lev.sha256},
        {
            "etiqueta": "Georreferencia",
            "estado": georref,
            "no_verificado": georref["no_verificado"],
        },
        {
            "etiqueta": "Procedencia",
            "estado": {
                "nivel": "fixture",
                "texto": "sin fuente de ingeniería",
                "detalle": "",
                "no_verificado": True,
            }
            if lev.es_fixture
            else None,
            "valor": "" if lev.es_fixture else "sin marca FIXTURE",
            "no_verificado": lev.es_fixture,
        },
        {
            "etiqueta": "Marco vigente",
            "valor": f"versión {marco.version}" if marco else SIN_DATO,
            "mono_detalle": marco.marco_id if marco else "",
        },
        {"etiqueta": "EPSG declarado", "valor": _valor(h.get("epsg"))},
        {"etiqueta": "Datum vertical", "valor": vertical},
        {"etiqueta": "Unidad", "valor": _valor(unidad)},
        {
            "etiqueta": "Declaró",
            "valor": declaro,
            "mono_detalle": declaro_id,
        },
        {"etiqueta": "Declarado el", "valor": formato.fecha_hora_cl(decl.get("fecha"))},
    ]


def _fila_punto(p: dict, r: dict | None, tol: dict) -> dict:
    uso = p.get("uso")
    resultado = {"nivel": "", "texto": SIN_DATO}
    if uso == "AJUSTE":
        # los puntos de ajuste definen el vínculo: la comparación con la tolerancia no se les aplica
        resultado = {"nivel": "", "texto": NO_APLICA}
    elif r is not None and uso == "COMPROBACION" and tol:
        ok = (
            r["d2d_mm"] <= tol["residuo_2d_mm"]["valor"]
            and abs(r["dh_mm"]) <= tol["residuo_h_mm"]["valor"]
        )
        resultado = (
            {"nivel": "correcto", "texto": "Dentro de la tolerancia"}
            if ok
            else {"nivel": "error", "texto": "Fuera de la tolerancia"}
        )
    e, n, el = p.get("destino_m") or (None, None, None)
    return {
        "id": p["id"],
        "uso": ETIQUETA_USO.get(uso, uso),
        "e": e,
        "n": n,
        "el": el,
        "de": r["de_mm"] if r else None,
        "dn": r["dn_mm"] if r else None,
        "dh": r["dh_mm"] if r else None,
        "d2d": r["d2d_mm"] if r else None,
        "resultado": resultado,
    }


def puntos_control(marco: MarcoLevantamiento | None) -> dict | None:
    """Puntos de control del marco vigente: del vínculo (B/C) o de la comprobación (A). None si no hay ninguno."""
    if marco is None:
        return None
    if marco.vinculo is not None:
        v = marco.vinculo.datos
        res = {r["id"]: r for r in v["residuos"]}
        filas = [_fila_punto(p, res.get(p["id"]), v["tolerancias"]) for p in v["puntos"]]
        copia = "\n".join(
            "\t".join(
                [f["id"], str(f["uso"])]
                + [formato.copia_tecnica_o_vacio(f[k]) for k in ("e", "n", "el")]
            )
            for f in filas
        )
        return {
            "tipo": "vinculo",
            "filas": filas,
            "copia": "ID\tUso\tE (m)\tN (m)\tEL (m)\n" + copia,
            "rms": v["rms"],
            "maximos": v["maximos"],
            "n_ajuste": sum(1 for f in filas if f["uso"] == ETIQUETA_USO["AJUSTE"]),
            "n_comprobacion": sum(1 for f in filas if f["uso"] == ETIQUETA_USO["COMPROBACION"]),
            "tolerancias": v["tolerancias"],
            "que_no_demuestra": v.get("que_no_demuestra", []),
        }
    pc = marco.datos.get("puntos_comprobacion") or []
    if not pc:
        return None
    copia = "\n".join(f"{p['id']}\t{formato.copia_tecnica_o_vacio(p['residuo_mm'])}" for p in pc)
    return {
        "tipo": "comprobacion",
        "filas": [
            {"id": p["id"], "residuo": p["residuo_mm"], "fuente": p.get("fuente", "")} for p in pc
        ],
        "copia": "ID\tResiduo (mm)\n" + copia,
        "tolerancia": marco.datos["tolerancias"].get("residuo_mm"),
    }


def resumen_comprobacion(filas: list[dict]) -> dict:
    """Resumen de los `resultado.nivel` ya calculados por fila; no compara ni recalcula nada."""
    niveles = [f["resultado"]["nivel"] for f in filas if f["resultado"]["nivel"]]
    if not niveles:
        return {"nivel": "sin-dato", "texto": SIN_DATO, "detalle": ""}
    fuera = niveles.count("error")
    if fuera:
        return {
            "nivel": "error",
            "texto": "Fuera de la tolerancia",
            "detalle": f"{fuera} de {len(niveles)}",
        }
    return {
        "nivel": "correcto",
        "texto": "Dentro de la tolerancia",
        "detalle": f"{len(niveles)} de {len(niveles)}",
    }


def en_linea(nivel: str, texto: str) -> dict:
    """Contexto de `core/_estado_linea.html`: ícono según el nivel y texto, sin fondo ni franja (encargo 31)."""
    return {"nivel": nivel, "icono": estados.ICONOS[nivel], "texto": texto}


def georref_corto(marco: MarcoLevantamiento | None) -> dict:
    """Etiqueta breve del estado vigente para tablas y cadena; solo `EPSG_VALIDADO` deja de decir «NO validada»."""
    if marco is None:
        return en_linea("sin-dato", SIN_DATO)
    nivel = estado_georref(marco.estado)["nivel"]
    texto = ETIQUETA_GEORREF[marco.estado]
    return en_linea(nivel, texto if marco.estado == "EPSG_VALIDADO" else f"{texto}, NO validada")


def cuenta(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def control_corto(puntos: dict | None) -> dict:
    """Resumen del control ya calculado. La comparación con la tolerancia solo existe con vínculo; el caso A
    muestra el número de puntos (sus filas no traen resultado)."""
    if puntos is None:
        return en_linea("sin-dato", SIN_DATO)
    if puntos["tipo"] != "vinculo":
        return en_linea("informacion", cuenta(len(puntos["filas"]), "punto", "puntos"))
    resumen = resumen_comprobacion(puntos["filas"])
    if resumen["nivel"] == "sin-dato":
        return en_linea("sin-dato", SIN_DATO)
    cola = "en tolerancia" if resumen["nivel"] == "correcto" else "fuera de tolerancia"
    return en_linea(resumen["nivel"], f"{resumen['detalle']} {cola}")


def _estado_derivados(derivados: list[DerivadoTopo]) -> tuple[str, str, str]:
    """(nivel, texto, detalle): primero los fallidos, luego lo en curso o pendiente, al final lo terminado."""
    total = len(derivados)
    if not total:
        return "sin-dato", SIN_DATO, ""
    por_estado = [d.estado for d in derivados]
    detalle = f"{por_estado.count('TERMINADO')} de {cuenta(total, 'terminado', 'terminados')}"
    if fallidos := por_estado.count("FALLIDO"):
        return "error", cuenta(fallidos, "falló", "fallaron"), detalle
    for estado in ("EN_CURSO", "PENDIENTE"):
        if estado in por_estado:
            nivel, palabra = ESTADO_DERIVADO[estado]
            return nivel, palabra, detalle
    nivel, palabra = ESTADO_DERIVADO["TERMINADO"]
    return nivel, palabra, detalle


def etapas_cadena(
    lev: Levantamiento,
    marco: MarcoLevantamiento | None,
    puntos: dict | None,
    derivados: list[DerivadoTopo],
) -> list[dict]:
    """Las cinco etapas del último levantamiento en Inicio (encargo 31, B2 de D2). No crea estados nuevos."""
    georref = georref_corto(marco)
    control = control_corto(puntos)
    filas = puntos["filas"] if puntos else []
    comprobacion = [f["id"] for f in filas if f.get("uso") == ETIQUETA_USO["COMPROBACION"]]
    nivel_d, texto_d, detalle_d = _estado_derivados(derivados)
    etapas = [
        ("nube", "Registro", "correcto", "Registrado", formato.fecha_hora_cl(lev.creado_en), True),
        ("marco", "Georreferencia", georref["nivel"], georref["texto"],
         marco.marco_id if marco else "", True),
        ("control", "Control", control["nivel"], control["texto"],
         f"Comprobación {', '.join(comprobacion)}" if comprobacion else "", False),
        ("curvas", "Derivados", nivel_d, texto_d, detalle_d, False),
        ("visor", "Visor", "sin-dato", "No disponible", MOTIVO_SIN_VISOR, False),
    ]  # fmt: skip
    retardos = ("d015", "d040", "d065", "d090", "d115")
    return [
        {
            "dibujo": dibujo,
            "etapa": etapa,
            "nivel": nivel,
            "icono": estados.ICONOS[nivel],
            "texto": texto,
            "detalle": detalle,
            "mono": mono,
            "retardo": retardo,
        }
        for (dibujo, etapa, nivel, texto, detalle, mono), retardo in zip(
            etapas, retardos, strict=True
        )
    ]


def historial(lev: Levantamiento) -> list[dict]:
    """Todas las versiones del marco, la vigente primero."""
    return [
        {
            "version": m.version,
            "marco_id": m.marco_id,
            "estado": m.estado,
            "etiqueta": ETIQUETA_GEORREF[m.estado],
            "creado": formato.fecha_hora_cl(m.creado_en),
            "vigente": i == 0,
        }
        for i, m in enumerate(lev.marcos.order_by("-version"))
    ]


def filtrar_derivados(lev: Levantamiento, valor: str | None) -> dict:
    """Filtro por GET del estado de ejecución. Un valor inválido muestra todo y devuelve un aviso."""
    todos = list(lev.derivados.order_by("-actualizado_en", "-pk"))
    validos = {e for e, _ in DerivadoTopo.ESTADOS}
    aviso = ""
    elegido = ""
    if valor:
        if valor in validos:
            elegido = valor
        else:
            aviso = AVISO_FILTRO_INVALIDO
    filas = [d for d in todos if not elegido or d.estado == elegido]
    return {
        "filas": [
            {
                "tipo": ETIQUETA_DERIVADO.get(d.tipo, d.tipo),
                "estado": estado_derivado(d),
                "sha": d.salida_sha256,
                "actualizado": formato.fecha_hora_cl(d.actualizado_en),
            }
            for d in filas
        ],
        "mostrados": len(filas),
        "total": len(todos),
        "elegido": elegido,
        "aviso": aviso,
        "opciones": [("", TODOS)] + [(e, ESTADO_DERIVADO[e][1]) for e, _ in DerivadoTopo.ESTADOS],
    }


def levantamientos_por_georreferencia(project, actual: Levantamiento | None = None) -> dict:
    """Árbol de la barra lateral (encargo 28, S1): grupos «NO validada» y «Validada», del más nuevo al más antiguo.

    Solo `EPSG_VALIDADO` en el marco vigente cae en «Validada»; sin marco va en «NO validada». Se listan los no
    archivados y, si lo está, también el actual. `conteo` es el total del grupo; las filas son `MAX_FILAS_BARRA`
    entre ambos, siempre con el actual y con al menos el más nuevo de cada grupo. Una sola consulta, sea cual
    sea la cantidad de levantamientos.
    """
    vigente = (
        MarcoLevantamiento.objects.filter(levantamiento=OuterRef("pk"))
        .order_by("-version")
        .values("estado")[:1]
    )
    actual_pk = actual.pk if actual else None
    visibles = Q(archivado=False)
    if actual_pk:
        visibles |= Q(pk=actual_pk)
    levs = (
        Levantamiento.objects.filter(visibles, project=project)
        .annotate(estado_vigente=Subquery(vigente))
        .order_by("-creado_en", "-pk")
        .values("pk", "nombre", "tipo", "archivado", "estado_vigente")
    )
    grupos = {"no-validada": [], "validada": []}
    for lev in levs:
        grupos["validada" if lev["estado_vigente"] == "EPSG_VALIDADO" else "no-validada"].append(
            lev
        )
    orden = grupos["no-validada"] + grupos["validada"]
    el_actual = next((x for x in orden if x["pk"] == actual_pk), None)
    # cada grupo con levantamientos muestra al menos el más nuevo, y siempre el actual; el resto completa el tope
    fijos = [g[0] for g in grupos.values() if g]
    if el_actual is not None and el_actual not in fijos:
        fijos.append(el_actual)
    resto = [x for x in orden if x not in fijos]
    mostrados = {x["pk"] for x in (fijos + resto)[:MAX_FILAS_BARRA]}

    def fila(x: dict) -> dict:
        return {
            "nombre": x["nombre"],
            "codigo": f"LEV-{x['pk']}",
            "tipo": ETIQUETA_TIPO[x["tipo"]],
            "url": reverse(
                "topografia:levantamiento", kwargs={"codigo": project.codigo, "pk": x["pk"]}
            ),
            "actual": x["pk"] == actual_pk,
            "archivado": x["archivado"],
        }

    try:
        ver_todos = reverse("topografia:lista", kwargs={"codigo": project.codigo})
    except NoReverseMatch:
        ver_todos = None
    return {
        "grupos": [
            {
                "clave": clave,
                "titulo": titulo,
                "conteo": len(grupos[clave]),
                "filas": [fila(x) for x in grupos[clave] if x["pk"] in mostrados],
            }
            for clave, titulo in (("no-validada", "NO validada"), ("validada", "Validada"))
            if grupos[clave]
        ],
        "total": len(orden),
        "ver_todos": ver_todos,
    }
