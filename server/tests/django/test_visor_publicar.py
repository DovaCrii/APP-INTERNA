"""Archivos 3D: publicar, retirar y verificar (encargo 42, T6). Paquetes sintéticos armados aquí."""

from __future__ import annotations

import hashlib
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from accounts.models import Membership, User
from core.models import AuditEvent
from django.core.management import CommandError, call_command
from jej_kernel import contratos
from projects.models import Project
from visor import publicacion, servicios
from visor.models import ArchivoVisor, PaqueteVisor


def _glb(doc: dict | None = None) -> bytes:
    """GLB mínimo: cabecera y el bloque JSON."""
    texto = json.dumps(doc or {"asset": {"version": "2.0"}}).encode()
    texto += b" " * (-len(texto) % 4)
    cabecera = b"glTF" + (2).to_bytes(4, "little") + (20 + len(texto)).to_bytes(4, "little")
    return cabecera + len(texto).to_bytes(4, "little") + b"JSON" + texto


def _con_bloque(glb: bytes, tipo: bytes, datos: bytes, ajustar_largo: bool = True) -> bytes:
    """Agrega un bloque al final; por defecto corrige el largo total de la cabecera."""
    datos += b" " * (-len(datos) % 4)
    junto = glb + len(datos).to_bytes(4, "little") + tipo + datos
    if not ajustar_largo:
        return junto
    return junto[:8] + len(junto).to_bytes(4, "little") + junto[12:]


def _base(nombre: str) -> dict:
    return contratos.cargar_json(contratos.DIR_FIXTURES / "visor_paquete" / f"{nombre}.json")


def _armar(carpeta: Path, tipo: str = "NUBE", cambiar=None, **contenidos) -> Path:
    """Paquete FIXTURE con bytes inventados; el manifiesto declara su tamaño y SHA reales."""
    m = _base("nube_laz_fx" if tipo == "NUBE" else "ifc_fx")
    if tipo == "NUBE":
        meta = {"encoding": "DEFAULT", "points": m["nube"]["puntos_publicados_adim"]}
        datos = {
            "metadata.json": json.dumps(meta).encode(),
            "hierarchy.bin": b"FIXTURE jerarquia",
            "octree.bin": b"FIXTURE puntos",
        }
    else:
        tileset = {"root": {"children": [{"content": {"uri": "teselas/0.glb"}}]}}
        datos = {
            "tileset.json": json.dumps(tileset).encode(),
            "elementos.json": b"{}",
            "teselas/0.glb": _glb(),
            "propiedades/0.json": b"{}",
        }
    datos.update({k.replace("__", "."): v for k, v in contenidos.items()})
    m["archivos"] = [
        {"ruta": r, "tamano_bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
        for r, b in datos.items()
    ]
    if cambiar:
        cambiar(m)
    for ruta, bytes_ in datos.items():
        (carpeta / ruta).parent.mkdir(parents=True, exist_ok=True)
        (carpeta / ruta).write_bytes(bytes_)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "paquete.json").write_text(json.dumps(m), encoding="utf-8")
    return carpeta


@pytest.fixture
def raiz(tmp_path, settings):
    settings.PAQUETES_DIR = tmp_path / "paquetes"
    settings.ENTORNO = "PRUEBA"
    return settings.PAQUETES_DIR


@pytest.fixture
def proyecto(db):
    p = Project.objects.create(codigo="FX-PUB", nombre="Proyecto FIXTURE publicar")
    for nombre, rol in [("fx-topo", "TOPOGRAFO"), ("fx-mod", "MODELADOR")]:
        u = User.objects.create_user(nombre, password=None)
        Membership.objects.create(user=u, project=p, rol=rol)
    return p


def _orden(*args) -> str:
    salida = StringIO()
    call_command("visor", *args, stdout=salida)
    return salida.getvalue()


def _carpeta(ruta="02 Nubes"):
    return _orden("carpeta", "--proyecto", "FX-PUB", "--ruta", ruta, "--usuario", "fx-topo")


def _publicar(origen, *extra, nombre="Patio norte", usuario="fx-topo"):
    return _orden(
        "publicar", str(origen), "--proyecto", "FX-PUB", "--carpeta", "02 Nubes",
        "--nombre", nombre, "--usuario", usuario, *extra,
    )  # fmt: skip


