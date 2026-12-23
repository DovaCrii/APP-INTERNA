"""Historia del proyecto y comparación de cortes (encargo 30, T7). Solo lee; no recalcula nada.

La historia reúne lo ya guardado (declaraciones, verificaciones, anulaciones, historial de incidencias, cortes,
cronogramas y versiones de diseño). Los comentarios no entran. La comparación resta valores de dos resultados
`progress-cut/1` ya calculados.
"""

from __future__ import annotations

from datetime import date, datetime

from design.models import DesignVersion
from django.utils import timezone

from seguimiento import presentacion
from seguimiento.models import (
    AnulacionAvance,
    AvanceElemento,
    CorteAvance,
    Cronograma,
    HistorialIncidencia,
)

TIPOS = {
    "AVANCE": "Avance",
    "INCIDENCIA": "Incidencias",
    "CORTE": "Cronograma y cortes",
    "DISENO": "Diseño",
}
POR_PAGINA = 50
CAMPOS = ("programado_pct", "real_declarado_pct", "real_verificado_pct", "desviacion_pct")
NO_COMPARABLE = "NO_COMPARABLE"


def _dmy(f: date) -> str:
    return f.strftime("%d-%m-%Y")


def _quien(u) -> str:
    return u.get_full_name() or u.get_username()


def _evento(tipo, registro: datetime, quien, texto, hecho: date | None = None, jej_id=None, numero=None):  # fmt: skip
    """`hecho`: fecha declarada por la persona; si el hecho no tiene una propia, es la de registro."""
    dia = timezone.localtime(registro).date()
    return {
        "tipo": tipo,
        "hecho": hecho or dia,
        "registro": registro,
        "registro_fecha": dia,
        "quien": _quien(quien),
        "texto": texto,
        "jej_id": jej_id,
        "numero": numero,
    }


def _avance(project, linea, elemento):
    base = AvanceElemento.objects.filter(line__project=project)
    anuladas = AnulacionAvance.objects.filter(avance__line__project=project)
    if linea:
        base = base.filter(line__codigo=linea)
        anuladas = anuladas.filter(avance__line__codigo=linea)
    if elemento:
        base = base.filter(jej_id=elemento)
        anuladas = anuladas.filter(avance__jej_id=elemento)
    for a in base.select_related("declarado_por", "verificado_por"):
        que = "Avance declarado" if a.completado else "Declarado no completado"
        yield _evento(
            "AVANCE", a.creado_en, a.declarado_por, f"{que} en {a.jej_id}",
            a.fecha_declaracion, a.jej_id,
        )  # fmt: skip
        if a.verificado_por_id:
            yield _evento(
                "AVANCE", a.verificado_en or a.creado_en, a.verificado_por,
                f"Avance verificado en {a.jej_id}", a.fecha_verificacion, a.jej_id,
            )  # fmt: skip
    for n in anuladas.select_related("avance", "anulada_por"):
        yield _evento(
            "AVANCE", n.anulada_en, n.anulada_por,
            f"Declaración anulada en {n.avance.jej_id} (la del {_dmy(n.avance.fecha_declaracion)}): {n.motivo}",
            jej_id=n.avance.jej_id,
        )  # fmt: skip


def _minuscula_inicial(texto: str) -> str:
    """Solo la primera letra: «Compartida con el Mandante» conserva la mayúscula del nombre."""
    return texto[:1].lower() + texto[1:]


def _incidencias(project, linea, elemento):
    qs = HistorialIncidencia.objects.filter(incidencia__project=project)
    if linea:
        qs = qs.filter(incidencia__line__codigo=linea)
    if elemento:
        qs = qs.filter(incidencia__jej_id=elemento)
    for h in qs.select_related("incidencia", "actor"):
        i = h.incidencia
        yield _evento(
            "INCIDENCIA", h.ts, h.actor,
            f"{i.codigo} {_minuscula_inicial(presentacion.HECHOS[h.accion])}: {i.titulo}",
            jej_id=i.jej_id, numero=i.numero,
        )  # fmt: skip


def _cortes(project, linea):
    cortes = CorteAvance.objects.filter(project=project)
    if linea:
        cortes = cortes.filter(line__codigo=linea)
    for c in cortes.select_related("line", "emitido_por").defer("resultado"):
        yield _evento(
            "CORTE", c.emitido_en, c.emitido_por,
            f"Corte de avance de {c.line.codigo} al {_dmy(c.fecha_corte)} emitido", c.fecha_corte,
        )  # fmt: skip
    for c in Cronograma.objects.filter(project=project).select_related("importado_por"):
        yield _evento(
            "CORTE", c.importado_en, c.importado_por, f"Cronograma versión {c.version} importado"
        )


