"""Siembra datos FIXTURE de Seguimiento para desarrollo, pruebas y capturas (encargo 30, T2).

Todo pasa por los servicios de diseño y de seguimiento; los datos salen de `contracts/fixtures`. Idempotente:
lo que ya está sembrado se reutiliza. Las fechas del cronograma son las del fixture (diciembre de 2026); los
vencimientos de las incidencias son relativos a hoy.
"""

from __future__ import annotations

import datetime as dt
import json

from accounts.models import Membership, User
from design import services as diseno
from design.models import DesignVersion, Line
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from jej_kernel import contratos
from projects.models import GeoReference, Project, ProjectParameters

from seguimiento import cronograma as crono
from seguimiento import servicios
from seguimiento.models import AvanceElemento, CorteAvance, Cronograma, Incidencia

CODIGO_PROYECTO = ("FX-P1", "Proyecto FIXTURE de topografía")
LINEA = "FX-L1"
#: `hoy` de las declaraciones y cortes FIXTURE: posterior a todas las fechas sembradas.
HOY_FIXTURE = dt.date(2026, 12, 31)
CUENTAS = (
    ("fx-coordinador", "COORDINADOR"),
    ("fx-modelador", "MODELADOR"),
    ("fx-especialista", "ESPECIALISTA"),
    ("fx-revisor", "REVISOR"),
    ("fx-mandante", "CLIENTE_OBSERVADOR"),
)


def _fx(*partes: str):
    ruta = contratos.DIR_FIXTURES.joinpath(*partes)
    return ruta.read_text(encoding="utf-8")


def _json(*partes: str) -> dict:
    return contratos.cargar_json(contratos.DIR_FIXTURES.joinpath(*partes))


def _proyecto():
    codigo, nombre = CODIGO_PROYECTO
    project, _ = Project.objects.get_or_create(codigo=codigo, defaults={"nombre": nombre})
    personas = {}
    for usuario, rol in CUENTAS:
        tipo = User.EXTERNO if rol == "CLIENTE_OBSERVADOR" else User.INTERNO
        u, nuevo = User.objects.get_or_create(username=usuario, defaults={"tipo": tipo})
        if nuevo:
            u.set_unusable_password()
            u.save()
        Membership.objects.get_or_create(user=u, project=project, defaults={"rol": rol})
        personas[usuario.removeprefix("fx-")] = u
    return project, personas


def _parametros(project) -> None:
    geo = _json("linea_fx", "georef_fx.json")
    GeoReference.objects.get_or_create(project=project, gid=geo["id"], defaults={"datos": geo})
    if ProjectParameters.objects.filter(project=project, estado="VIGENTE").exists():
        return
    datos = _json("linea_fx", "parametros_fx.json")
    datos["proyecto"] = project.codigo
    datos["parametros"].update(
        _json("cronograma", "avance_esperado_fx.json")["entradas"]["parametros"]
    )
    ProjectParameters.objects.create(
        project=project, version=datos["version"], estado=datos["estado"], datos=datos
    )


def _publicar(linea, ruta: dict, gente: dict, ref: str, base=None) -> DesignVersion:
    """Importa, ejecuta la QA llamando a la tarea de forma directa, aprueba y publica."""
    from jej_worker.tasks import qa_changeset

    ops = [{"op": "REEMPLAZAR_MODELO", "route_model": ruta, "import_ref": ref}]
    cs = diseno.crear_changeset(linea, gente["modelador"], "IMPORTADO", ops, base_version=base)
    cs = diseno.enviar_a_revision(cs, cs.version)
    qa_changeset.call(cs.pk)
    cs.refresh_from_db()
    cs = diseno.aprobar(cs, gente["revisor"], cs.version)
    return diseno.publicar(cs, gente["revisor"], cs.version)


def _linea(project, gente) -> Line:
    linea, _ = Line.objects.get_or_create(
        project=project, codigo=LINEA, defaults={"dueno": "PLATAFORMA"}
    )
    if not DesignVersion.objects.filter(line=linea, estado="VIGENTE").exists():
        _publicar(linea, _json("linea_fx", "linea_fx_v1.route.json"), gente, "fixture:v1")
    return linea


def _cronograma(project, gente) -> Cronograma:
    existente = Cronograma.objects.filter(project=project).order_by("-version").first()
    if existente:
        return existente
    return crono.importar_cronograma(
        project, gente["coordinador"], _fx("cronograma", "fx_cronograma.csv"),
        "fx_cronograma.csv", es_fixture=True,
    )  # fmt: skip


def _cortar(project, linea, cron, gente, fecha: dt.date) -> None:
    if not CorteAvance.objects.filter(project=project, line=linea, fecha_corte=fecha).exists():
        crono.emitir_corte(project, gente["coordinador"], linea, cron, fecha, hoy=HOY_FIXTURE)


def _declarar(project, linea, gente, tramo: str, dia: int, quien: str, verificado: int | None):
    fecha = dt.date(2026, 12, dia)
    jej_id = f"{LINEA}-{tramo}"
    if AvanceElemento.objects.filter(line=linea, jej_id=jej_id, fecha_declaracion=fecha).exists():
        return
    a = crono.declarar_avance(
        project, gente[quien], linea, jej_id, True, fecha, hoy=HOY_FIXTURE
    )  # fmt: skip
    if verificado:
        crono.verificar_avance(a, gente["revisor"], dt.date(2026, 12, verificado), hoy=HOY_FIXTURE)