def _nada_quedo(raiz: Path) -> None:
    assert not PaqueteVisor.objects.exists() and not ArchivoVisor.objects.exists()
    assert not AuditEvent.objects.filter(accion="PAQUETE_PUBLICADO").exists()
    assert not raiz.exists() or not list(raiz.iterdir())


@pytest.mark.parametrize("tipo", ["NUBE", "IFC"])
def test_publica_copia_verificada_y_audita(tipo, proyecto, raiz, tmp_path):
    origen = _armar(tmp_path / "origen", tipo)
    _carpeta()
    salida = _publicar(origen)
    p = PaqueteVisor.objects.get()
    assert f"archivo {p.archivo_id}, versión 1, {p.uuid}" in salida
    assert (p.estado, p.archivo.tipo, p.archivo.nombre) == ("PUBLICADO", tipo, "Patio norte")
    destino = publicacion.carpeta_de(p)
    assert [x.name for x in raiz.iterdir()] == [str(p.uuid)]
    for a in p.manifiesto["archivos"]:
        assert (destino / a["ruta"]).read_bytes() == (origen / a["ruta"]).read_bytes()
    crudo = (origen / "paquete.json").read_bytes()
    assert p.manifiesto_sha256 == hashlib.sha256(crudo).hexdigest()
    assert AuditEvent.objects.get(accion="PAQUETE_PUBLICADO").actor.username == "fx-topo"
    assert _orden("verificar") == "Paquetes revisados: 1; problemas: 0\n"


def test_nombre_repetido_exige_nueva_version(proyecto, raiz, tmp_path):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    _publicar(origen)
    with pytest.raises(CommandError, match="--nueva-version"):
        _publicar(origen, nombre="PATIO NORTE")
    assert len(list(raiz.iterdir())) == 1
    _publicar(origen, "--nueva-version")
    assert [p.version for p in PaqueteVisor.objects.order_by("version")] == [1, 2]
    assert ArchivoVisor.objects.count() == 1
    with pytest.raises(CommandError, match="es NUBE y el paquete es IFC"):
        _publicar(_armar(tmp_path / "ifc", "IFC"), "--nueva-version")


def _poner(*ruta_y_valor):
    *ruta, valor = ruta_y_valor

    def cambiar(m):
        for k in ruta[:-1]:
            m = m[k]
        m[ruta[-1]] = valor

    return cambiar


MALOS = {
    "sha": ("NUBE", _poner("archivos", 2, "sha256", "0" * 64), {}, "no coincide"),
    "tamano": (
        "NUBE",
        _poner("archivos", 2, "tamano_bytes", 1),
        {},
        "tamaño no coincide con el declarado",
    ),
    "fuera": ("NUBE", _poner("archivos", 2, "ruta", "../octree.bin"), {}, "contrato"),
    "puntos": ("NUBE", _poner("nube", "puntos_publicados_adim", 1), {}, "válidos"),
    "caja": ("NUBE", _poner("caja_local_m", "min", [9e9, 0, 0]), {}, "coherente"),
    "brotli": ("NUBE", None, {"metadata__json": b'{"encoding": "BROTLI"}'}, "DEFAULT"),
    "meta_puntos": (
        "NUBE",
        None,
        {"metadata__json": b'{"encoding": "DEFAULT", "points": 1}'},
        "puntos",
    ),  # fmt: skip
    "elementos": ("IFC", _poner("ifc", "elementos_con_geometria_adim", 9), {}, "omitidos"),
    "tesela_ajena": (
        "IFC",
        None,
        {"tileset__json": b'{"root": {"content": {"uri": "../x.glb"}}}'},
        "teselas",
    ),  # fmt: skip
    "extension": ("IFC", None, {"extra__html": b"<p>x</p>"}, "Extensión"),
    "glb_roto": ("IFC", None, {"teselas/0__glb": b"FIXTURE no es glb"}, "GLB válido"),
    "glb_externo": (
        "IFC",
        None,
        {"teselas/0__glb": _glb({"images": [{"uri": "https://otro.example/a.png"}]})},
        "datos externos",
    ),  # fmt: skip
    "glb_bufer_externo": (
        "IFC",
        None,
        {"teselas/0__glb": _glb({"buffers": [{"uri": "../a.bin"}]})},
        "externos",
    ),  # fmt: skip
    "glb_segundo_json": (
        "IFC",
        None,
        {
            "teselas/0__glb": _con_bloque(
                _glb(), b"JSON", b'{"images": [{"uri": "https://otro.example/a.png"}]}'
            )
        },
        "más de un bloque JSON",
    ),  # fmt: skip
    "glb_con_sobrante": (
        "IFC",
        None,
        {"teselas/0__glb": _con_bloque(_glb(), b"JSON", b"{}", ajustar_largo=False)},
        "GLB válido",
    ),  # fmt: skip
    "glb_bloque_cortado": (
        "IFC",
        None,
        {"teselas/0__glb": _con_bloque(_glb(), b"BIN\x00", b"1234")[:-2]},
        "GLB válido",
    ),  # fmt: skip
}


