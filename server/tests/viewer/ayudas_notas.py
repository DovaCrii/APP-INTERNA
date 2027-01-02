"""Mundo FIXTURE para las notas (ADR 0057): dos revisores, una nube y un modelo, y sus pedidos."""

from __future__ import annotations

import json
import uuid

from accounts.models import Membership
from visor import emisiones, notas, publicacion

from tests.django.test_visor_publicar import _armar
from tests.viewer.ayudas import armar_mundo, persona

GID = "FIXTURE0000000000000B1"
GID_REPETIDO = "FIXTURE0000000000000B3"


def armar_notas(tmp_path, settings) -> dict:
    m = armar_mundo(tmp_path, settings)
    m["revisor_b"] = persona("fx-revisor-b", m["project"], "REVISOR")
    m["mandante"] = persona("fx-mandante", m["project"], "CLIENTE_OBSERVADOR")
    return m


def membresia(mundo, usuario) -> Membership:
    return Membership.objects.get(user=usuario, project=mundo["project"])


def emitir(mundo, paquete=None, *usuarios):
    return emisiones.emitir(
        paquete or mundo["paquete"],
        mundo["publicador"],
        [membresia(mundo, u) for u in (usuarios or (mundo["revisor"],))],
    )


def nueva_version(mundo, nombre="Patio norte", origen=None, tipo="NUBE", **contenidos):
    def cambiar(m):
        if origen is not None:
            m["origen_local_m"] = origen

    marca = uuid.uuid4().hex
    carpeta = _armar(mundo["tmp"] / f"o-{marca}", tipo, cambiar=cambiar, **contenidos)
    return publicacion.publicar(
        mundo["project"], mundo["publicador"], carpeta, mundo["carpeta"], nombre,
        nueva_version=nombre == "Patio norte",
    )  # fmt: skip


def elementos(*gids) -> bytes:
    return json.dumps(
        {
            "schema": "jej.viewer-ifc-elements/1",
            "clase": "INDICE",
            "elementos": [
                {"numero": i, "global_id": g, "clase_ifc": "IfcWall", "nombre": f"Muro FIXTURE {i}"}
                for i, g in enumerate(gids)
            ],
        }
    ).encode()


def modelo(mundo):
    return nueva_version(
        mundo, "Modelo FX", tipo="IFC",
        elementos__json=elementos(GID, GID_REPETIDO, GID_REPETIDO),
    )  # fmt: skip


def pedido(texto="Nota FIXTURE", enviar=True, ancla=None, **extra) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "texto": texto,
        "ancla": ancla or {"tipo": "PUNTO", "punto_local_m": [1.25, 2.5, 0.75]},
        "vista": {"posicion_local_m": [5, 5, 5], "mira_local_m": [1, 2, 0], "paralela": False},
        "enviar": enviar,
        **extra,
    }


def crear(mundo, usuario, paquete=None, **kwargs):
    nota, _ = notas.crear(
        paquete or mundo["paquete"], membresia(mundo, usuario), usuario, pedido(**kwargs)
    )
    return nota


def actuar(mundo, usuario, nota, accion, paquete=None, **extra):
    extra.setdefault("rev", nota.rev)
    return notas.actuar(
        paquete or nota.paquete, membresia(mundo, usuario), usuario, nota.uuid, accion, extra
    )


def textos(mundo, usuario, paquete=None) -> list[str]:
    return sorted(
        n.documento["texto"]
        for n in notas.visibles(paquete or mundo["paquete"], membresia(mundo, usuario))
    )