def _avance(project, linea, gente) -> None:
    cron = _cronograma(project, gente)
    _cortar(project, linea, cron, gente, dt.date(2026, 12, 11))
    _declarar(project, linea, gente, "S01", 15, "modelador", 16)
    _declarar(project, linea, gente, "S02", 16, "modelador", None)
    _declarar(project, linea, gente, "S03", 17, "especialista", None)
    _cortar(project, linea, cron, gente, dt.date(2026, 12, 18))
    _declarar(project, linea, gente, "S04", 19, "especialista", 22)
    _declarar(project, linea, gente, "S05", 22, "especialista", None)
    _declarar(project, linea, gente, "S06", 22, "especialista", None)


#: punto local FIXTURE: sin marco proyectado, no exige georreferencia absoluta
_PUNTO = {
    "e_m": 10.0,
    "n_m": 5.0,
    "el_m": 1.0,
    "georeference_id": "FX-GEO-1",
    "georef_validada": False,
}

#: (título, elemento, tipo, prioridad, autor, responsable, días hasta el vencimiento o None, punto,
#:  pasos: (quién, acción, datos))
INCIDENCIAS = (
    (
        "Soporte FX-L1-SP1 desplazado", "SP1", "DEFECTO", "MEDIA", "coordinador", "modelador", -3, None,
        (("modelador", "INICIAR", {}), ("modelador", "RESOLVER", {"resolucion": "Soporte reubicado."})),
    ),
    ("Confirmar cota de empalme", "S05", "CONSULTA", "ALTA", "revisor", "modelador", -4, _PUNTO, ()),
    (
        "Falta rotular el tramo", "S06", "OBSERVACION", "MEDIA", "revisor", "especialista", 1, None,
        (("especialista", "INICIAR", {}),),
    ),
    ("Preparar acceso para montaje", "S09", "TAREA", "BAJA", "coordinador", "coordinador", None, None, ()),
    ("Revisar apoyo provisorio", "S03", "TAREA", "MEDIA", "coordinador", "modelador", 0, None, ()),
    ("Programar prueba de presión", "S10", "TAREA", "BAJA", "coordinador", "modelador", 20, None, ()),
    (
        "Golpe en el revestimiento", "S02", "DEFECTO", "ALTA", "coordinador", "modelador", -5, None,
        (
            ("modelador", "INICIAR", {}),
            ("modelador", "RESOLVER", {"resolucion": "Revestimiento reparado."}),
            ("revisor", "VERIFICAR_CERRAR", {}),
            ("coordinador", "COMPARTIR", {"confirmar": True}),
        ),
    ),
    (
        "Duplicada de la cota de empalme", "S07", "CONSULTA", "BAJA", "revisor", "especialista", None, None,
        (("coordinador", "DESCARTAR", {"motivo": "Se informó dos veces."}),),
    ),
)  # fmt: skip


def _incidencias(project, linea, gente) -> None:
    hoy = servicios.hoy_santiago()
    for titulo, elemento, tipo, prioridad, autor, resp, dias, punto, pasos in INCIDENCIAS:
        titulo = f"{titulo} (FIXTURE)"
        if Incidencia.objects.filter(project=project, titulo=titulo).exists():
            continue
        inc = servicios.crear_incidencia(
            project, gente[autor], linea, f"{LINEA}-{elemento}", tipo, titulo, prioridad,
            gente[resp], descripcion="Incidencia sintética de prueba.", punto=punto,
            vence=None if dias is None else hoy + dt.timedelta(days=dias), es_fixture=True,
        )  # fmt: skip
        for quien, accion, datos in pasos:
            inc = servicios.transicionar(inc, gente[quien], accion, inc.version, datos)
        if titulo.startswith("Golpe"):
            servicios.comentar(
                inc, gente["coordinador"], "Se revisa en la próxima visita (FIXTURE)."
            )


def _version_2(linea, gente) -> bool:
    """Publica una v2 FIXTURE que cambia `spec_ref` de S05 (aviso por versión nueva). False si la QA la rechaza."""
    vigente = DesignVersion.objects.get(line=linea, estado="VIGENTE")
    if vigente.numero != 1:
        return True
    ruta = json.loads(json.dumps(vigente.route_model))
    next(t for t in ruta["tramos"] if t["id"] == f"{LINEA}-S05")["spec_ref"] = "FX-SPEC@2"
    try:
        with transaction.atomic():
            _publicar(linea, ruta, gente, "fixture:v2", base=vigente)
    except Exception as e:  # la siembra sigue sin v2 y lo dice
        print(f"sembrar_seguimiento_fx: sin v2 ({type(e).__name__}: {e})")
        return False
    return True


class Command(BaseCommand):
    help = "Siembra datos FIXTURE de Seguimiento en FX-P1 (desarrollo, pruebas y capturas)."

    @transaction.atomic
    def handle(self, *args, **opciones):
        if not getattr(settings, "SIEMBRA_FX", False):
            raise CommandError(
                "sembrar_seguimiento_fx solo corre con SIEMBRA_FX (desarrollo y pruebas)."
            )
        project, gente = _proyecto()
        _parametros(project)
        linea = _linea(project, gente)
        _avance(project, linea, gente)
        _incidencias(project, linea, gente)
        _version_2(linea, gente)
        self.stdout.write(
            f"sembrar_seguimiento_fx: {Incidencia.objects.filter(project=project).count()} incidencias, "
            f"{CorteAvance.objects.filter(project=project).count()} cortes FIXTURE."
        )