def test_glb_con_bloque_binario_se_admite(proyecto, raiz, tmp_path):
    _carpeta()
    glb = _con_bloque(_glb(), b"BIN\x00", b"FIXTURE!")
    _publicar(_armar(tmp_path / "origen", "IFC", **{"teselas/0__glb": glb}))


def test_glb_con_datos_incrustados_se_admite(proyecto, raiz, tmp_path):
    glb = _glb({"buffers": [{"uri": "data:application/octet-stream;base64,AA=="}]})
    _carpeta()
    _publicar(_armar(tmp_path / "origen", "IFC", **{"teselas/0__glb": glb}))


def test_verificar_no_pisa_un_retiro_concurrente(proyecto, raiz, tmp_path, monkeypatch):
    _carpeta()
    _publicar(_armar(tmp_path / "origen"))
    archivo = ArchivoVisor.objects.get()

    def retirado_mientras_revisa(paquete):
        _retirar(archivo)
        return ["FIXTURE: no coincide"]

    monkeypatch.setattr(publicacion, "problemas_de", retirado_mientras_revisa)
    _orden("verificar")
    assert PaqueteVisor.objects.get().estado == "RETIRADO"
    assert not AuditEvent.objects.filter(accion="PAQUETE_DANADO").exists()


@pytest.mark.parametrize("caso", list(MALOS))
def test_paquete_malo_no_deja_nada(caso, proyecto, raiz, tmp_path):
    tipo, cambiar, contenidos, mensaje = MALOS[caso]
    origen = _armar(tmp_path / "origen", tipo, cambiar, **contenidos)
    _carpeta()
    with pytest.raises(CommandError, match=mensaje):
        _publicar(origen)
    _nada_quedo(raiz)


@pytest.mark.parametrize("caso", ["sobra", "falta", "sin_manifiesto"])
def test_archivos_que_no_cuadran(caso, proyecto, raiz, tmp_path):
    origen = _armar(tmp_path / "origen")
    if caso == "sobra":
        (origen / "nota.txt").write_text("FIXTURE")
    else:
        (origen / ("octree.bin" if caso == "falta" else "paquete.json")).unlink()
    _carpeta()
    with pytest.raises(CommandError):
        _publicar(origen)
    _nada_quedo(raiz)


def test_no_admite_enlaces(proyecto, raiz, tmp_path, monkeypatch):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    # sin depender del permiso de Windows para crear enlaces
    monkeypatch.setattr(publicacion, "_es_enlace", lambda r: r.name == "octree.bin")
    with pytest.raises(CommandError, match="enlaces"):
        _publicar(origen)
    _nada_quedo(raiz)


def test_si_falla_el_registro_se_retira_solo_lo_recien_creado(
    proyecto, raiz, tmp_path, monkeypatch
):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    raiz.mkdir(parents=True)
    (raiz / "ajena").mkdir()

    def romper(*a, **k):
        raise RuntimeError("FIXTURE: falla de auditoría")

    monkeypatch.setattr(publicacion.audit, "registrar", romper)
    with pytest.raises(RuntimeError):
        _publicar(origen)
    assert not PaqueteVisor.objects.exists() and not ArchivoVisor.objects.exists()
    assert [x.name for x in raiz.iterdir()] == ["ajena"]
    assert (origen / "octree.bin").exists()


@pytest.mark.parametrize(
    ("entorno", "fixture", "extra", "pasa"),
    [
        ("PRODUCCION", True, [], False),
        ("PRODUCCION", True, ["--confirmo-datos-reales"], False),
        ("PRODUCCION", False, [], True),
        ("PRUEBA", False, [], False),
        ("PRUEBA", False, ["--confirmo-datos-reales"], True),
    ],
)
def test_fixture_y_datos_reales_segun_entorno(
    entorno, fixture, extra, pasa, proyecto, raiz, tmp_path, settings
):
    def real(m):
        m["es_fixture"] = False
        m["origen"]["unidad_lineal"]["fuente"] = "Cabecera sintética de la prueba"
        for p in m["parametros"]:
            p["fuente"] = "Acta sintética de la prueba"

    settings.ENTORNO = entorno
    origen = _armar(tmp_path / "origen", cambiar=None if fixture else real)
    _carpeta()
    if pasa:
        _publicar(origen, *extra)
        assert PaqueteVisor.objects.count() == 1
    else:
        with pytest.raises(CommandError):
            _publicar(origen, *extra)
        _nada_quedo(raiz)


