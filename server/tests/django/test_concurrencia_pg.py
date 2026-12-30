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
from accounts import bloqueo, registro_libre
from accounts.models import IntentoLogin
from design import services as svc
from design.models import ChangeSet, DesignVersion
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, connections
from jej_kernel import contratos
from projects.models import ProjectParameters
from seguimiento import cronograma as crono
from seguimiento.models import AvanceElemento, CorteAvance, Cronograma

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


# --- encargo 34 (hallazgo 12): verificar o anular mientras se emite un corte --------------------
_CORTE, _DECLARADO, _HOY = dt.date(2026, 12, 18), dt.date(2026, 12, 15), dt.date(2026, 12, 31)
_C3 = contratos.cargar_json(contratos.DIR_FIXTURES / "cronograma" / "avance_esperado_fx.json")


@pytest.fixture
def para_corte(proyecto, linea, autor, revisor, coordinador, dv1):
    par = ProjectParameters.objects.get(project=proyecto, estado="VIGENTE")
    par.datos["parametros"].update(_C3["entradas"]["parametros"])
    par.save()
    cron = crono.importar_cronograma(proyecto, coordinador, _CSV, "x.csv", es_fixture=True)
    av = crono.declarar_avance(proyecto, autor, linea, "FX-L1-S01", True, _DECLARADO, hoy=_HOY)
    return proyecto, linea, cron, coordinador, revisor, av


def _cruzar_con_emision(para_corte, accion, monkeypatch):
    """La acción queda sin confirmar, con su hora ya tomada, mientras otro hilo intenta emitir."""
    proyecto, linea, cron, coordinador, revisor, av = para_corte
    escrito, emitido = threading.Event(), threading.Event()
    original = crono.audit.registrar

    def registrar(evento, *args, **kwargs):
        salida = original(evento, *args, **kwargs)
        if evento in ("AVANCE_VERIFICADO", "AVANCE_ANULADO"):
            escrito.set()
            emitido.wait(3)  # con el bloqueo, la emisión espera aquí y no alcanza a avisar
        return salida

    monkeypatch.setattr(crono.audit, "registrar", registrar)

    def actuar():
        if accion == "verificar":
            return crono.verificar_avance(av, revisor, dt.date(2026, 12, 16), hoy=_HOY)
        return crono.anular_avance(av, coordinador, "FIXTURE")

    def emitir():
        assert escrito.wait(30)
        corte = crono.emitir_corte(proyecto, coordinador, linea, cron, _CORTE, hoy=_HOY)
        emitido.set()
        return corte

    resultados = _en_paralelo(actuar, emitir)
    assert not any(isinstance(x, Exception) for x in resultados), resultados
    return crono.auditar_corte(CorteAvance.objects.get())


@pytest.mark.parametrize("accion", ["verificar", "anular"])
def test_un_corte_emitido_durante_la_accion_sigue_auditando(para_corte, accion, monkeypatch):
    assert _cruzar_con_emision(para_corte, accion, monkeypatch)


@pytest.mark.parametrize("accion", ["verificar", "anular"])
def test_control_negativo_sin_bloqueo_el_corte_no_audita(para_corte, accion, monkeypatch):
    monkeypatch.setattr(crono, "_bloquear_linea", lambda line: None)
    assert not _cruzar_con_emision(para_corte, accion, monkeypatch)


# --- encargo 34 (hallazgo 13b): un ingreso correcto borra el contador que otro está por bloquear
def _ingreso_cruzado(monkeypatch):
    IntentoLogin.objects.create(clave="fx-carrera")
    leida, borrada = threading.Event(), threading.Event()
    original = IntentoLogin.objects.get_or_create

    def leer_y_esperar(**kwargs):
        resultado = original(**kwargs)
        if not leida.is_set():
            leida.set()
            assert borrada.wait(30)
        return resultado

    monkeypatch.setattr(IntentoLogin.objects, "get_or_create", leer_y_esperar)

    def borrar():
        assert leida.wait(30)
        bloqueo.registrar_exito("fx-carrera")
        borrada.set()

    return _en_paralelo(lambda: bloqueo.reservar_intento("fx-carrera"), borrar)[0]


def test_reservar_intento_reintenta_si_le_borran_la_fila(monkeypatch):
    assert _ingreso_cruzado(monkeypatch) is True


def test_control_negativo_sin_reintento_se_pierde_el_intento(monkeypatch):
    monkeypatch.setattr(bloqueo, "_INTENTOS_DE_FILA", 1)
    assert _ingreso_cruzado(monkeypatch) is False


# --- encargo 62: dos registros a la vez con un solo cupo -----------------------------------------


def test_un_solo_cupo_de_registro_crea_una_cuenta(settings):
    settings.REGISTRO_LIBRE = True
    settings.REGISTRO_DOMINIO = "oficina.invalid"
    settings.REGISTRO_MAX_PENDIENTES = 1
    clave = "frase FIXTURE de registro 62"
    r = _en_paralelo(
        *[
            lambda n=n: registro_libre.registrar(
                "Persona FIXTURE", f"fx-pg{n}@oficina.invalid", f"fx-pg{n}", clave, f"203.0.113.{n}"
            )
            for n in (1, 2)
        ]
    )
    assert sum(isinstance(x, registro_libre.NoDisponible) for x in r) == 1, r
    assert registro_libre.pendientes().count() == 1, r


def test_el_mismo_correo_a_la_vez_crea_una_cuenta(settings):
    settings.REGISTRO_LIBRE = True
    settings.REGISTRO_DOMINIO = "oficina.invalid"
    settings.REGISTRO_MAX_PENDIENTES = 20
    clave = "frase FIXTURE de registro 62"
    r = _en_paralelo(
        *[
            lambda n=n: registro_libre.registrar(
                "Persona FIXTURE", "ana@oficina.invalid", f"fx-co{n}", clave, f"203.0.113.{n}"
            )
            for n in (1, 2)
        ]
    )
    assert sum(isinstance(x, ValidationError) for x in r) == 1, r
    assert registro_libre.pendientes().count() == 1, r
