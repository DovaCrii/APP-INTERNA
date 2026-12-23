"""Vistas de Topografía (ADR 0035, ficha G-V1). Solo lectura: ninguna escribe, ni siquiera el estado derivado.

Detalle del levantamiento: `GET /proyectos/<codigo>/topografia/<id>/?pestana=…&derivados=…`.
Acceso (G7): 200 con `topo.ver` (TOPOGRAFO, REVISOR, coordinación, proyectistas, ADMIN); 403 para quien es miembro
sin esa acción (Mandante / CLIENTE_OBSERVADOR hasta T13); 404 si el proyecto o el levantamiento no existen o
la persona no es miembro (no se revela qué proyectos existen); 403 sin sesión.
"""

from __future__ import annotations

from accounts import roles
from accounts.acceso import rol_de
from core import formato, modulos
from core.formato import SIN_DATO
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe
from projects.models import Project

from topografia import presentacion, servicios
from topografia.models import Levantamiento

MSJ_SIN_ACCESO = "No tiene acceso a la topografía de este proyecto."

#: (clave en ?pestana=, etiqueta). Procesamiento y Publicar no se muestran: no hay función que las respalde (ADR 0027 §7).
PESTANAS = (
    ("resumen", "Resumen"),
    ("georreferencia", "Georreferencia"),
    ("control", "Control"),
    ("derivados", "Derivados"),
)


def _sin_acceso(request):
    return render(request, "core/error.html", {"titulo": MSJ_SIN_ACCESO, "detalle": ""}, status=403)


def _pestana_pedida(request) -> str:
    claves = {k for k, _ in PESTANAS}
    p = request.GET.get("pestana", "")
    if p in claves:
        return p
    return "derivados" if "derivados" in request.GET else "resumen"


Partes = list[
    tuple[str, str]
]  # (texto, clases CSS): lo técnico (identificadores, enums) va en monoespaciada


def _persona(persona) -> Partes:
    nombre, ident = presentacion.persona_partes(persona)
    partes: Partes = (
        [(nombre + " ", "")] if nombre and ident else ([(nombre, "")] if nombre else [])
    )
    if ident:
        partes.append((ident, "mono sin-corte"))
    return partes


def _datos_georref(marco) -> list[tuple[str, Partes]]:
    """Filas «etiqueta, partes» de la declaración del marco vigente; lo que no hay se lee «sin dato»."""
    d = marco.datos if marco else {}
    decl = d.get("declaracion") or {}
    h, v = d.get("crs_horizontal") or {}, d.get("crs_vertical") or {}
    u, sl = d.get("unidades_lineales") or {}, d.get("sistema_local") or {}
    val = d.get("validacion") or {}

    def con_fuente(valor, fuente) -> Partes:
        base = SIN_DATO if valor in (None, "", "PENDIENTE") else str(valor)
        return [(f"{base} (fuente: {fuente})" if base != SIN_DATO and fuente else base, "")]

    caso = {"A": "A · EPSG declarado", "B": "B · sin georreferencia", "C": "C · local de obra"}
    declaro: Partes = _persona(decl.get("persona"))
    if decl:
        declaro.extend([(" · ", ""), (formato.fecha_hora_cl(decl.get("fecha")), "")])
    canal = decl.get("canal")
    if canal:
        declaro.append((f" · {presentacion.ETIQUETA_CANAL.get(canal, canal)} ", ""))
        declaro.append((canal, "mono muted sin-corte"))
    valido: Partes = _persona(val.get("validador"))
    if val.get("validador"):
        valido.extend([(" · ", ""), (formato.fecha_hora_cl(val.get("fecha")), "")])
    vinculo = marco.vinculo.vinculo_id if marco and marco.vinculo else None
    filas: list[tuple[str, Partes]] = [
        ("Caso", [(caso.get(d.get("caso"), SIN_DATO), "")]),
        ("EPSG horizontal", con_fuente(h.get("epsg"), h.get("fuente"))),
        ("Datum vertical", con_fuente(v.get("descripcion"), v.get("fuente"))),
        ("Unidad", con_fuente(u.get("valor"), u.get("fuente"))),
        ("Sistema local", con_fuente(sl.get("nombre") or None, sl.get("fuente"))),
        ("Documento", [(decl["documento"] if decl.get("documento") else SIN_DATO, "")]),
        ("Declaró", declaro),
        ("Validó", valido),
        ("Vínculo", [(vinculo, "mono sin-corte")] if vinculo else [(SIN_DATO, "")]),
    ]
    return [
        (etiqueta, [(t, "sin-dato" if t == SIN_DATO else c) for t, c in partes])
        for etiqueta, partes in filas
    ]