def test_solo_publica_y_retira_quien_tiene_el_rol(proyecto, raiz, tmp_path):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    for usuario in ["fx-mod", "nadie"]:
        with pytest.raises(CommandError):
            _publicar(origen, usuario=usuario)
    _nada_quedo(raiz)
    _publicar(origen)
    archivo = ArchivoVisor.objects.get()
    with pytest.raises(CommandError):
        _retirar(archivo, "fx-mod")
    assert PaqueteVisor.objects.get().estado == "PUBLICADO"


def _retirar(archivo, usuario="fx-topo", motivo="FIXTURE: repetido", version="1"):
    return _orden(
        "retirar", "--archivo", str(archivo.pk), "--version", version,
        "--motivo", motivo, "--usuario", usuario,
    )  # fmt: skip


def test_retirar_exige_motivo_y_conserva_los_archivos(proyecto, raiz, tmp_path):
    _carpeta()
    _publicar(_armar(tmp_path / "origen"))
    archivo = ArchivoVisor.objects.get()
    for malo in [{"motivo": "  "}, {"version": "2"}]:
        with pytest.raises(CommandError):
            _retirar(archivo, **malo)
    _retirar(archivo)
    p = PaqueteVisor.objects.get()
    assert p.estado == "RETIRADO" and publicacion.carpeta_de(p).is_dir()
    assert AuditEvent.objects.get(accion="PAQUETE_RETIRADO").despues["motivo"]
    with pytest.raises(CommandError, match="ya estaba"):
        _retirar(archivo)
    assert "problemas: 0" in _orden("verificar")


@pytest.mark.parametrize("dano", ["byte", "falta", "sobra", "manifiesto", "carpeta"])
def test_verificar_marca_danado_y_no_lo_revierte(dano, proyecto, raiz, tmp_path):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    _publicar(origen)
    p = PaqueteVisor.objects.get()
    d = publicacion.carpeta_de(p)
    if dano == "byte":
        (d / "octree.bin").write_bytes(b"FIXTURE puntoz")
    elif dano == "falta":
        (d / "octree.bin").unlink()
    elif dano == "sobra":
        (d / "extra.bin").write_bytes(b"x")
    elif dano == "manifiesto":
        (d / "paquete.json").write_text("{}")
    else:
        d.rename(raiz / "movida")
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("visor", "verificar", stdout=salida)
    p.refresh_from_db()
    assert p.estado == "DAÑADO" and "DAÑADO" in salida.getvalue()
    assert AuditEvent.objects.filter(accion="PAQUETE_DANADO", origen="SISTEMA").count() == 1
    with pytest.raises(CommandError):  # sigue siendo un problema; no se audita dos veces
        _orden("verificar")
    assert AuditEvent.objects.filter(accion="PAQUETE_DANADO").count() == 1


def _verificar_sin_tocar(mensaje: str) -> None:
    antes = AuditEvent.objects.count()
    salida = StringIO()
    with pytest.raises(CommandError) as e:
        call_command("visor", "verificar", stdout=salida)
    assert mensaje in salida.getvalue() + str(e.value)
    assert PaqueteVisor.objects.get().estado == "PUBLICADO"
    assert AuditEvent.objects.count() == antes


@pytest.mark.parametrize("caso", ["ausente", "vacia"])
def test_sin_la_carpeta_de_paquetes_no_se_marca_nada(caso, proyecto, raiz, tmp_path, settings):
    _carpeta()
    _publicar(_armar(tmp_path / "origen"))
    otra = tmp_path / "otra"
    if caso == "vacia":
        otra.mkdir()
    settings.PAQUETES_DIR = otra
    _verificar_sin_tocar("No se pudo acceder a la carpeta de paquetes. No se marcó nada.")


