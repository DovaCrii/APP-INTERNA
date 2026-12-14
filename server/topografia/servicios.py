"""Servicios de topografía y georreferencia (sin HTTP; ficha UI Topo/G1, ADR 0032).

Garantías (cada una con prueba en `tests/django/test_topografia_servicios.py`):
- El estado de georreferencia es SOLO la salida de `jej_kernel.georref_estado.derivar_estado`; aquí no se
  reimplementa. Se guarda con cada versión inmutable del marco y `verificar_integridad` lo recalcula (R2).
- Todo servicio de escritura exige un USUARIO con el rol de la matriz `accounts.roles`. Un actor de servicio,
  job o IA (`origen != "USUARIO"`) o una persona sin rol recibe `PermissionDenied`.
- `declarar`, `vincular` y `validar` exigen `confirmar=True` (acción humana declarada); sin ella no se escribe.
- El estado nunca sube sin acción humana; solo puede BAJAR sin confirmación (R3) y entonces se anuncia
  (`Resultado.anuncio` y `AuditEvent`). `reevaluar` es la única vía sin persona y nunca sube.
- Importar un manifiesto crea un levantamiento PENDIENTE_DECLARAR y no toca ninguno existente. Las lecturas no
  escriben. Un job terminado solo cambia su propio registro (`DerivadoTopo`).
- Sin valores de ingeniería por defecto: tolerancias, mínimo de puntos y fuentes los entrega la persona.
- La cabecera del archivo no precarga ni sugiere nada: `comparar_cabecera` solo responde tras una declaración.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import UTC

from accounts import roles
from accounts.acceso import rol_de
from core import audit
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from jej_kernel import contratos, georref_estado, vinculo
from jej_topo import ingreso

from topografia import textos
from topografia.models import DerivadoTopo, Levantamiento, MarcoLevantamiento, VinculoMarcos

#: Orden para decidir si un estado «sube» o «baja» (SIN_GEOREFERENCIA y LOCAL_DECLARADO son el mismo
#: escalón: son casos distintos, no mejores uno que otro; igual VINCULADO y EPSG_DECLARADO).
RANGO = {
    "PENDIENTE_DECLARAR": 0,
    "SIN_GEOREFERENCIA": 1,
    "LOCAL_DECLARADO": 1,
    "EPSG_DECLARADO": 2,
    "VINCULADO": 2,
    "EPSG_VALIDADO": 3,
}
assert set(RANGO) == set(georref_estado.ESTADOS)


class ErrorTopografia(Exception):
    """Dato inválido o regla de negocio incumplida; el mensaje es legible por una persona."""


class ConfirmacionRequerida(ErrorTopografia):
    pass


class EstadoNoPuedeSubir(ErrorTopografia):
    pass


class ValidadorIgualDeclarante(ErrorTopografia):
    pass


@dataclass(frozen=True)
class Resultado:
    marco: MarcoLevantamiento | None
    estado_anterior: str | None
    estado: str | None
    cambio: bool
    anuncio: str | None = None
    requiere_accion_humana: bool = False


def id_persona(user_id: int) -> str:
    return f"U-{user_id:04d}"


def _ahora() -> str:
    return timezone.now().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _exigir(usuario, project, accion: str, origen: str = "USUARIO"):
    """PermissionDenied si no es una persona con el rol de la matriz (servicio, job o IA nunca escriben)."""
    if (
        origen != "USUARIO"
        or usuario is None
        or not getattr(usuario, "is_authenticated", False)
        or not getattr(usuario, "is_active", False)
    ):
        raise PermissionDenied(f"{accion}: solo una persona con rol puede hacerlo")
    rol = rol_de(usuario, project)
    if not roles.puede(rol, accion):
        raise PermissionDenied(f"{accion}: rol {rol or 'sin membresía'}")
    return usuario


def _confirmado(confirmar) -> None:
    if confirmar is not True:
        raise ConfirmacionRequerida(textos.MSJ_CONFIRMAR)


def _num(valor):
    try:
        return textos.leer_decimal(valor)
    except textos.NumeroInvalido as e:
        raise ErrorTopografia(str(e)) from e


def _entero(valor) -> int:
    x = _num(valor)
    if not x.is_integer() or x < 1:
        raise ErrorTopografia("El mínimo de puntos debe ser un entero de al menos 1.")
    return int(x)


def _fuente(texto) -> str:
    if not isinstance(texto, str) or not texto.strip():
        raise ErrorTopografia(textos.MSJ_SIN_FUENTE)
    return texto.strip()


def _tolerancia(t, unidad: str) -> dict:
    if not isinstance(t, dict):
        raise ErrorTopografia(textos.MSJ_SIN_FUENTE)
    return {"valor": _num(t.get("valor")), "unidad": unidad, "fuente": _fuente(t.get("fuente"))}


def vigente(lev: Levantamiento) -> MarcoLevantamiento | None:
    return lev.marcos.order_by("-version").first()


def estado_de(lev: Levantamiento) -> str | None:
    """Lectura pura: no escribe nada."""
    m = vigente(lev)
    return m.estado if m else None


def _bloquear(lev: Levantamiento) -> Levantamiento:
    return Levantamiento.objects.select_for_update().get(pk=lev.pk)


def _sin_archivados(lev: Levantamiento) -> None:
    if lev.archivado:
        raise ErrorTopografia(
            "El levantamiento está archivado: no admite cambios de georreferencia."
        )


def _documento_base(lev: Levantamiento) -> dict:
    return {
        "schema": "jej.survey-frame/1",
        "id": "",
        "levantamiento_sha256": lev.sha256,
        "nombre": lev.nombre,
        "es_fixture": lev.es_fixture,
        "caso": "PENDIENTE",
        "unidades_lineales": {"valor": "PENDIENTE", "fuente": ""},
        "crs_horizontal": {"epsg": None, "wkt": None, "estado": "PENDIENTE", "fuente": ""},
        "crs_vertical": {
            "descripcion": "PENDIENTE",
            "epsg": None,
            "modelo_geoide": None,
            "estado": "PENDIENTE",
            "fuente": "",
        },
        "sistema_local": {"nombre": "", "descripcion": "", "fuente": ""},
        "declaracion": None,
        "puntos_comprobacion": [],
        "tolerancias": {"residuo_mm": None, "puntos_comprobacion_min": None},
        "validacion": {"validador": None, "fecha": None},
        "estado_georreferencia": "PENDIENTE_DECLARAR",
        "que_no_demuestra": list(textos.QUE_NO_DEMUESTRA),
    }


def _frases(estado: str) -> list[str]:
    return list(
        textos.QUE_NO_DEMUESTRA[1:] if estado == "EPSG_VALIDADO" else textos.QUE_NO_DEMUESTRA
    )


def _siguiente(lev: Levantamiento) -> tuple[int, str]:
    previo = vigente(lev)
    version = previo.version + 1 if previo else 1
    return version, f"MARCO-{lev.pk}-V{version}"


def _guardar_version(
    lev, version, marco_id, doc, usuario, *, confirmado, origen="USUARIO",
    vinculo_row=None, vinculo_doc=None, destino_doc=None, motivo="",
):  # fmt: skip
    """Crea la versión inmutable del marco con el estado DERIVADO. Es el único punto que escribe marcos."""
    previo = vigente(lev)
    doc = copy.deepcopy(doc)
    doc["id"] = marco_id
    estado = georref_estado.derivar_estado(doc, vinculo_doc, destino_doc)
    doc["estado_georreferencia"] = estado
    doc["que_no_demuestra"] = _frases(estado)
    georref_estado.verificar_marco(doc, vinculo_doc, destino_doc)  # R2
    contratos.validar("survey-frame-1", doc)
    anterior = previo.estado if previo else None
    if anterior is not None and RANGO[estado] > RANGO[anterior] and not confirmado:
        raise EstadoNoPuedeSubir(textos.MSJ_ESTADO_NO_SUBE)
    fila = MarcoLevantamiento.objects.create(
        levantamiento=lev, version=version, marco_id=marco_id, datos=doc, estado=estado,
        vinculo=vinculo_row, origen=origen, creado_por=usuario if origen == "USUARIO" else None,
    )  # fmt: skip
    baja = anterior is not None and RANGO[estado] < RANGO[anterior]
    anuncio = textos.anuncio_baja(anterior, estado, motivo or "cambio de datos") if baja else None
    audit.registrar(
        "GEORREF_BAJADA" if baja else "GEORREF_VERSION", "MarcoLevantamiento", marco_id,
        actor=usuario if origen == "USUARIO" else None, origen=origen, proyecto=lev.project,
        antes={"estado": anterior}, despues={"estado": estado, "anuncio": anuncio},
    )  # fmt: skip
    return Resultado(fila, anterior, estado, estado != anterior or previo is None, anuncio)


# --- levantamientos ----------------------------------------------------------------------------------
def _crear_levantamiento(project, usuario, *, nombre, tipo, sha256, cabecera, es_fixture, origen):
    if not isinstance(nombre, str) or not nombre.strip():
        raise ErrorTopografia("El levantamiento necesita un nombre.")
    if tipo not in dict(Levantamiento.TIPOS):
        raise ErrorTopografia(f"Tipo de levantamiento no válido: {tipo}")
    lev = Levantamiento(
        project=project, nombre=nombre.strip(), tipo=tipo, sha256=sha256, es_fixture=es_fixture,
        cabecera_archivo=cabecera, creado_por=usuario,
    )  # fmt: skip
    try:
        lev.full_clean(
            exclude=["project", "creado_por", "archivado_por", "archivado_en"],
            validate_unique=False,
        )
    except ValidationError as e:
        raise ErrorTopografia("; ".join(m for ms in e.message_dict.values() for m in ms)) from e
    lev.save()
    version, marco_id = _siguiente(lev)
    res = _guardar_version(
        lev, version, marco_id, _documento_base(lev), usuario, confirmado=False, origen=origen
    )
    audit.registrar(
        "LEVANTAMIENTO_CREADO", "Levantamiento", lev.pk, actor=usuario, origen=origen,
        proyecto=project, despues={"tipo": tipo, "sha256": sha256},
    )  # fmt: skip
    return lev, res


@transaction.atomic
def registrar_levantamiento(
    project, usuario, *, nombre, tipo, sha256, cabecera=None, es_fixture=False, origen="USUARIO"
):
    """`topo.subir`: registra un levantamiento (PENDIENTE_DECLARAR). La cabecera solo se guarda para comparar."""
    _exigir(usuario, project, "topo.subir", origen)
    return _crear_levantamiento(
        project, usuario, nombre=nombre, tipo=tipo, sha256=sha256, cabecera=cabecera,
        es_fixture=es_fixture, origen=origen,
    )  # fmt: skip


@transaction.atomic
def importar_manifiesto(project, usuario, manifiesto: dict, *, origen="USUARIO"):
    """`topo.importar_aerogeo`: crea el levantamiento del manifiesto en PENDIENTE_DECLARAR.

    Devuelve (levantamiento, creado). Si el sha256 ya existe en el proyecto devuelve el existente sin escribir
    nada. Nunca cambia el estado de georreferencia de ningún levantamiento: la cabecera que traiga el
    manifiesto (`cabecera` de `jej_topo.cabecera` o `ifc` de `jej_worker.ifc_cabecera`) solo se conserva para
    comparar después de que una persona declare.
    """
    _exigir(usuario, project, "topo.importar_aerogeo", origen)
    if not isinstance(manifiesto, dict):
        raise ErrorTopografia("El manifiesto debe ser un objeto con nombre y sha256.")
    sha = manifiesto.get("sha256")
    existente = Levantamiento.objects.filter(project=project, sha256=sha).first()
    if existente is not None:
        return existente, False
    cab = manifiesto.get("cabecera") or manifiesto.get("ifc")
    lev, res = _crear_levantamiento(
        project, usuario, nombre=manifiesto.get("nombre"), tipo="MANIFIESTO", sha256=sha,
        cabecera=cab, es_fixture=bool(manifiesto.get("es_fixture", False)), origen=origen,
    )  # fmt: skip
    assert res.estado == ingreso.ESTADO_SUGERENCIA  # importar nunca declara ni sube
    return lev, True


def solicitar_derivado(lev: Levantamiento, usuario, tipo: str, *, origen="USUARIO") -> DerivadoTopo:
    """`topo.procesar`: deja registrado un job/derivado pendiente. No toca la georreferencia."""
    _exigir(usuario, lev.project, "topo.procesar", origen)
    d = DerivadoTopo(levantamiento=lev, tipo=tipo)
    d.full_clean(exclude=["levantamiento"])
    d.save()
    return d


def registrar_resultado_job(
    derivado: DerivadoTopo, estado: str, salida_sha256: str = "", detalle: str = ""
):
    """El worker informa el término de un job. Solo cambia el registro del derivado, jamás el marco."""
    derivado.estado, derivado.salida_sha256, derivado.detalle = estado, salida_sha256, detalle
    derivado.full_clean(exclude=["levantamiento"])
    derivado.save()
    return derivado


# --- declarar ----------------------------------------------------------------------------------------
@transaction.atomic
def declarar(
    lev, usuario, *, caso, unidades_lineales, documento, epsg=None, wkt=None, crs_fuente="",
    vertical=None, sistema_local=None, canal="ASISTENTE_WEB", confirmar=False, origen="USUARIO",
):  # fmt: skip
    """`georref.declarar`: una persona declara el caso (A, B o C). Exige `confirmar=True`.

    Crea una versión nueva del marco (R3): descarta vínculo, puntos y validación anteriores. Nada se toma de
    la cabecera del archivo: el EPSG de un caso A lo escribe la persona.
    """
    _exigir(usuario, lev.project, "georref.declarar", origen)
    _confirmado(confirmar)
    lev = _bloquear(lev)
    _sin_archivados(lev)
    if caso not in ("A", "B", "C"):
        raise ErrorTopografia(
            "El caso debe ser A (EPSG declarado), B (sin georreferencia) o C (local)."
        )
    if canal not in ("ASISTENTE_WEB", "API", "IMPORTACION"):
        raise ErrorTopografia("Canal de declaración no válido.")
    if not isinstance(unidades_lineales, dict) or unidades_lineales.get("valor") not in ("m", "mm"):
        raise ErrorTopografia("Declare las unidades lineales: m o mm.")
    doc = _documento_base(lev)
    doc["caso"] = caso
    doc["unidades_lineales"] = {
        "valor": unidades_lineales["valor"],
        "fuente": _fuente(unidades_lineales.get("fuente") or documento),
    }
    if caso == "A":
        if epsg is None or isinstance(epsg, bool) or not isinstance(epsg, int):
            raise ErrorTopografia("El caso A exige el código EPSG, escrito por una persona.")
    elif epsg is not None:
        raise ErrorTopografia("Solo el caso A declara un código EPSG.")
    doc["crs_horizontal"] = {"epsg": epsg, "wkt": wkt, "estado": "INFORMADO", "fuente": crs_fuente}
    if vertical is not None:
        doc["crs_vertical"] = {
            "descripcion": vertical.get("descripcion") or "PENDIENTE",
            "epsg": vertical.get("epsg"),
            "modelo_geoide": vertical.get("modelo_geoide"),
            "estado": "INFORMADO",
            "fuente": vertical.get("fuente", ""),
        }
    if caso == "C":
        sl = sistema_local or {}
        if not str(sl.get("nombre", "")).strip():
            raise ErrorTopografia("El caso C exige el nombre del sistema local.")
        doc["sistema_local"] = {
            "nombre": sl["nombre"].strip(),
            "descripcion": sl.get("descripcion", ""),
            "fuente": sl.get("fuente", ""),
        }
    doc["declaracion"] = {
        "persona": id_persona(usuario.pk), "fecha": _ahora(), "canal": canal,
        "documento": _fuente(documento),
    }  # fmt: skip
    version, marco_id = _siguiente(lev)
    return _guardar_version(
        lev, version, marco_id, doc, usuario, confirmado=True, origen=origen,
        motivo="nueva declaración (se descartan vínculo, puntos y validación previos)",
    )  # fmt: skip


# --- vincular ----------------------------------------------------------------------------------------
def _punto(p: dict) -> dict:
    try:
        o, d = p["origen_m"], p["destino_m"]
        if len(o) != 3 or len(d) != 3:
            raise ErrorTopografia("Cada punto lleva tres coordenadas (E, N, EL).")
        return {
            "id": p["id"], "uso": p["uso"], "origen_m": [_num(v) for v in o],
            "destino_m": [_num(v) for v in d], "fuente": _fuente(p.get("fuente")),
        }  # fmt: skip
    except (KeyError, TypeError) as e:
        raise ErrorTopografia(
            "Punto de control incompleto (id, uso, origen_m, destino_m, fuente)."
        ) from e


def _motivo_fuera_de_tolerancia(v: dict) -> str:
    t2, th = v["tolerancias"]["residuo_2d_mm"]["valor"], v["tolerancias"]["residuo_h_mm"]["valor"]
    for r in v["residuos"]:
        if r["uso"] == "COMPROBACION" and r["d2d_mm"] > t2:
            return textos.aviso_residuo(r["id"], r["d2d_mm"], t2)
        if r["uso"] == "COMPROBACION" and abs(r["dh_mm"]) > th:
            return textos.aviso_residuo(r["id"], abs(r["dh_mm"]), th)
    return "El RMS de ajuste supera la tolerancia"


@transaction.atomic
def vincular(
    marco_origen, marco_destino, usuario, *, puntos, tolerancias, confirmar=False, origen="USUARIO"
):  # fmt: skip
    """`georref.confirmar_vinculo`: ajusta y confirma el vínculo de un marco B/C hacia uno con EPSG.

    `marco_origen` y `marco_destino` son las versiones VIGENTES de sus levantamientos. Exige `confirmar=True`,
    tolerancias con fuente y puntos de comprobación dentro de ellas. El estado resultante lo deriva el kernel.
    """
    lev = marco_origen.levantamiento
    _exigir(usuario, lev.project, "georref.confirmar_vinculo", origen)
    _confirmado(confirmar)
    lev = _bloquear(lev)
    _sin_archivados(lev)
    actual = vigente(lev)
    if actual.pk != marco_origen.pk:
        raise ErrorTopografia("El marco de origen ya no es la versión vigente.")
    if actual.datos["declaracion"] is None or actual.datos["caso"] not in ("B", "C"):
        raise ErrorTopografia("Solo un marco declarado como caso B o C se vincula.")
    dest_lev = marco_destino.levantamiento
    if dest_lev.project_id != lev.project_id:
        raise ErrorTopografia("El marco destino pertenece a otro proyecto.")
    if vigente(dest_lev).pk != marco_destino.pk or marco_destino.estado not in (
        "EPSG_DECLARADO", "EPSG_VALIDADO",
    ):  # fmt: skip
        raise ErrorTopografia(
            "El marco destino debe ser la versión vigente y tener EPSG declarado o validado."
        )
    tol = {
        "residuo_2d_mm": _tolerancia(tolerancias.get("residuo_2d_mm"), "mm"),
        "residuo_h_mm": _tolerancia(tolerancias.get("residuo_h_mm"), "mm"),
    }
    if any(t["valor"] <= 0 for t in tol.values()):
        raise ErrorTopografia("La tolerancia debe ser mayor que cero.")
    pts = [_punto(p) for p in puntos]
    try:
        aj = vinculo.ajustar_similitud_2d(pts)
    except vinculo.VinculoInvalido as e:
        raise ErrorTopografia(str(e)) from e
    version, marco_id = _siguiente(lev)
    vinculo_id = f"VINC-{lev.pk}-V{version}"
    doc_v = {
        "schema": "jej.frame-link/1", "id": vinculo_id, "es_fixture": lev.es_fixture,
        "marco_origen_id": marco_id, "marco_destino_id": marco_destino.marco_id,
        "modelo": "SIMILITUD_2D_MAS_DH", "parametros": aj["parametros"], "puntos": pts,
        "residuos": aj["residuos"], "rms": aj["rms"], "maximos": aj["maximos"], "tolerancias": tol,
        "estado": "CONFIRMADO", "confirmacion": {"persona": id_persona(usuario.pk), "fecha": _ahora()},
        "que_no_demuestra": list(textos.QUE_NO_DEMUESTRA_VINCULO),
    }  # fmt: skip
    contratos.validar("frame-link-1", doc_v)
    if vinculo.verificar_vinculo(doc_v):
        raise ErrorTopografia("El vínculo calculado no es coherente con sus residuos.")
    if not vinculo.dentro_de_tolerancia(doc_v):
        raise ErrorTopografia(_motivo_fuera_de_tolerancia(doc_v))
    doc = copy.deepcopy(actual.datos)
    doc["vinculo_id"] = vinculo_id
    fila_v = VinculoMarcos.objects.create(
        levantamiento=lev, vinculo_id=vinculo_id, marco_origen_id=marco_id,
        marco_destino=marco_destino, datos=doc_v, creado_por=usuario,
    )  # fmt: skip
    res = _guardar_version(
        lev, version, marco_id, doc, usuario, confirmado=True, origen=origen,
        vinculo_row=fila_v, vinculo_doc=doc_v, destino_doc=marco_destino.datos,
        motivo="vínculo confirmado",
    )  # fmt: skip
    if res.estado != "VINCULADO":
        raise ErrorTopografia("El vínculo no se aplica al marco de origen.")
    return res


# --- validar -----------------------------------------------------------------------------------------
def _motivos_sin_validar(doc: dict) -> list[str]:
    h, v, t = doc["crs_horizontal"], doc["crs_vertical"], doc["tolerancias"]
    m = []
    if not h.get("fuente"):
        m.append("falta la fuente del CRS horizontal")
    if v.get("descripcion") in ("", "PENDIENTE") or not v.get("fuente"):
        m.append("falta el datum vertical declarado con su fuente")
    if t["residuo_mm"] is None or t["puntos_comprobacion_min"] is None:
        m.append("faltan la tolerancia de residuo y el mínimo de puntos, con fuente")
        return m
    pts = doc["puntos_comprobacion"]
    if len(pts) < t["puntos_comprobacion_min"]["valor"]:
        m.append(
            f"hay {len(pts)} puntos de comprobación y se exigen {t['puntos_comprobacion_min']['valor']}"
        )
    m.extend(
        textos.aviso_residuo(p["id"], p["residuo_mm"], t["residuo_mm"]["valor"])
        for p in pts
        if p["residuo_mm"] > t["residuo_mm"]["valor"]
    )
    return m


@transaction.atomic
def validar(lev, usuario, *, tolerancias, puntos_comprobacion, confirmar=False, origen="USUARIO"):
    """`georref.validar`: una persona DISTINTA de quien declaró valida un marco con EPSG declarado.

    La plataforma no valida el EPSG ni el datum: registra la comprobación independiente (puntos con residuo
    dentro de una tolerancia con fuente) y quién la hizo. Si no cumple, no se escribe nada.
    """
    _exigir(usuario, lev.project, "georref.validar", origen)
    _confirmado(confirmar)
    lev = _bloquear(lev)
    _sin_archivados(lev)
    actual = vigente(lev)
    if actual.estado != "EPSG_DECLARADO":
        raise ErrorTopografia("Solo un marco con EPSG declarado (por verificar) se valida.")
    persona = id_persona(usuario.pk)
    declarante = actual.datos["declaracion"]["persona"]
    if roles.mismo_actor(persona, declarante):
        raise ValidadorIgualDeclarante(textos.MSJ_VALIDADOR_IGUAL)
    tol = tolerancias or {}
    minimo = tol.get("puntos_comprobacion_min") or {}
    doc = copy.deepcopy(actual.datos)
    try:
        doc["tolerancias"] = {
            "residuo_mm": _tolerancia(tol.get("residuo_mm"), "mm"),
            "puntos_comprobacion_min": {
                "valor": _entero(minimo.get("valor")),
                "unidad": "puntos",
                "fuente": _fuente(minimo.get("fuente")),
            },
        }
        doc["puntos_comprobacion"] = [
            {"id": p["id"], "residuo_mm": _num(p["residuo_mm"]), "fuente": _fuente(p.get("fuente"))}
            for p in puntos_comprobacion
        ]
    except (KeyError, TypeError) as e:
        raise ErrorTopografia("Punto de comprobación incompleto (id, residuo_mm, fuente).") from e
    doc["validacion"] = {"validador": persona, "fecha": _ahora()}
    if georref_estado.derivar_estado(doc) != "EPSG_VALIDADO":
        raise ErrorTopografia("No se puede validar: " + "; ".join(_motivos_sin_validar(doc)) + ".")
    doc["crs_horizontal"]["estado"] = "VALIDADO"
    doc["crs_vertical"]["estado"] = "VALIDADO"
    version, marco_id = _siguiente(lev)
    return _guardar_version(
        lev, version, marco_id, doc, usuario, confirmado=True, origen=origen, motivo="validación"
    )


# --- archivar, reevaluar, lecturas -------------------------------------------------------------------
@transaction.atomic
def archivar(lev, usuario, motivo, *, origen="USUARIO") -> Levantamiento:
    """`topo.archivar`: archiva con motivo; nunca elimina ni toca la georreferencia."""
    _exigir(usuario, lev.project, "topo.archivar", origen)
    if not isinstance(motivo, str) or not motivo.strip():
        raise ErrorTopografia(textos.MSJ_MOTIVO_ARCHIVO)
    lev = _bloquear(lev)
    if lev.archivado:
        raise ErrorTopografia("El levantamiento ya está archivado.")
    lev.archivado, lev.motivo_archivo = True, motivo.strip()
    lev.archivado_por, lev.archivado_en = usuario, timezone.now()
    lev.save()
    audit.registrar(
        "LEVANTAMIENTO_ARCHIVADO", "Levantamiento", lev.pk, actor=usuario, proyecto=lev.project,
        despues={"motivo": lev.motivo_archivo},
    )  # fmt: skip
    return lev


def _docs_de(fila: MarcoLevantamiento):
    v = fila.vinculo
    return (v.datos, v.marco_destino.datos) if v else (None, None)


@transaction.atomic
def reevaluar(lev: Levantamiento, *, origen="SISTEMA") -> Resultado:
    """R3: recalcula el estado desde los documentos guardados SIN persona. Solo puede bajarlo (y lo anuncia).

    Si el cálculo diera un estado más alto, no escribe nada y pide una acción humana.
    """
    lev = _bloquear(lev)
    actual = vigente(lev)
    v_doc, d_doc = _docs_de(actual)
    derivado = georref_estado.derivar_estado(actual.datos, v_doc, d_doc)
    if derivado == actual.estado:
        return Resultado(actual, actual.estado, actual.estado, False)
    if RANGO[derivado] > RANGO[actual.estado]:
        return Resultado(actual, actual.estado, actual.estado, False, requiere_accion_humana=True)
    version, marco_id = _siguiente(lev)
    return _guardar_version(
        lev, version, marco_id, actual.datos, None, confirmado=False, origen=origen,
        vinculo_row=actual.vinculo, vinculo_doc=v_doc, destino_doc=d_doc,
        motivo="recálculo automático",
    )  # fmt: skip


def verificar_integridad(lev: Levantamiento) -> bool:
    """R2 sobre todas las versiones: el estado guardado y el del documento son los derivados."""
    for fila in lev.marcos.all():
        v_doc, d_doc = _docs_de(fila)
        derivado = georref_estado.verificar_marco(fila.datos, v_doc, d_doc)
        if fila.estado != derivado:
            raise georref_estado.ErrorIncoherente(
                f"{fila.marco_id}: estado guardado {fila.estado} distinto del derivado {derivado}"
            )
    return True


def comparar_cabecera(lev: Levantamiento) -> dict | None:
    """D-U1 (b): lo que dice el archivo se muestra SOLO después de confirmar una declaración, solo para comparar.

    Antes de declarar devuelve None (nada precargado ni sugerido). Es una lectura: no escribe.
    """
    actual = vigente(lev)
    if actual is None or actual.datos["declaracion"] is None:
        return None
    cab = lev.cabecera_archivo
    if not cab:
        return {
            "epsg_archivo": None,
            "epsg_declarado": actual.datos["crs_horizontal"]["epsg"],
            "avisos": [],
        }
    if "conversiones" in cab:  # información de un IFC
        validas = [c for c in cab["conversiones"] if "error" not in c]
        en_archivo = validas[0]["epsg"] if validas else None
        cab = {"crs_declarado": {"epsg": en_archivo}}
    else:
        en_archivo = (cab.get("crs_declarado") or {}).get("epsg")
    return {
        "epsg_archivo": en_archivo,
        "epsg_declarado": actual.datos["crs_horizontal"]["epsg"],
        "avisos": ingreso.avisos_de_cabecera(cab, actual.datos),
    }
