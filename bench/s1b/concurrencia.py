"""Concurrencia de los servicios de design con transacciones reales (no :memory: ni test wrapper).

Dos actores simultáneos sobre el mismo ChangeSet (o la misma línea); se comprueban invariantes.
Dos modos: «natural» (sin tocar nada) y «ventana» (se inyecta una espera de 50 ms en
design.services._transicionar, solo desde este arnés, para que ambos actores hayan leído antes de
que cualquiera escriba: es el peor caso de la carrera lectura-escritura).

Uso: python concurrencia.py sqlite_immediate|sqlite_deferred|pg [intentos]
Escribe resultados/concurrencia_<motor>.json
"""

import collections
import json
import os
import sys
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
motor = sys.argv[1] if len(sys.argv) > 1 else "sqlite_immediate"
INTENTOS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
os.environ["S1B_CONC"] = motor
os.environ["DJANGO_SETTINGS_MODULE"] = "settings_conc"
for ruta in (AQUI, RAIZ / "server", RAIZ / "worker"):
    sys.path.insert(0, str(ruta))

import django  # noqa: E402

django.setup()

import pg  # noqa: E402
from accounts.models import Membership, User  # noqa: E402
from core.models import AuditEvent  # noqa: E402
from design import services as svc  # noqa: E402
from design.models import ChangeSet, DesignVersion, Line  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402
from projects.models import GeoReference, Project, ProjectParameters  # noqa: E402
from tests.kernel import helpers as h  # noqa: E402

_ORIGINAL_TRANSICIONAR = svc._transicionar
ESPERA_VENTANA = 0.05


def preparar_bd():
    if motor == "pg":
        pg.arrancar()
        adm = pg.conectar()
        adm.execute("DROP DATABASE IF EXISTS s1b_conc WITH (FORCE)")
        adm.execute("CREATE DATABASE s1b_conc")
        adm.close()
    else:
        ruta = AQUI / ".datos" / "conc" / f"{motor}.sqlite3"
        for suf in ("", "-wal", "-shm"):
            Path(str(ruta) + suf).unlink(missing_ok=True)
    call_command("migrate", verbosity=0)


def op_importar():
    return [{"op": "REEMPLAZAR_MODELO", "route_model": h.route_v1(), "import_ref": "fixture:v1"}]


def op_editar(valor):
    return [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": valor}]


class Mundo:
    def __init__(self):
        self.proyecto = Project.objects.create(codigo="FX-PROY", nombre="Proyecto fixture")
        GeoReference.objects.create(
            project=self.proyecto, gid="FX-GEO-1", datos=h.cargar("georef_fx.json")
        )
        ProjectParameters.objects.create(
            project=self.proyecto, version=1, estado="VIGENTE", datos=h.cargar("parametros_fx.json")
        )
        self.autor = self._usuario("autor", "MODELADOR")
        self.revisor = self._usuario("revisor", "REVISOR")
        self.coord = self._usuario("coord", "COORDINADOR")
        self.n = 0

    def _usuario(self, nombre, rol):
        u = User.objects.create_user(nombre, password="x")
        Membership.objects.create(user=u, project=self.proyecto, rol=rol)
        return u

    def linea(self):
        self.n += 1
        return Line.objects.create(
            project=self.proyecto, codigo=f"L{self.n:05d}", dueno="PLATAFORMA"
        )

    def cs_en_revision(self, linea, tipo="IMPORTADO", ops=None, base=None):
        cs = svc.crear_changeset(linea, self.autor, tipo, ops or op_importar(), base_version=base)
        cs = svc.enviar_a_revision(cs, 1)
        cs.refresh_from_db()  # la QA corre en on_commit, después de que retorna el servicio
        assert cs.qa_informe and cs.qa_informe["publicable"], (
            "la QA del fixture debe ser publicable"
        )
        return cs

    def cs_aprobado(self, linea, **kw):
        cs = self.cs_en_revision(linea, **kw)
        return svc.aprobar(cs, self.revisor, cs.version)


def carrera(acciones):
    """Ejecuta las acciones en hilos con una barrera; devuelve [(ok, valor|(clase, mensaje))]."""
    barrera = threading.Barrier(len(acciones))
    res = [None] * len(acciones)

    def hilo(i, accion):
        try:
            barrera.wait(10)
            res[i] = (True, accion())
        except Exception as e:  # noqa: BLE001
            res[i] = (False, (type(e).__name__, str(e)[:90]))
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i, a)) for i, a in enumerate(acciones)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(60)
    return res


def auditoria(acciones, cid):
    return AuditEvent.objects.filter(accion__in=acciones, objeto_id=cid).count()


def esc_aprobar_aprobar(w):
    cs = w.cs_en_revision(w.linea())
    v = cs.version
    res = carrera(
        [
            lambda: svc.aprobar(ChangeSet.objects.get(pk=cs.pk), w.revisor, v),
            lambda: svc.aprobar(ChangeSet.objects.get(pk=cs.pk), w.coord, v),
        ]
    )
    fin = ChangeSet.objects.get(pk=cs.pk)
    ok = (
        sum(r[0] for r in res) == 1
        and fin.estado == "APROBADO"
        and fin.version == v + 1
        and auditoria(["CHANGESET_APROBADO"], cs.cid) == 1
    )
    return ok, res


