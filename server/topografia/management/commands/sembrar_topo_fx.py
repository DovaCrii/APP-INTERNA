"""Siembra datos FIXTURE de Topografía para desarrollo, pruebas y capturas (ADR 0035, T5).

Todo pasa por `topografia.servicios`: este comando NUNCA escribe `estado` de marcos ni de derivados a mano
(el estado de georreferencia es la salida de `derivar_estado`; el del derivado lo informa
`registrar_resultado_job`). Todo lo sembrado lleva `es_fixture=True` y fuentes que dicen FIXTURE; ninguna
tolerancia tiene valor por defecto propio: los números salen de `contracts/fixtures/georref/vinculo_fx.json`
y, si el documento no trae la fuente, el comando se detiene sin sembrar nada.

Idempotente: lo ya sembrado (mismo proyecto y SHA) se reutiliza y no se vuelve a escribir.
"""

from __future__ import annotations

import hashlib

from accounts.models import Membership, User
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from jej_kernel import contratos
from projects.models import Project

from topografia import servicios as svc
from topografia.models import Levantamiento

CODIGO_PROYECTO = "FX-P1"
FUENTE = "FIXTURE: dato sintético sembrado por sembrar_topo_fx"
EPSG_FX = 987654  # FIXTURE: código sintético, no es un EPSG real
EPSG_CABECERA_FX = 987655  # FIXTURE: lo que «trae el archivo»; jamás se muestra antes de declarar

#: (nombre de usuario FIXTURE, rol). Sin contraseña utilizable: las sesiones de prueba se crean sin credenciales.
USUARIOS = (
    ("fx-coordinador", "COORDINADOR"),
    ("fx-topografo", "TOPOGRAFO"),
    ("fx-revisor", "REVISOR"),
    ("fx-mandante", "CLIENTE_OBSERVADOR"),
)


def sha_fx(clave: str) -> str:
    return hashlib.sha256(f"FIXTURE:topo:{clave}".encode()).hexdigest()


def _vinculo_fx() -> dict:
    return contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "vinculo_fx.json")


def _tolerancias(doc: dict) -> dict:
    """Valores del documento FIXTURE; sin valor o sin fuente no se inventa nada."""
    salida = {}
    for clave in ("residuo_2d_mm", "residuo_h_mm"):
        t = (doc.get("tolerancias") or {}).get(clave) or {}
        if t.get("valor") is None or not t.get("fuente"):
            raise CommandError(
                f"La tolerancia {clave} del documento FIXTURE no trae valor y fuente."
            )
        salida[clave] = {"valor": t["valor"], "fuente": f"{FUENTE} (tolerancia)"}
    return salida


def _puntos(doc: dict) -> list[dict]:
    """4 puntos: 3 de AJUSTE y 1 de COMPROBACIÓN independiente."""
    elegidos = [p for p in doc["puntos"] if p["uso"] == "AJUSTE"][:3]
    elegidos += [p for p in doc["puntos"] if p["uso"] == "COMPROBACION"][:1]
    if len(elegidos) != 4:
        raise CommandError("El documento FIXTURE no trae 3 puntos de ajuste y 1 de comprobación.")
    return [
        {
            "id": p["id"],
            "uso": p["uso"],
            "origen_m": p["origen_m"],
            "destino_m": p["destino_m"],
            "fuente": FUENTE,
        }
        for p in elegidos
    ]


def _obtener(project, usuario, *, nombre, tipo, clave, cabecera=None):
    sha = sha_fx(clave)
    existente = Levantamiento.objects.filter(project=project, sha256=sha).first()
    if existente is not None:
        return existente, False
    lev, _ = svc.registrar_levantamiento(
        project, usuario, nombre=nombre, tipo=tipo, sha256=sha, cabecera=cabecera, es_fixture=True
    )
    return lev, True


class Command(BaseCommand):
    help = "Siembra 2 levantamientos FIXTURE, 1 vínculo de 4 puntos y derivados en los 4 estados (solo por servicios)."

    @transaction.atomic
    def handle(self, *args, **opciones):
        if not getattr(settings, "SIEMBRA_FX", False):
            raise CommandError("sembrar_topo_fx solo corre con SIEMBRA_FX (desarrollo y pruebas).")
        doc = _vinculo_fx()
        tolerancias, puntos = _tolerancias(doc), _puntos(doc)
        proyecto, _ = Project.objects.get_or_create(
            codigo=CODIGO_PROYECTO, defaults={"nombre": "Proyecto FIXTURE de topografía"}
        )
        usuarios = {}
        for nombre, rol in USUARIOS:
            tipo = User.EXTERNO if rol == "CLIENTE_OBSERVADOR" else User.INTERNO
            u, nuevo = User.objects.get_or_create(username=nombre, defaults={"tipo": tipo})
            if nuevo:
                u.set_unusable_password()
                u.save()
            Membership.objects.get_or_create(user=u, project=proyecto, defaults={"rol": rol})
            usuarios[rol] = u
        coord = usuarios["COORDINADOR"]

        # destino: caso A con un código FIXTURE (la persona lo escribe; la cabecera no se usa para precargarlo)
        destino, nuevo_d = _obtener(
            proyecto, coord, nombre="Ortomosaico FX acceso", tipo="GEOTIFF", clave="ortomosaico",
            cabecera={"crs_declarado": {"epsg": EPSG_CABECERA_FX}},
        )  # fmt: skip
        if nuevo_d:
            svc.declarar(
                destino, coord, caso="A", unidades_lineales={"valor": "m", "fuente": FUENTE},
                documento=f"{FUENTE} (carta de declaración)", epsg=EPSG_FX,
                wkt="FIXTURE: CRS sintético", crs_fuente=FUENTE,
                vertical={"descripcion": "FIXTURE: datum vertical sintético", "fuente": FUENTE},
                confirmar=True,
            )  # fmt: skip

        # origen: caso C (local de obra), vinculado al destino con 3 puntos de ajuste y 1 de comprobación
        origen, nuevo_o = _obtener(
            proyecto, coord, nombre="Nube FX patio norte", tipo="COPC", clave="nube-patio-norte"
        )
        if nuevo_o:
            svc.declarar(
                origen, coord, caso="C", unidades_lineales={"valor": "m", "fuente": FUENTE},
                documento=f"{FUENTE} (plano local)",
                sistema_local={"nombre": "Local de obra FX (FIXTURE)", "fuente": FUENTE},
                crs_fuente=FUENTE, confirmar=True,
            )  # fmt: skip
            svc.vincular(
                svc.vigente(origen), svc.vigente(destino), coord,
                puntos=puntos, tolerancias=tolerancias, confirmar=True,
            )  # fmt: skip

        # derivados en los 4 estados, solo con el servicio de job (el estado de georreferencia no se toca)
        if not origen.derivados.exists():
            casos = (
                ("COPC", "PENDIENTE", "", ""),
                ("MDT_COG", "EN_CURSO", "", ""),
                ("CURVAS", "TERMINADO", sha_fx("curvas"), ""),
                ("VOLUMEN", "FALLIDO", "", "FIXTURE: falla sintética del job"),
            )
            for tipo, estado, sha, detalle in casos:
                d = svc.solicitar_derivado(origen, coord, tipo)
                if estado != "PENDIENTE":
                    svc.registrar_resultado_job(d, estado, sha, detalle)

        self.stdout.write(
            f"sembrar_topo_fx: proyecto {proyecto.codigo}; levantamientos: "
            f"{Levantamiento.objects.filter(project=proyecto).count()}; "
            f"nuevos en esta corrida: {int(nuevo_d) + int(nuevo_o)}"
        )