def _cuenta(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _etapas(lev, marco, puntos, derivados_total) -> list[dict]:
    estado = presentacion.estado_georref(marco.estado if marco else None)
    return [
        {
            "etapa": "Subida",
            "estado": {
                "nivel": "correcto",
                "texto": "Registrado",
                "detalle": formato.fecha_hora_cl(lev.creado_en),
                "no_verificado": False,
            },
            "pestana": "",
        },
        {
            "etapa": "Cabecera leída",
            # D-U1 (b): solo se sabe SI hay cabecera; su contenido (EPSG) no se lee ni se muestra
            "estado": {
                "nivel": "correcto" if lev.cabecera_archivo else "sin-dato",
                "texto": "Cabecera registrada" if lev.cabecera_archivo else SIN_DATO,
                "detalle": "",
                "no_verificado": False,
            },
            "pestana": "",
        },
        {"etapa": "Georreferencia", "estado": estado, "pestana": "georreferencia"},
        {
            "etapa": "Control",
            "estado": {
                "nivel": "informacion" if puntos else "sin-dato",
                "texto": _cuenta(len(puntos["filas"]), "punto", "puntos") if puntos else SIN_DATO,
                "detalle": "",
                "no_verificado": False,
            },
            "pestana": "control",
        },
        {
            "etapa": "Derivados",
            "estado": {
                "nivel": "informacion" if derivados_total else "sin-dato",
                "texto": _cuenta(derivados_total, "derivado", "derivados")
                if derivados_total
                else SIN_DATO,
                "detalle": "",
                "no_verificado": False,
            },
            "pestana": "derivados",
        },
    ]


@require_safe
def detalle_levantamiento(request, codigo, pk):
    project = get_object_or_404(Project, codigo=codigo)
    if not getattr(request.user, "is_authenticated", False):
        return _sin_acceso(request)
    rol = rol_de(request.user, project)
    if rol is None:
        raise Http404
    if not roles.puede(rol, "topo.ver"):
        return _sin_acceso(request)
    lev = get_object_or_404(Levantamiento, pk=pk, project=project)

    marco = servicios.vigente(lev)
    pestana = _pestana_pedida(request)
    puntos = presentacion.puntos_control(marco)
    der = presentacion.filtrar_derivados(lev, request.GET.get("derivados"))
    base = request.path
    # en Control, las coordenadas de un vinculado son `destino_m`: la línea de marco describe el marco de destino
    marco_coord = (
        marco.vinculo.marco_destino if pestana == "control" and marco and marco.vinculo else None
    )
    visibles = modulos.modulos_visibles(rol, project.codigo)
    contexto = {
        "project": project,
        "lev": lev,
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": presentacion.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": [m for m in visibles if m["zona"] == modulos.SECCIONES],
            "seccion": "topografia",
            "levantamientos": presentacion.levantamientos_por_georreferencia(project, lev),
        },
        "marco": marco,
        "linea": presentacion.linea_marco(lev, marco, marco_coord),
        "celdas": presentacion.celdas_cajetin(lev, marco),
        "que_no_demuestra": marco.datos.get("que_no_demuestra", []) if marco else [],
        "pestanas": [
            {"clave": k, "etiqueta": e, "url": f"{base}?pestana={k}", "activa": k == pestana}
            for k, e in PESTANAS
        ],
        "pestana": pestana,
        "puntos": puntos,
        "historial": presentacion.historial(lev),
        "datos_georref": _datos_georref(marco),
        "der": der,
        "etapas": _etapas(lev, marco, puntos, der["total"]),
        "motivo_sin_visor": presentacion.MOTIVO_SIN_VISOR,
        "sin_norma": presentacion.TEXTO_SIN_NORMA,
        "creado_por": lev.creado_por.get_username() if lev.creado_por else SIN_DATO,
        "base": base,
    }
    return render(request, "topografia/levantamiento.html", contexto)
