"""Concurrencia de `design.services.publicar` en PostgreSQL (defecto abierto de S1b).

Dos hilos publican ChangeSets distintos sobre la misma base. Con el bloqueo de la línea, el perdedor
recibe `BaseDesactualizada` limpia (sin IntegrityError como causa). CONTROL NEGATIVO: sin el bloqueo
(y forzando que ambos lean la versión vigente antes de escribir) el perdedor choca contra las
restricciones únicas, es decir, la condición de carrera es real y el bloqueo es lo que la evita.

Marca `pg`: se omite limpiamente si el motor de pruebas no es PostgreSQL (`JEJ_DB_ENGINE`).
"""

import datetime as dt
import threading
import time

import pytest
from design import services as svc
from design.models import ChangeSet, DesignVersion
from django.db import IntegrityError, connection, connections
from jej_kernel import contratos
from seguimiento import cronograma as crono
from seguimiento.models import AvanceElemento, Cronograma

from tests.django.test_design import _cs_importado

pytestmark = [
    pytest.mark.pg,
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="requiere PostgreSQL (JEJ_DB_ENGINE=postgresql)"
    ),
]


def _preparar(linea, autor, revisor):
    cs1 = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs1 = svc.aprobar(cs1, revisor, cs1.version)
    dv1 = svc.publicar(cs1, revisor, cs1.version)
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    pks = []
    for _ in range(2):
        cs = svc.crear_changeset(linea, autor, "EDITADO", ops, base_version=dv1)
        cs = svc.enviar_a_revision(cs, 1)
        svc.aprobar(cs, revisor, cs.version)
        pks.append(cs.pk)
    return pks


def _publicar_en_paralelo(pks, revisor):
    resultados = [None, None]

    def hilo(i):
        try:
            cs = ChangeSet.objects.get(pk=pks[i])
            resultados[i] = svc.publicar(cs, revisor, cs.version)
        except Exception as e:  # noqa: BLE001
            resultados[i] = e
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i,)) for i in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=60)
        assert not t.is_alive(), "un hilo quedó colgado"
    return resultados


def test_publicar_simultaneo_da_base_desactualizada(linea, autor, revisor):
    pks = _preparar(linea, autor, revisor)
    r = _publicar_en_paralelo(pks, revisor)
    ganadores = [x for x in r if isinstance(x, DesignVersion)]
    perdedores = [x for x in r if isinstance(x, Exception)]
    assert len(ganadores) == 1, r
    assert len(perdedores) == 1, r
    assert isinstance(perdedores[0], svc.BaseDesactualizada)
    assert (
        perdedores[0].__cause__ is None
    )  # salió de la verificación, no del IntegrityError residual
    assert DesignVersion.objects.filter(line=linea, estado="VIGENTE").count() == 1
    assert DesignVersion.objects.filter(line=linea).count() == 2


def _declarar_en_paralelo(linea, autor):
    resultados = [None, None]
    fecha = dt.date(2026, 12, 1)
    salida = threading.Barrier(2, timeout=30)

    def hilo(i):
        try:
            salida.wait()
            resultados[i] = crono.declarar_tramos(
                linea.project, autor, linea, ["FX-L1-S01"], True, fecha, hoy=fecha
            )
        except Exception as e:  # noqa: BLE001
            resultados[i] = e
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i,)) for i in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=60)
        assert not t.is_alive(), "un hilo quedó colgado"
    return resultados


def test_declarar_dos_veces_a_la_vez_deja_una_fila(linea, autor, revisor, dv1, monkeypatch):
    """Encargo 32: el bloqueo de la línea hace que la segunda declaración se vea como «sin cambio».

    La pausa tras leer los estados ensancha la ventana: sin bloqueo, ambos leerían «sin declarar».
    """
    original = crono.estados_declarados

    def leer_y_esperar(*args):
        estados = original(*args)
        time.sleep(0.5)
        return estados

    monkeypatch.setattr(crono, "estados_declarados", leer_y_esperar)
    resultados = _declarar_en_paralelo(linea, autor)
    assert AvanceElemento.objects.filter(line=linea).count() == 1, resultados
    assert sum(isinstance(x, crono.SinCambio) for x in resultados) == 1, resultados


