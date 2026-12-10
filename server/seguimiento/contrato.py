"""Incidencia (ORM) -> instancia de `issue/1`. Los relojes salen de la DesignVersion y del historial."""

from __future__ import annotations

from datetime import UTC

from jej_kernel import contratos

from seguimiento.models import Incidencia, id_persona


def _z(dt) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def a_contrato(inc: Incidencia) -> dict:
    # `.all()` respeta un `prefetch_related("historial")` (listas y bandeja sin N+1); se ordena en Python.
    eventos = sorted(inc.historial.all(), key=lambda e: e.id)
    resolvio = [e for e in eventos if e.accion == "RESOLVER"]
    sin = {"valor": None, "procedencia": "NO_APLICA", "fuente": ""}
    ejec = (
        {
            "valor": _z(resolvio[-1].ts),
            "procedencia": "FIXTURE" if inc.es_fixture else "DECLARADA",
            "fuente": f"resolución declarada por {id_persona(resolvio[-1].actor_id)}",
        }
        if resolvio and inc.estado in ("RESUELTA", "CERRADA")
        else sin
    )
    dv = inc.design_version
    datos = {
        "schema": "jej.issue/1",
        "id": inc.codigo,
        "proyecto": inc.project.codigo,
        "tipo": inc.tipo,
        "titulo": inc.titulo,
        "descripcion": inc.descripcion,
        "prioridad": inc.prioridad,
        "estado": inc.estado,
        "visibilidad": inc.visibilidad,
        "ancla": {
            "jej_id": inc.jej_id,
            "clase_elemento": inc.clase_elemento,
            "linea": inc.line.codigo,
            "design_version_numero": dv.numero,
            "route_sha256": dv.route_sha256,
            **({"punto": inc.punto} if inc.punto else {}),
            **({"camara": inc.camara} if inc.camara else {}),
        },
        "personas": {
            "autor": id_persona(inc.autor_id),
            "responsable": id_persona(inc.responsable_id),
            "resuelta_por": id_persona(inc.resuelta_por_id),
            "cerrada_por": id_persona(inc.cerrada_por_id),
        },
        "resolucion": inc.resolucion,
        "motivo": inc.motivo,
        "vence": inc.vence.isoformat() if inc.vence else None,
        "relojes": {
            "diseno": {
                "valor": _z(dv.publicada_en),
                "procedencia": "EXTRAIDA_DE_METADATOS",
                "fuente": f"DesignVersion {inc.line.codigo} v{dv.numero}",
            },
            "captura": sin,
            "planificacion": sin,
            "ejecucion": ejec,
        },
        "historial": [
            {
                "ts": _z(e.ts),
                "actor": id_persona(e.actor_id),
                "accion": e.accion,
                "estado_nuevo": e.estado_nuevo,
                "nota": e.nota,
            }
            for e in eventos
        ],
        "version": inc.version,
        "es_fixture": inc.es_fixture,
    }
    return datos


def validar(inc: Incidencia) -> dict:
    """a_contrato + esquema + reglas del kernel; lanza ContratoInvalido si algo no cierra."""
    from jej_kernel import seguimiento

    datos = a_contrato(inc)
    errs = contratos.errores("issue-1", datos) + seguimiento.errores_semanticos(datos)
    if errs:
        raise contratos.ContratoInvalido("issue-1", errs)
    return datos