def _diseno(project, linea):
    qs = DesignVersion.objects.filter(line__project=project)
    if linea:
        qs = qs.filter(line__codigo=linea)
    for v in qs.select_related("line", "publicada_por").defer("route_model"):
        yield _evento(
            "DISENO", v.publicada_en, v.publicada_por,
            f"Versión de diseño {v.numero} de {v.line.codigo} publicada",
        )  # fmt: skip


def eventos(project, linea=None, elemento=None, tipo=None, pagina: int = 1) -> dict:
    """Eventos del proyecto, del más reciente al más antiguo: fecha del hecho y luego de registro.

    Con `elemento` solo entra lo que se refiere a ese elemento (no los cortes, cronogramas ni versiones).
    El número de consultas no depende de la cantidad de eventos.
    """
    todos = []
    if tipo in (None, "", "AVANCE"):
        todos += _avance(project, linea, elemento)
    if tipo in (None, "", "INCIDENCIA"):
        todos += _incidencias(project, linea, elemento)
    if tipo in (None, "", "CORTE") and not elemento:
        todos += _cortes(project, linea)
    if tipo in (None, "", "DISENO") and not elemento:
        todos += _diseno(project, linea)
    todos.sort(key=lambda e: (e["hecho"], e["registro"]), reverse=True)
    total = len(todos)
    paginas = max(1, -(-total // POR_PAGINA))
    pagina = min(max(pagina, 1), paginas)
    desde = (pagina - 1) * POR_PAGINA
    return {
        "eventos": todos[desde : desde + POR_PAGINA],
        "total": total,
        "pagina": pagina,
        "paginas": paginas,
    }


# --- comparación --------------------------------------------------------------------------------


def estados_de_tramos(resultado: dict) -> dict[str, int]:
    """{tramo: 0 pendiente | 1 declarado | 2 verificado}. Las tareas NO_EVALUADO no aportan tramos."""
    salida = {}
    for t in resultado.get("tareas", []):
        for e in t.get("elementos", []):
            salida[e["id"]] = 2 if e["verificado"] else (1 if e["completado"] else 0)
    return salida


def _resta(antes, ahora):
    return None if antes is None or ahora is None else round(ahora - antes, 4)


def pesos_evaluados(resultado: dict) -> dict[str, float]:
    """{tarea: peso} de las tareas evaluadas: el conjunto sobre el que se calculó el total."""
    return {
        t["id_externo"]: t["peso_valor"]
        for t in resultado.get("tareas", [])
        if t["estado"] == "EVALUADO"
    }


def comparar_cortes(base: dict, actual: dict) -> dict:
    """Diferencias entre dos resultados ya calculados. Lo que falta en uno es «no comparable», nunca «sin cambio»."""
    g_a, g_b = base.get("global") or {}, actual.get("global") or {}
    t_a = {t["id_externo"]: t for t in base.get("tareas", [])}
    tareas = {}
    for t in actual.get("tareas", []):
        previo = t_a.get(t["id_externo"])
        comparable = bool(previo) and previo["estado"] == t["estado"] == "EVALUADO"
        tareas[t["id_externo"]] = {
            "comparable": comparable,
            **{c: _resta(previo.get(c), t.get(c)) if comparable else None for c in CAMPOS},
        }
    e_a, e_b = estados_de_tramos(base), estados_de_tramos(actual)
    tramos = {}
    for tid in sorted(set(e_a) | set(e_b)):
        antes, ahora = e_a.get(tid), e_b.get(tid)
        if antes is None or ahora is None:
            cambio = NO_COMPARABLE
        else:
            cambio = "IGUAL" if antes == ahora else "CAMBIO"
        tramos[tid] = {"antes": antes, "ahora": ahora, "cambio": cambio}
    ent_a, ent_b = base.get("entradas", {}), actual.get("entradas", {})
    # el total solo se resta si ambos se calcularon sobre las mismas tareas con el mismo peso
    w_a, w_b = pesos_evaluados(base), pesos_evaluados(actual)
    comparable = w_a == w_b and bool(g_a) and bool(g_b)
    return {
        "global": {c: _resta(g_a.get(c), g_b.get(c)) if comparable else None for c in CAMPOS},
        "global_comparable": comparable,
        "difieren": sorted(k for k in set(w_a) | set(w_b) if w_a.get(k) != w_b.get(k)),
        "tareas": tareas,
        "tramos": tramos,
        "distinto_diseno": ent_a.get("design_version_numero") != ent_b.get("design_version_numero"),
        "disenos": (ent_a.get("design_version_numero"), ent_b.get("design_version_numero")),
        "distinto_cronograma": ent_a.get("cronograma_sha256") != ent_b.get("cronograma_sha256"),
    }
