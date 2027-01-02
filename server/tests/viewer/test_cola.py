"""Cola de las cargas web (encargo 66, T7; ADR 0055). Solo datos FIXTURE.

El conversor se suplanta: se deja en `CONVERSION/<id>/` lo que él escribiría. La conversión real tiene sus
pruebas en `tests/topo/test_conversor.py`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from accounts.models import Membership
from core.models import AuditEvent
from django.core.management import CommandError, call_command
from django.utils import timezone
from visor import cargas, cola
from visor.models import Carga, PaqueteVisor

from tests.django.test_visor_publicar import _armar
from tests.viewer.ayudas import armar_mundo, cliente
from tests.viewer.test_cargas import contenido, nueva, subir, url


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    return armar_mundo(tmp_path, settings)


def en_cola(mundo, datos=None, **cambios) -> Carga:
    datos = datos or contenido(1500)
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos, **cambios)
    subir(c, mundo, ident, datos)
    assert c.post(url("terminar", mundo, ident)).status_code == 200
    return Carga.objects.get(uuid=ident)


def convertir(carga, settings, *, resultado=None, **manifiesto):
    """Lo que dejaría el conversor."""
    trabajo = settings.CONVERSION_DIR / str(carga.uuid)

    def cambiar(m):
        m.update({"id": f"CARGA-{str(carga.uuid).upper()}", **manifiesto})

    if resultado is None:
        _armar(trabajo / "paquete", cambiar=cambiar)
    trabajo.mkdir(parents=True, exist_ok=True)
    datos = resultado or {"ok": True, "codigo": "OK", "detalle": ""}
    (trabajo / "resultado.json").write_text(json.dumps(datos), encoding="utf-8")


def publicada(mundo, settings, **cambios) -> Carga:
    carga = en_cola(mundo, **cambios)
    cola.pasada()
    convertir(carga, settings)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "PUBLICADA", carga.motivo
    return carga


@pytest.mark.parametrize(
    ("nombre", "base"), [(".oculto", "_.oculto"), ("..x", "_..x"), ("CON", "_CON"), ("a.b", "a.b")]
)
def test_el_nombre_en_windows_no_empieza_con_punto(nombre, base):
    carga = SimpleNamespace(
        nombre=nombre,
        uuid="0" * 8,
        paquete=SimpleNamespace(version=2),
        archivos=SimpleNamespace(get=lambda: SimpleNamespace(ruta="original.laz")),
    )
    assert cola._nombre_windows(carga) == f"{base}_v2_00000000.laz"


def orden_de(carga, settings):
    return settings.CARGAS_DIR / "ordenes" / f"{carga.uuid}.json"


def pendiente_de(carga, settings):
    return settings.CARGAS_DIR / "copia" / "pendientes" / f"{carga.uuid}.json"


def confirmar(settings, nombre, texto):
    carpeta = settings.CARGAS_DIR / "copia" / "confirmadas"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / nombre).write_text(texto, encoding="ascii", newline="")


def test_de_punta_a_punta_deja_una_version_por_emitir(mundo, settings):
    datos = contenido(1500)
    carga = en_cola(mundo, datos)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "CONVIRTIENDO"
    orden = json.loads(orden_de(carga, settings).read_text("utf-8"))
    assert orden == {
        "id": str(carga.uuid), "tipo": "NUBE", "archivo": "original.laz", "es_fixture": True,
        "id_paquete": f"CARGA-{str(carga.uuid).upper()}", "nombre_origen": "patio.laz",
        "max_puntos": 1_000_000,
        "unidad": {"nombre": "metro", "factor_a_m": 1.0, "fuente": "FIXTURE"},
    }  # fmt: skip
    original = cargas.originales(carga) / "original.laz"
    assert (
        original.read_bytes() == datos
        and carga.original_sha256 == hashlib.sha256(datos).hexdigest()
    )
    (settings.CONVERSION_DIR / str(carga.uuid)).mkdir(parents=True)
    (settings.CONVERSION_DIR / str(carga.uuid) / "avance.json").write_text('{"etapa":"AJUSTANDO"}')
    cola.pasada()
    carga.refresh_from_db()
    assert carga.etapa == "AJUSTANDO"

    convertir(carga, settings)
    cola.pasada()
    carga.refresh_from_db()
    paquete = carga.paquete
    assert carga.estado == "PUBLICADA" and carga.original_estado == "EN_SERVIDOR"
    assert paquete.archivo.nombre == "Patio sur" and paquete.autor == mundo["publicador"]
    assert not hasattr(paquete, "emision")  # «Por emitir»
    assert not orden_de(carga, settings).exists()
    assert not (settings.CONVERSION_DIR / str(carga.uuid)).exists()
    ficha = json.loads(pendiente_de(carga, settings).read_text("utf-8"))
    assert ficha["sha256"] == carga.original_sha256 and ficha["carpeta"] == "Nubes"
    assert ficha["nombre"] == f"Patio sur_v1_{str(carga.uuid)[:8]}.laz"
    assert original.is_file()  # hasta que haya copia comprobada


def test_dos_colas_no_publican_dos_veces(mundo, settings):
    carga = en_cola(mundo)
    cola.pasada()
    convertir(carga, settings)
    antes = PaqueteVisor.objects.count()
    with cola._unica() as primera:  # otra cola trabajando
        assert primera and cola.pasada() is False
    assert PaqueteVisor.objects.count() == antes
    vieja = Carga.objects.select_related("project", "autor").get(pk=carga.pk)
    cola.pasada()
    vieja.estado = "PUBLICANDO"  # una segunda cola con la fila leída antes
    cola._publicar(vieja)
    cola.pasada()
    assert PaqueteVisor.objects.count() == antes + 1


def test_una_conversion_a_la_vez(mundo, settings):
    primera, segunda = en_cola(mundo), en_cola(mundo, nombre="Otra")
    cola.pasada()
    primera.refresh_from_db()
    segunda.refresh_from_db()
    assert (primera.estado, segunda.estado) == ("CONVIRTIENDO", "EN_COLA")
    convertir(primera, settings)
    cola.pasada()
    segunda.refresh_from_db()
    assert segunda.estado == "CONVIRTIENDO" and orden_de(segunda, settings).exists()


def test_octree_preparado_va_directo_y_no_queda_original(mundo, settings):
    origen = _armar(mundo["tmp"] / "octree")
    archivos = {p.name: p.read_bytes() for p in origen.iterdir()}
    c = cliente(mundo["publicador"])
    ident = nueva(
        c, mundo, b"", tipo="OCTREE",
        archivos=[{"nombre": n, "tamano": len(b)} for n, b in archivos.items()],
    )  # fmt: skip
    for nombre, datos in archivos.items():
        subir(c, mundo, ident, datos, archivo=nombre)
    c.post(url("terminar", mundo, ident))
    cola.pasada()
    carga = Carga.objects.get(uuid=ident)
    assert carga.estado == "PUBLICADA", carga.motivo
    assert carga.original_estado == "" and not cargas.recibiendo(carga).exists()
    assert not pendiente_de(carga, settings).exists()


@pytest.mark.parametrize(
    "cambios", [{"id": "OTRO"}, {"es_fixture": False}], ids=["otro_id", "no_fixture"]
)
def test_paquete_que_no_es_de_la_carga_no_se_publica(mundo, settings, cambios):
    carga = en_cola(mundo)
    cola.pasada()
    convertir(carga, settings, **cambios)
    antes = PaqueteVisor.objects.count()
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO" and PaqueteVisor.objects.count() == antes


@pytest.mark.parametrize("que", ["rol", "cierre"])
def test_sin_permiso_o_con_el_proyecto_cerrado_no_se_publica(mundo, settings, que):
    carga = en_cola(mundo)
    cola.pasada()
    convertir(carga, settings)
    if que == "rol":
        Membership.objects.filter(user=mundo["publicador"]).update(rol="REVISOR")
    else:
        mundo["project"].estado = "CERRADO"
        mundo["project"].save()
    antes = PaqueteVisor.objects.count()
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO" and carga.motivo and PaqueteVisor.objects.count() == antes


def test_falla_con_motivo_sin_rutas_y_reintenta_sin_volver_a_subir(mundo, settings):
    carga = en_cola(mundo)
    cola.pasada()
    detalle = f"no se pudo leer {settings.CARGAS_DIR}/originales/x.laz"
    convertir(carga, settings, resultado={"ok": False, "codigo": "ENTRADA", "detalle": detalle})
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO" and "no se pudo leer" in carga.motivo
    assert str(settings.CARGAS_DIR) not in carga.motivo
    assert (cargas.originales(carga) / "original.laz").is_file()
    r = cliente(mundo["publicador"]).post(url("reintentar", mundo, carga.uuid))
    assert r.status_code == 200
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "CONVIRTIENDO" and orden_de(carga, settings).exists()


def test_cancelar_retira_la_orden_y_borra_lo_recibido(mundo, settings):
    carga = en_cola(mundo)
    cola.pasada()
    assert cliente(mundo["publicador"]).post(url("cancelar", mundo, carga.uuid)).status_code == 200
    cola.pasada()
    assert not orden_de(carga, settings).exists() and not cargas.originales(carga).exists()


def test_vence_lo_abandonado_y_lo_fallido(mundo, settings):
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, contenido(1500))
    cargas_dir = cargas.recibiendo(Carga.objects.get(uuid=ident))
    subir(c, mundo, ident, contenido(1500))
    Carga.objects.update(actualizada=timezone.now() - timedelta(hours=71))
    cola.pasada()
    assert Carga.objects.get().estado == "SUBIENDO"  # control: aún no vence
    Carga.objects.update(actualizada=timezone.now() - timedelta(hours=73))
    cola.pasada()
    assert Carga.objects.get().estado == "VENCIDA" and not cargas_dir.exists()


def test_descartar_una_fallida_libera_la_cuota_y_borra_sus_archivos(mundo, settings):
    base = cargas.uso_proyecto(mundo["project"])
    carga = en_cola(mundo)
    cola.pasada()
    convertir(carga, settings, resultado={"ok": False, "codigo": "INTERNO", "detalle": ""})
    cola.pasada()
    original = cargas.originales(carga)
    assert Carga.objects.get().estado == "FALLO" and original.is_dir()
    assert cargas.uso_proyecto(mundo["project"]) > base
    r = cliente(mundo["publicador"]).post(url("cancelar", mundo, str(carga.uuid)))
    assert r.status_code == 200 and r.json()["estado"] == "CANCELADA"
    assert cargas.uso_proyecto(mundo["project"]) == base
    cola.pasada()
    assert not original.exists()


def _fallo_de_conversion(carga, settings, codigo, detalle="detalle FIXTURE"):
    cola.pasada()
    convertir(carga, settings, resultado={"ok": False, "codigo": codigo, "detalle": detalle})
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO"
    return carga


@pytest.mark.parametrize(
    ("codigo", "motivo"),
    [
        ("CONVERTIDOR", "El convertidor se detuvo."),
        ("MEMORIA", "probablemente faltó memoria"),
        ("INTERNO", "Falló la conversión."),
        ("LECTURA", "probablemente está dañado"),
        ("HUELLA", "no coincide con el original"),
    ],
)
def test_motivo_segun_el_codigo(mundo, settings, codigo, motivo):
    carga = _fallo_de_conversion(en_cola(mundo), settings, codigo)
    assert motivo in carga.motivo
    assert carga.fallos_huella == (1 if codigo == "HUELLA" else 0)


def test_la_huella_que_vuelve_a_fallar_ya_no_se_reintenta(mundo, settings):
    c = cliente(mundo["publicador"])
    carga = _fallo_de_conversion(en_cola(mundo), settings, "HUELLA")
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO" and "Octree preparado" not in carga.motivo  # no reintenta sola
    ruta = url("reintentar", mundo, str(carga.uuid))
    assert c.post(ruta).status_code == 200
    assert AuditEvent.objects.get(accion="CARGA_REINTENTADA").despues == {"fallos_huella": 1}
    carga = _fallo_de_conversion(carga, settings, "HUELLA", "x" * 900)
    assert carga.fallos_huella == 2 and carga.motivo.endswith("«Octree preparado».")
    assert "x. Volvió a fallar" in carga.motivo
    assert c.post(ruta).status_code == 409


def test_vencer_deja_registro(mundo, settings):
    carga = en_cola(mundo)
    Carga.objects.filter(pk=carga.pk).update(
        estado="FALLO", actualizada=timezone.now() - timedelta(hours=73)
    )
    cola.pasada()
    cola.pasada()
    assert Carga.objects.get().estado == "VENCIDA"
    evento = AuditEvent.objects.get(accion="CARGA_VENCIDA")
    assert evento.antes == {"estado": "FALLO"}


def test_una_confirmacion_a_medio_escribir_no_se_borra_y_otra_distinta_deja_atencion(
    mundo, settings
):
    carga = publicada(mundo, settings)
    confirmar(settings, f".{carga.uuid}.parcial", carga.original_sha256[:10])
    cola.pasada()
    carpeta = settings.CARGAS_DIR / "copia" / "confirmadas"
    assert (carpeta / f".{carga.uuid}.parcial").is_file()
    confirmar(settings, str(carga.uuid), "0" * 64)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "ATENCION"
    assert (cargas.originales(carga) / "original.laz").is_file()
    assert json.loads(pendiente_de(carga, settings).read_text("utf-8"))["formato"] == 1


def test_copia_comprobada_borra_el_original_y_baja_la_cuota(mundo, settings):
    carga = publicada(mundo, settings)
    antes = cargas.uso_proyecto(mundo["project"])
    confirmar(settings, str(carga.uuid), carga.original_sha256 + "\n")
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "EN_OFICINA" and carga.original_borrado_en
    assert not cargas.originales(carga).exists() and not pendiente_de(carga, settings).exists()
    assert cargas.uso_proyecto(mundo["project"]) == antes - 1500


def test_con_otro_sha_no_borra_y_una_copia_buena_posterior_si(mundo, settings):
    carga = publicada(mundo, settings)
    confirmar(settings, str(carga.uuid), "0" * 64)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "ATENCION" and cargas.originales(carga).exists()
    assert pendiente_de(carga, settings).exists()
    confirmar(settings, str(carga.uuid), carga.original_sha256)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "EN_OFICINA"


def test_corte_despues_de_confirmar_termina_la_vez_siguiente(mundo, settings):
    carga = publicada(mundo, settings)
    Carga.objects.filter(pk=carga.pk).update(original_estado="CONFIRMADO")
    shutil.rmtree(cargas.originales(carga))  # se alcanzó a borrar, no a anotar
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "EN_OFICINA"


def test_confirmaciones_no_confiables_no_cambian_nada(mundo, settings):
    carga = publicada(mundo, settings)
    bueno = carga.original_sha256
    confirmar(settings, str(uuid.uuid4()), bueno)  # ajena
    confirmar(settings, "no-es-un-id", bueno)
    confirmar(settings, str(carga.uuid), bueno + "\nrm -rf /")  # formato
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "EN_SERVIDOR" and cargas.originales(carga).exists()
    assert not list((settings.CARGAS_DIR / "copia" / "confirmadas").iterdir())


def test_confirmacion_que_es_un_enlace_se_rechaza(mundo, settings, tmp_path):
    carga = publicada(mundo, settings)
    fuera = tmp_path / "fuera"
    fuera.write_text(carga.original_sha256)
    carpeta = settings.CARGAS_DIR / "copia" / "confirmadas"
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(fuera, carpeta / str(carga.uuid))
    except OSError:
        pytest.skip("este equipo no permite crear enlaces")
    cola.pasada()
    carga.refresh_from_db()
    assert carga.original_estado == "EN_SERVIDOR" and fuera.is_file()


def test_sin_publicar_no_se_acepta_confirmacion(mundo, settings):
    carga = en_cola(mundo)
    cola.pasada()
    carga.refresh_from_db()
    confirmar(settings, str(carga.uuid), carga.original_sha256)
    cola.pasada()
    assert (cargas.originales(carga) / "original.laz").is_file()


def test_el_comando_exige_la_carga_encendida(mundo, settings):
    call_command("visor_cola", "--una-vez")
    settings.CARGA_WEB = False
    with pytest.raises(CommandError):
        call_command("visor_cola", "--una-vez")
