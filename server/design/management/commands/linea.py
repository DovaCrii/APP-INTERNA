"""`manage.py linea crear|importar|aprobar|publicar` (encargo 35, T5). Siempre con `design.services`.

Quien opera el servidor declara en nombre de quién actúa; el rol y la regla «el autor no aprueba» los exige el
servicio. La QA de una importación la corre el worker: hasta entonces no se puede aprobar.
"""

from __future__ import annotations

from accounts.management.commands.cuenta import cuenta_existente
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from jej_kernel import changeset as kc
from jej_kernel import contratos, intercambio
from projects.management.commands.proyecto import leer_json, proyecto_existente

from design import services
from design.models import ChangeSet, DesignVersion, Line


def _persona(nombre: str):
    user = cuenta_existente(nombre)
    if not user.is_active:
        raise CommandError(f"La cuenta «{nombre}» está desactivada.")
    return user


def _linea(codigo_proyecto: str, codigo: str) -> Line:
    project = proyecto_existente(codigo_proyecto)
    linea = Line.objects.filter(project=project, codigo=codigo).first()
    if linea is None:
        raise CommandError(f"No existe la línea «{codigo}» en {project.codigo}.")
    return linea


def _cambio(cid: str) -> ChangeSet:
    cs = ChangeSet.objects.select_related("line__project").filter(cid=cid).first()
    if cs is None:
        raise CommandError(f"No existe el cambio «{cid}».")
    return cs


def _modelo(datos, linea: Line) -> tuple[dict, list[dict]]:
    """(route-model, refs) desde `exchange/1` (E1) o `route-model/1`; sin importación parcial."""
    esquema = datos.get("schema") if isinstance(datos, dict) else None
    if esquema == "jej.exchange/1":
        contratos.validar("exchange-1", datos)
        route, refs = intercambio.a_route_model(datos, datos["linea"]["codigo"], linea.dueno)
    elif esquema == "jej.route-model/1":
        contratos.validar("route-model-1", datos)
        route, refs = datos, []
    else:
        raise CommandError("El esquema debe ser jej.exchange/1 o jej.route-model/1.")
    if route["linea"]["codigo"] != linea.codigo or route["linea"]["dueno"] != linea.dueno:
        raise CommandError(
            f"El archivo es de la línea {route['linea']['codigo']} ({route['linea']['dueno']}), "
            f"no de {linea.codigo} ({linea.dueno})."
        )
    return route, refs


class Command(BaseCommand):
    help = "Administra líneas de diseño."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="accion", required=True)
        for nombre in ("crear", "importar"):
            p = sub.add_parser(nombre)
            p.add_argument("proyecto")
            p.add_argument("linea")
            if nombre == "crear":
                p.add_argument("--dueno", required=True, choices=[d for d, _ in Line.DUENOS])
            else:
                p.add_argument("archivo")
                p.add_argument("--autor", required=True)
        for nombre, quien in (("aprobar", "--revisor"), ("publicar", "--usuario")):
            p = sub.add_parser(nombre)
            p.add_argument("cid")
            p.add_argument(quien, required=True, dest="quien")

    def handle(self, *args, accion, **o):
        try:
            getattr(self, f"_{accion}")(o)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages)) from None
        except (services.ErrorDeServicio, kc.ChangeSetInvalido, ValueError) as e:
            raise CommandError(str(e)) from None

    def _crear(self, o):
        project = proyecto_existente(o["proyecto"])
        if project.estado != "ACTIVO":
            raise CommandError("El proyecto está cerrado.")
        if Line.objects.filter(project=project, codigo=o["linea"]).exists():
            raise CommandError(f"Ya existe la línea «{o['linea']}».")
        linea = Line(project=project, codigo=o["linea"], dueno=o["dueno"])
        linea.full_clean()
        linea.save()
        self.stdout.write(f"Línea creada: {linea} ({linea.dueno}).")

    def _importar(self, o):
        linea = _linea(o["proyecto"], o["linea"])
        autor = _persona(o["autor"])
        route, refs = _modelo(leer_json(o["archivo"]), linea)
        ref = o["archivo"].replace("\\", "/").rsplit("/", 1)[-1]
        ops = [{"op": "REEMPLAZAR_MODELO", "route_model": route, "import_ref": ref}]
        base = DesignVersion.objects.filter(line=linea, estado="VIGENTE").first()
        with transaction.atomic():
            cs = services.crear_changeset(
                linea, autor, "IMPORTADO", ops, base_version=base, refs=refs
            )
            cs = services.enviar_a_revision(cs, cs.version)
        self.stdout.write(f"Cambio {cs.cid} en revisión. La QA la corre el worker.")

    def _aprobar(self, o):
        cs = _cambio(o["cid"])
        services.aprobar(cs, _persona(o["quien"]), cs.version)
        self.stdout.write(f"Cambio {cs.cid} aprobado.")

    def _publicar(self, o):
        cs = _cambio(o["cid"])
        dv = services.publicar(cs, _persona(o["quien"]), cs.version)
        self.stdout.write(f"Publicada la versión {dv.numero} de {cs.line}.")