def esc_aprobar_rechazar(w):
    cs = w.cs_en_revision(w.linea())
    v = cs.version
    res = carrera(
        [
            lambda: svc.aprobar(ChangeSet.objects.get(pk=cs.pk), w.revisor, v),
            lambda: svc.rechazar(ChangeSet.objects.get(pk=cs.pk), w.coord, "no", v),
        ]
    )
    fin = ChangeSet.objects.get(pk=cs.pk)
    ganador = [i for i, r in enumerate(res) if r[0]]
    ok = (
        len(ganador) == 1
        and fin.estado == ("APROBADO" if ganador == [0] else "RECHAZADO")
        and fin.version == v + 1
        and auditoria(["CHANGESET_APROBADO", "CHANGESET_RECHAZADO"], cs.cid) == 1
    )
    return ok, res


def esc_publicar_publicar(w):
    linea = w.linea()
    cs = w.cs_aprobado(linea)
    v = cs.version
    res = carrera(
        [
            lambda: svc.publicar(ChangeSet.objects.get(pk=cs.pk), w.coord, v),
            lambda: svc.publicar(ChangeSet.objects.get(pk=cs.pk), w.revisor, v),
        ]
    )
    fin = ChangeSet.objects.get(pk=cs.pk)
    ok = (
        sum(r[0] for r in res) == 1
        and DesignVersion.objects.filter(line=linea).count() == 1
        and fin.estado == "PUBLICADO"
        and auditoria(["DESIGNVERSION_PUBLICADA"], f"{linea.codigo}-v1") == 1
    )
    return ok, res


def esc_publicar_dos_cs_misma_base(w):
    linea = w.linea()
    cs0 = w.cs_aprobado(linea)
    dv1 = svc.publicar(cs0, w.coord, cs0.version)
    a = w.cs_aprobado(linea, tipo="EDITADO", ops=op_editar(99.65), base=dv1)
    b = w.cs_aprobado(linea, tipo="EDITADO", ops=op_editar(99.66), base=dv1)
    res = carrera(
        [
            lambda: svc.publicar(ChangeSet.objects.get(pk=a.pk), w.coord, a.version),
            lambda: svc.publicar(ChangeSet.objects.get(pk=b.pk), w.revisor, b.version),
        ]
    )
    dvs = list(DesignVersion.objects.filter(line=linea).order_by("numero"))
    ok = (
        sum(r[0] for r in res) == 1
        and [d.numero for d in dvs] == [1, 2]
        and sum(d.estado == "VIGENTE" for d in dvs) == 1
        and dvs[-1].estado == "VIGENTE"
    )
    return ok, res


def esc_crear_crear(w):
    linea = w.linea()
    res = carrera(
        [
            lambda: svc.crear_changeset(linea, w.autor, "IMPORTADO", op_importar()).cid,
            lambda: svc.crear_changeset(linea, w.autor, "IMPORTADO", op_importar()).cid,
        ]
    )
    cids = [r[1] for r in res if r[0]]
    linea.refresh_from_db()
    ok = len(cids) == 2 and len(set(cids)) == 2 and linea.contador_cs == 2
    return ok, res


ESCENARIOS = {
    "aprobar x aprobar (mismo ChangeSet): gana exactamente uno": esc_aprobar_aprobar,
    "aprobar x rechazar (mismo ChangeSet): gana exactamente uno": esc_aprobar_rechazar,
    "publicar x publicar (mismo ChangeSet): gana exactamente uno": esc_publicar_publicar,
    "publicar dos ChangeSets distintos con la misma base: gana exactamente uno": (
        esc_publicar_dos_cs_misma_base
    ),
    "crear x crear (misma línea): ambos crean, cid distintos": esc_crear_crear,
}


def ventana(activa: bool):
    if not activa:
        svc._transicionar = _ORIGINAL_TRANSICIONAR
        return

    def lenta(*a, **k):
        time.sleep(ESPERA_VENTANA)
        return _ORIGINAL_TRANSICIONAR(*a, **k)

    svc._transicionar = lenta


def main():
    preparar_bd()
    w = Mundo()
    salida = {"motor": motor, "intentos": INTENTOS, "escenarios": []}
    for modo in ("natural", "ventana"):
        ventana(modo == "ventana")
        for nombre, f in ESCENARIOS.items():
            ok_n = 0
            perdedores = collections.Counter()
            ganadores = collections.Counter()
            fallos = []
            for _ in range(INTENTOS):
                ok, res = f(w)
                ok_n += ok
                ganadores[sum(r[0] for r in res)] += 1
                for r in res:
                    if not r[0]:
                        perdedores[r[1][0]] += 1
                if not ok and len(fallos) < 3:
                    fallos.append([[r[0], r[1] if not r[0] else str(r[1])[:60]] for r in res])
            fila = {
                "modo": modo,
                "escenario": nombre,
                "invariante_ok": ok_n,
                "intentos": INTENTOS,
                "ganadores": {str(k): v for k, v in sorted(ganadores.items())},
                "errores_del_perdedor": dict(perdedores),
                "ejemplos_de_fallo": fallos,
            }
            salida["escenarios"].append(fila)
            print(f"{motor} {modo} | {nombre[:60]} | {ok_n}/{INTENTOS} | {dict(perdedores)}")
    ventana(False)
    destino = AQUI / "resultados" / f"concurrencia_{motor}.json"
    destino.write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")
    if motor == "pg":
        pg.parar()


main()