def test_control_negativo_declarar_sin_bloqueo_deja_dos_filas(
    linea, autor, revisor, dv1, monkeypatch
):
    original = crono.estados_declarados
    leidos = threading.Barrier(2, timeout=30)

    def leer_y_esperar(*args):
        estados = original(*args)
        leidos.wait()
        return estados

    monkeypatch.setattr(crono, "_bloquear_linea", lambda line: None)
    monkeypatch.setattr(crono, "estados_declarados", leer_y_esperar)
    resultados = _declarar_en_paralelo(linea, autor)
    assert AvanceElemento.objects.filter(line=linea).count() == 2, resultados


def test_control_negativo_sin_bloqueo_hay_integrity_error(linea, autor, revisor, monkeypatch):
    """Sin `_bloquear_linea` y con ambos hilos leyendo antes de escribir, la carrera ocurre."""
    pks = _preparar(linea, autor, revisor)
    barrera = threading.Barrier(2, timeout=30)
    monkeypatch.setattr(svc, "_bloquear_linea", lambda line_id: barrera.wait())
    r = _publicar_en_paralelo(pks, revisor)
    perdedores = [x for x in r if isinstance(x, Exception)]
    assert len([x for x in r if isinstance(x, DesignVersion)]) == 1, r
    assert len(perdedores) == 1, r
    # La traducción residual a BaseDesactualizada conserva el IntegrityError como causa.
    assert isinstance(perdedores[0], svc.BaseDesactualizada)
    assert isinstance(perdedores[0].__cause__, IntegrityError)


# --- encargo 34 (hallazgo 13a): dos importaciones de cronograma a la vez ------------------------
_CSV = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")


def _en_paralelo(*tareas):
    """Corre cada tarea en su hilo y devuelve resultado o excepción, en orden."""
    resultados = [None] * len(tareas)
    salida = threading.Barrier(len(tareas), timeout=30)

    def hilo(i):
        try:
            salida.wait()
            resultados[i] = tareas[i]()
        except Exception as e:  # noqa: BLE001
            resultados[i] = e
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i,)) for i in range(len(tareas))]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=60)
        assert not t.is_alive(), "un hilo quedó colgado"
    return resultados


def _importar_dos(proyecto, coordinador):
    csvs = (_CSV, _CSV.replace("Montaje tramo A", "Montaje A bis"))
    return _en_paralelo(
        *[
            lambda texto=texto: crono.importar_cronograma(proyecto, coordinador, texto, "x.csv")
            for texto in csvs
        ]
    )


def test_dos_importaciones_a_la_vez_quedan_en_versiones_1_y_2(proyecto, coordinador, monkeypatch):
    original = crono._siguiente_version

    def leer_y_esperar(project):
        version = original(project)
        time.sleep(0.5)
        return version

    monkeypatch.setattr(crono, "_siguiente_version", leer_y_esperar)
    resultados = _importar_dos(proyecto, coordinador)
    assert all(isinstance(x, Cronograma) for x in resultados), resultados
    assert sorted(Cronograma.objects.values_list("version", flat=True)) == [1, 2]


def test_control_negativo_importar_sin_bloqueo_choca_en_la_version(
    proyecto, coordinador, monkeypatch
):
    original = crono._siguiente_version
    leidos = threading.Barrier(2, timeout=30)

    def leer_y_esperar(project):
        version = original(project)
        leidos.wait()
        return version

    monkeypatch.setattr(crono, "_bloquear_proyecto", lambda project: None)
    monkeypatch.setattr(crono, "_siguiente_version", leer_y_esperar)
    resultados = _importar_dos(proyecto, coordinador)
    assert sum(isinstance(x, IntegrityError) for x in resultados) == 1, resultados