@pytest.mark.parametrize("donde", ["_sha_y_tamano", "_listar", "_existe_como"])
def test_un_error_de_lectura_no_marca_danado(donde, proyecto, raiz, tmp_path, monkeypatch):
    _carpeta()
    _publicar(_armar(tmp_path / "origen"))

    def falla(*a, **k):
        raise PermissionError("FIXTURE: disco no disponible")

    monkeypatch.setattr(publicacion, donde, falla)
    _verificar_sin_tocar("no se pudo leer")


def test_el_danado_dice_que_hacer(proyecto, raiz, tmp_path):
    _carpeta()
    _publicar(_armar(tmp_path / "origen"))
    (publicacion.carpeta_de(PaqueteVisor.objects.get()) / "octree.bin").write_bytes(b"x")
    for _ in range(2):
        salida = StringIO()
        with pytest.raises(CommandError):
            call_command("visor", "verificar", stdout=salida)
    assert "Retire esta versión o publique una nueva." in salida.getvalue()


def test_sin_paquetes_una_carpeta_ausente_no_es_problema(proyecto, raiz):
    assert _orden("verificar") == "Paquetes revisados: 0; problemas: 0\n"


def test_verificar_lista_carpetas_sin_registro_sin_borrarlas(proyecto, raiz):
    (raiz / ".parcial-fx").mkdir(parents=True)
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("visor", "verificar", "--proyecto", "FX-PUB", stdout=salida)
    assert "sin registro (no se borra): .parcial-fx" in salida.getvalue()
    assert (raiz / ".parcial-fx").is_dir()


def test_publicar_en_una_carpeta_que_no_existe(proyecto, raiz, tmp_path):
    with pytest.raises(CommandError, match="visor carpeta"):
        _publicar(_armar(tmp_path / "origen"))
    _nada_quedo(raiz)
    assert servicios.buscar_carpeta(proyecto, "02 Nubes") is None


def test_tamano_distinto_se_rechaza_antes_de_copiar(proyecto, raiz, tmp_path, monkeypatch):
    origen = _armar(tmp_path / "origen", "NUBE", _poner("archivos", 2, "tamano_bytes", 1))
    _carpeta()
    copias = []
    monkeypatch.setattr(publicacion.shutil, "copyfile", lambda *a, **k: copias.append(a))
    with pytest.raises(CommandError, match="El tamaño no coincide con el declarado: "):
        _publicar(origen)
    assert copias == []
    _nada_quedo(raiz)


@pytest.mark.parametrize("falta", [0, 1], ids=["limite-exacto", "un-byte-menos"])
def test_espacio_antes_de_copiar(falta, proyecto, raiz, tmp_path, settings, monkeypatch):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    settings.DISCO_RESERVA_GB = 1  # FIXTURE
    pesa = sum(p.stat().st_size for p in origen.rglob("*") if p.is_file())
    libre = 1024**3 + pesa - falta
    monkeypatch.setattr(
        publicacion.shutil, "disk_usage", lambda _: SimpleNamespace(free=libre)
    )  # fmt: skip
    if not falta:
        _publicar(origen)
        assert PaqueteVisor.objects.count() == 1
        return
    with pytest.raises(CommandError, match="No hay espacio"):
        _publicar(origen)
    _nada_quedo(raiz)


def test_sin_reserva_declarada_solo_se_exige_que_quepa(
    proyecto, raiz, tmp_path, settings, monkeypatch
):
    origen = _armar(tmp_path / "origen")
    _carpeta()
    settings.DISCO_RESERVA_GB = None
    pesa = sum(p.stat().st_size for p in origen.rglob("*") if p.is_file())
    monkeypatch.setattr(publicacion.shutil, "disk_usage", lambda _: SimpleNamespace(free=pesa - 1))
    with pytest.raises(CommandError, match="No hay espacio"):
        _publicar(origen)
    _nada_quedo(raiz)
    monkeypatch.setattr(publicacion.shutil, "disk_usage", lambda _: SimpleNamespace(free=pesa))
    _publicar(origen)


@pytest.mark.parametrize("niveles", [3_000, 200_000])
def test_un_tileset_demasiado_anidado_se_rechaza_sin_reventar(niveles, proyecto, raiz, tmp_path):
    texto = '{"root": ' + '{"children": [' * niveles + "{}" + "]}" * niveles + "}"
    origen = _armar(tmp_path / "origen", "IFC", tileset__json=texto.encode())
    _carpeta()
    with pytest.raises(CommandError, match="tileset.json"):
        _publicar(origen)
    _nada_quedo(raiz)
