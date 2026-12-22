"""Arma y valida un paquete de proyecto (project-package/1) con la estructura estática que lee el visor.

El paquete es una carpeta: `paquete.json` (índice con SHA-256 de cada archivo) más, al lado,
exactamente lo que el visor pide por HTTP: versiones.json, scene-config-v{n}.json,
comparacion-vA-vB.json, georef.json, georef-validada.json y v{n}/{modelo.glb,meta.json,manifiesto.json,bom.json}.
Opcionalmente suma resultados hidráulicos (hydraulic-result/1) derivados del trazado (ADR 0012).

`indice_sha256` = SHA-256 de las líneas «ruta<TAB>sha256<LF>» de `archivos`, ordenadas por ruta (UTF-8).
Todo es determinista: tres corridas dan el mismo `indice_sha256`. En esta parte solo existe el modo FIXTURE.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from jej_hidraulica.__main__ import ejecutar as ejecutar_hidraulica
from jej_kernel import canonico, contratos, georref_estado
from jej_kernel import vinculo as kvinculo

from jej_paquete import GENERADOR, VERSION
from jej_paquete.visor_fx import FX, TOLERANCIA_C1, generar_datos_visor

NOMBRE_PAQUETE = "paquete.json"
PROYECTO_FX = "FX-PROY"
LINEA_FX = "FX-L1"
CASO_HID_FX = FX / "hidraulica" / "caso_linea_fx.json"
RUTA_HID_FX = FX / "linea_fx" / "linea_fx_v1.route.json"

QUE_NO_DEMUESTRA = (
    "Paquete FIXTURE sintético (es_fixture=true): no representa ninguna instalación real.",
    "No valida georreferenciación: EPSG y datum siguen sin resolver (C-15); georef.json es un marco FIXTURE.",
    "El índice demuestra integridad de archivos (SHA-256), no la corrección del modelo, de la comparación ni de los resultados hidráulicos.",
    "Los resultados hidráulicos son derivados del trazado (ADR 0012) y se marcan OBSOLETO si cambia route_sha256; no están calibrados.",
    "v3 y v4 son copias FIXTURE de v1 y v2 solo para probar el caché del visor.",
)


# Marcos de levantamiento FIXTURE que el paquete puede llevar (ADR 0032): (marco, destino del vínculo, vínculo).
MARCOS_FX = ("marco_vinculado_fx.json", "marco_epsg_declarado_fx.json")
VINCULOS_FX = ("vinculo_fx.json",)
# Variantes de los datos del visor (E24b, ficha Parte D): nombre -> (marcos en orden, con vínculo, marco de georef.json).
# EPSG_VALIDADO usa como georef.json el FIXTURE validado; VISOR conserva además georef-validada.json (FX-MARCO-6).
VARIANTES = {
    "PENDIENTE_DECLARAR": (("marco_pendiente_fx.json",), False, "marco_pendiente_fx.json"),
    "SIN_GEOREFERENCIA": (("marco_sin_georref_fx.json",), False, "marco_sin_georref_fx.json"),
    "LOCAL_DECLARADO": (("marco_local_fx.json",), False, "marco_local_fx.json"),
    "VINCULADO": (MARCOS_FX, True, "marco_vinculado_fx.json"),
    "EPSG_DECLARADO": (("marco_epsg_declarado_fx.json",), False, "marco_epsg_declarado_fx.json"),
    "EPSG_VALIDADO": (("marco_epsg_validado_fx.json",), False, "marco_epsg_validado_fx.json"),
    "VISOR": (
        ("marco_pendiente_fx.json", "marco_epsg_validado_fx.json"),
        False,
        "marco_pendiente_fx.json",
    ),
}
FRASE_MARCOS = (
    f"{georref_estado.FRASE_NO_VALIDADA}: los marcos de levantamiento del paquete son FIXTURE y la plataforma "
    "no valida EPSG ni datum."
)


# Topografía FIXTURE (ADR 0034, T11): archivos generados por scripts/gen_topo_paquete_fx.py (entorno `geo`) y versionados.
DIR_TOPO_FX = contratos.DIR_FIXTURES / "topo" / "paquete_topo_fx"
DERIVADOS_TOPO_FX = (
    ("derivado_mdt.json", "MDT_COG", "mdt_fx.tif"),
    ("derivado_curvas.json", "CURVAS", "curvas_fx.geojson"),
)
QA_TOPO_FX = "qa_control.json"
ROL_SALIDA_TOPO = {"MDT_COG": "MDT_COG", "CURVAS": "CURVAS_GEOJSON"}
FRASE_TOPO = (
    "Los derivados de Topografía son FIXTURE (DERIVADO, nunca una declaración) y el QA de control no afirma que se cumpla "
    "norma alguna: la tolerancia es FIXTURE; AeroGeo no procesa nubes ni terreno."
)


class ErrorPaquete(ValueError):
    """No se pudo armar el paquete."""


def sha_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def indice_sha256(archivos: list[dict]) -> str:
    lineas = "".join(
        f"{a['ruta']}\t{a['sha256']}\n" for a in sorted(archivos, key=lambda a: a["ruta"])
    )
    return sha_bytes(lineas.encode("utf-8"))


def _archivo(carpeta: Path, ruta: str, rol: str) -> dict:
    datos = (carpeta / ruta).read_bytes()
    return {"ruta": ruta, "rol": rol, "sha256": sha_bytes(datos), "tamano_bytes": len(datos)}


def _resultado_hidraulico(carpeta: Path, ruta_route: Path) -> tuple[dict, dict]:
    """Calcula el caso FIXTURE contra `ruta_route`. Devuelve (entrada del índice, archivo del índice)."""
    destino = "hidraulica/fx-caso-linea.resultado.json"
    (carpeta / "hidraulica").mkdir(parents=True, exist_ok=True)
    codigo = ejecutar_hidraulica(CASO_HID_FX, [ruta_route], carpeta / destino)
    if codigo not in (0, 1, 3):
        raise ErrorPaquete(f"el motor hidráulico terminó con código {codigo}")
    res = contratos.cargar_json(carpeta / destino)
    entrada = {
        "archivo": destino,
        "caso_id": res["caso_id"],
        "estado": res["estado"],
        "lineas": [{"id": lin["id"], "route_sha256": lin["route_sha256"]} for lin in res["lineas"]],
        "resultado_sha256": res["resultado_sha256"],
    }
    return entrada, _archivo(carpeta, destino, "RESULTADO_HIDRAULICO")


def _escribir_georef_de_variante(salida: Path, variante: str, marco_nombre: str) -> None:
    """georef.json de una variante: la del FIXTURE asociada a su marco (CRS copiado del marco; origen, rotación y
    escala sin cambio). El FIXTURE no se edita."""
    destino = salida / "georef.json"
    if variante == "EPSG_VALIDADO":
        destino.write_bytes((salida / "georef-validada.json").read_bytes())
        return
    geo = contratos.cargar_json(destino)
    marco = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / marco_nombre)
    geo["marco_levantamiento_id"] = marco["id"]
    geo["estado_georreferencia"] = marco["estado_georreferencia"]
    geo["crs_horizontal"] = copy.deepcopy(marco["crs_horizontal"])
    geo["crs_vertical"] = copy.deepcopy(marco["crs_vertical"])
    texto = json.dumps(geo, indent=2, ensure_ascii=False) + "\n"
    destino.write_bytes(texto.encode("utf-8"))


def armar_fx(
    salida: Path,
    *,
    hidraulica: bool = True,
    ruta_hidraulica: Path | None = None,
    marcos: bool = False,
    topografia: bool = False,
    variante: str | None = None,
) -> dict:
    """Arma un paquete FIXTURE en `salida` (carpeta nueva o vacía) y devuelve el `paquete.json`.

    `marcos=True` suma los marcos de levantamiento y el vínculo FIXTURE (roles MARCO_LEVANTAMIENTO y VINCULO_MARCOS);
    por defecto el paquete no cambia. `topografia=True` suma derivados de Topografía y un QA de control FIXTURE
    (roles DERIVADO_TOPO, MDT_COG, CURVAS_GEOJSON y QA_CONTROL; ADR 0034). `variante` (ver VARIANTES) arma los datos
    del visor para un estado de georreferencia; es incompatible con `marcos=True`."""
    salida = Path(salida)
    if variante is not None and (marcos or variante not in VARIANTES):
        raise ErrorPaquete(f"variante no válida o incompatible con marcos=True: {variante}")
    if salida.exists() and any(salida.iterdir()):
        raise ErrorPaquete(f"{salida} no está vacía: no se sobrescribe un paquete")
    salida.mkdir(parents=True, exist_ok=True)
    _, rutas = generar_datos_visor(salida)
    nombres_marcos: tuple[str, ...] = MARCOS_FX if marcos else ()
    nombres_vinculos: tuple[str, ...] = VINCULOS_FX if marcos else ()
    if variante is not None:
        nombres_marcos, con_vinculo, marco_actual = VARIANTES[variante]
        nombres_vinculos = VINCULOS_FX if con_vinculo else ()
        _escribir_georef_de_variante(salida, variante, marco_actual)
    # sin `marcos` por defecto, georef-validada.json se mantiene; con marcos solo VISOR trae el marco que la respalda
    validada = "georef-validada.json" if variante == "VISOR" or not nombres_marcos else None
    if validada is None:
        (salida / "georef-validada.json").unlink()

    archivos: list[dict] = [_archivo(salida, "versiones.json", "VERSIONES")]
    versiones = []
    for numero in sorted(rutas):
        cfg = contratos.cargar_json(salida / f"scene-config-v{numero}.json")
        mod = cfg["modelo"]
        bom = f"v{numero}/bom.json"
        versiones.append(
            {
                "numero": numero,
                "escena": f"scene-config-v{numero}.json",
                "modelo": {
                    "glb": mod["glb"],
                    "meta": mod["meta"],
                    "manifiesto": mod["manifiesto"],
                    "bom": bom,
                },
                "route_sha256": canonico.sha256_route(rutas[numero]),
            }
        )
        archivos += [
            _archivo(salida, f"scene-config-v{numero}.json", "ESCENA"),
            _archivo(salida, mod["glb"], "MODELO_GLB"),
            _archivo(salida, mod["meta"], "MODELO_META"),
            _archivo(salida, mod["manifiesto"], "MANIFIESTO"),
            _archivo(salida, bom, "BOM"),
        ]
    archivos += [
        _archivo(salida, "georef.json", "GEORREFERENCIA"),
        *([_archivo(salida, validada, "GEORREFERENCIA")] if validada else []),
        _archivo(salida, "comparacion-v1-v2.json", "COMPARACION"),
    ]
    rutas_marcos: list[str] = []
    rutas_vinculos: list[str] = []
    if nombres_marcos:
        for nombre in nombres_marcos:
            doc = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / nombre)
            destino = f"marcos/{doc['id']}.json"
            (salida / "marcos").mkdir(exist_ok=True)
            (salida / destino).write_bytes(
                (contratos.DIR_FIXTURES / "georref" / nombre).read_bytes()
            )
            rutas_marcos.append(destino)
            archivos.append(_archivo(salida, destino, "MARCO_LEVANTAMIENTO"))
        for nombre in nombres_vinculos:
            doc = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / nombre)
            destino = f"vinculos/{doc['id']}.json"
            (salida / "vinculos").mkdir(exist_ok=True)
            (salida / destino).write_bytes(
                (contratos.DIR_FIXTURES / "georref" / nombre).read_bytes()
            )
            rutas_vinculos.append(destino)
            archivos.append(_archivo(salida, destino, "VINCULO_MARCOS"))
    derivados_topo: list[dict] = []
    qa_topo: list[dict] = []
    fuentes_topo: set[str] = set()
    if topografia:
        (salida / "topografia").mkdir(exist_ok=True)

        def _copiar(nombre: str, rol: str) -> str:
            destino = f"topografia/{nombre}"
            (salida / destino).write_bytes((DIR_TOPO_FX / nombre).read_bytes())
            archivos.append(_archivo(salida, destino, rol))
            return destino

        for doc_nombre, tipo, producto in DERIVADOS_TOPO_FX:
            r_doc = _copiar(doc_nombre, "DERIVADO_TOPO")
            r_prod = _copiar(producto, ROL_SALIDA_TOPO[tipo])
            derivados_topo.append({"archivo": r_doc, "tipo": tipo, "salida": r_prod})
            fuentes_topo.add(contratos.cargar_json(DIR_TOPO_FX / doc_nombre)["origen"]["sha256"])
        qa_doc = contratos.cargar_json(DIR_TOPO_FX / QA_TOPO_FX)
        qa_topo.append({"archivo": _copiar(QA_TOPO_FX, "QA_CONTROL"), "estado": qa_doc["estado"]})
    fuentes = {v["route_sha256"] for v in versiones} | fuentes_topo
    fuentes.add(sha_bytes(TOLERANCIA_C1.read_bytes()))
    paquete: dict = {
        "schema": "jej.project-package/1",
        "es_fixture": True,
        "proyecto": PROYECTO_FX,
        "linea": LINEA_FX,
        "versiones_json": "versiones.json",
        "versiones": versiones,
        "georeferencia": {"actual": "georef.json", "validada": validada},
        "comparaciones": [
            {"tipo": "C1", "a": "v1", "b": "v2", "archivo": "comparacion-v1-v2.json"}
        ],
    }
    if nombres_marcos:
        paquete["marcos"], paquete["vinculos"] = rutas_marcos, rutas_vinculos
    if topografia:
        paquete["derivados_topo"], paquete["qa_control"] = derivados_topo, qa_topo
    if hidraulica:
        entrada, archivo = _resultado_hidraulico(salida, ruta_hidraulica or RUTA_HID_FX)
        paquete["resultados_hidraulicos"] = [entrada]
        archivos.append(archivo)
        fuentes.add(sha_bytes(CASO_HID_FX.read_bytes()))
    archivos.sort(key=lambda a: a["ruta"])
    paquete.update(
        {
            "archivos": archivos,
            "indice_sha256": indice_sha256(archivos),
            "procedencia": {
                "generador": GENERADOR,
                "generador_version": VERSION,
                "fuentes_sha256": sorted(fuentes),
            },
            "que_no_demuestra": [
                *QUE_NO_DEMUESTRA,
                *([FRASE_MARCOS] if rutas_marcos else []),
                *([FRASE_TOPO] if topografia else []),
            ],
            "relojes": copy.deepcopy(
                contratos.cargar_json(salida / f"scene-config-v{max(rutas)}.json")["relojes"]
            ),
        }
    )
    contratos.validar("project-package-1", paquete)
    texto = json.dumps(paquete, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    (salida / NOMBRE_PAQUETE).write_bytes(texto.encode("utf-8"))
    problemas = validar(salida)
    if problemas:
        raise ErrorPaquete("el paquete armado no valida: " + "; ".join(problemas[:5]))
    return paquete


def _referencias(p: dict) -> dict[str, str]:
    """ruta → rol que el paquete espera para cada archivo que referencia."""
    ref = {p["versiones_json"]: "VERSIONES"}
    for v in p["versiones"]:
        ref[v["escena"]] = "ESCENA"
        for clave, rol in (
            ("glb", "MODELO_GLB"),
            ("meta", "MODELO_META"),
            ("manifiesto", "MANIFIESTO"),
            ("bom", "BOM"),
        ):
            ref[v["modelo"][clave]] = rol
    ref[p["georeferencia"]["actual"]] = "GEORREFERENCIA"
    if p["georeferencia"]["validada"]:
        ref[p["georeferencia"]["validada"]] = "GEORREFERENCIA"
    for c in p["comparaciones"]:
        ref[c["archivo"]] = "COMPARACION"
    for h in p.get("resultados_hidraulicos", []):
        ref[h["archivo"]] = "RESULTADO_HIDRAULICO"
    for m in p.get("marcos", []):
        ref[m] = "MARCO_LEVANTAMIENTO"
    for v in p.get("vinculos", []):
        ref[v] = "VINCULO_MARCOS"
    for d in p.get("derivados_topo", []):
        ref[d["archivo"]] = "DERIVADO_TOPO"
        ref[d["salida"]] = ROL_SALIDA_TOPO[d["tipo"]]
    for q in p.get("qa_control", []):
        ref[q["archivo"]] = "QA_CONTROL"
    return ref


def validar(carpeta: Path) -> list[str]:
    """Valida un paquete en disco. Devuelve la lista de problemas (vacía = válido)."""
    carpeta = Path(carpeta)
    ruta_p = carpeta / NOMBRE_PAQUETE
    if not ruta_p.is_file():
        return [f"falta {NOMBRE_PAQUETE}"]
    try:
        p = contratos.cargar_json(ruta_p)
    except ValueError as e:
        return [f"{NOMBRE_PAQUETE} no es JSON: {e}"]
    errs = contratos.errores("project-package-1", p)
    if errs:
        return [f"contrato: {e}" for e in errs]
    out: list[str] = []
    indice = {a["ruta"]: a for a in p["archivos"]}
    if len(indice) != len(p["archivos"]):
        out.append("ruta repetida en `archivos`")
    for ruta, rol in _referencias(p).items():
        if ruta not in indice:
            out.append(f"archivo referenciado y no declarado en `archivos`: {ruta}")
        elif indice[ruta]["rol"] != rol:
            out.append(f"{ruta}: rol {indice[ruta]['rol']}, se esperaba {rol}")
    for ruta, a in indice.items():
        f = carpeta / ruta
        if not f.is_file():
            out.append(f"archivo declarado y ausente en disco: {ruta}")
            continue
        datos = f.read_bytes()
        if len(datos) != a["tamano_bytes"]:
            out.append(f"{ruta}: tamaño {len(datos)} != declarado {a['tamano_bytes']}")
        if sha_bytes(datos) != a["sha256"]:
            out.append(f"{ruta}: SHA-256 no coincide con el declarado")
    en_disco = {
        f.relative_to(carpeta).as_posix()
        for f in carpeta.rglob("*")
        if f.is_file() and f.name != NOMBRE_PAQUETE
    }
    for ruta in sorted(en_disco - set(indice)):
        out.append(f"archivo en disco sin declarar: {ruta}")
    if p["indice_sha256"] != indice_sha256(p["archivos"]):
        out.append("indice_sha256 no coincide con `archivos`")
    if out:
        return out  # el contenido solo se revisa si la integridad está bien
    return _validar_contenido(carpeta, p)


def _validar_marcos(carpeta: Path, p: dict) -> list[str]:
    """Marcos y vínculos del paquete: contrato, estado copiado = derivado (R2) y frase obligatoria del paquete."""
    out: list[str] = []
    marcos = {}
    for ruta in p.get("marcos", []):
        doc = contratos.cargar_json(carpeta / ruta)
        out += [f"{ruta}: {e}" for e in contratos.errores("survey-frame-1", doc)]
        marcos[doc.get("id")] = doc
    vinculos = {}
    for ruta in p.get("vinculos", []):
        doc = contratos.cargar_json(carpeta / ruta)
        errs = contratos.errores("frame-link-1", doc)
        out += [f"{ruta}: {e}" for e in errs]
        if not errs:
            out += [f"{ruta}: {e}" for e in kvinculo.verificar_vinculo(doc)]
        vinculos[doc.get("id")] = doc
    if out:
        return out
    hay_no_validado = False
    for ruta in p.get("marcos", []):
        doc = contratos.cargar_json(carpeta / ruta)
        v = vinculos.get(doc.get("vinculo_id"))
        destino = marcos.get(v["marco_destino_id"]) if v else None
        try:
            estado = georref_estado.verificar_marco(doc, v, destino)
        except georref_estado.ErrorIncoherente as e:
            out.append(f"{ruta}: {e}")
            continue
        hay_no_validado |= estado != "EPSG_VALIDADO"
    if hay_no_validado and not any(
        georref_estado.FRASE_NO_VALIDADA in t for t in p["que_no_demuestra"]
    ):
        out.append(f"que_no_demuestra del paquete no contiene «{georref_estado.FRASE_NO_VALIDADA}»")
    return out


def _validar_georreferencias(carpeta: Path, p: dict) -> list[str]:
    """R2 sobre toda georef del paquete cuando declara `marcos` (U1-A): contrato, marco presente y estado coherente."""
    if "marcos" not in p:
        return []
    marcos = {d["id"]: d for d in (contratos.cargar_json(carpeta / r) for r in p["marcos"])}
    vinculos = {
        d["id"]: d for d in (contratos.cargar_json(carpeta / r) for r in p.get("vinculos", []))
    }
    out: list[str] = []
    for a in p["archivos"]:
        if a["rol"] != "GEORREFERENCIA":
            continue
        ruta = a["ruta"]
        geo = contratos.cargar_json(carpeta / ruta)
        errs = contratos.errores("georeference-1", geo)
        out += [f"{ruta}: {e}" for e in errs]
        if errs:
            continue
        marco = vinculo = destino = None
        marco_id = geo.get("marco_levantamiento_id")
        if marco_id is not None:
            marco = marcos.get(marco_id)
            if marco is None:
                out.append(f"{ruta}: el marco {marco_id} no está en el paquete")
                continue
            vinculo = vinculos.get(marco.get("vinculo_id"))
            destino = marcos.get(vinculo["marco_destino_id"]) if vinculo else None
        try:
            georref_estado.verificar_georeference(geo, marco, vinculo, destino)
        except georref_estado.ErrorIncoherente as e:
            out.append(f"{ruta}: {e}")
    return out


def _validar_topografia(carpeta: Path, p: dict) -> list[str]:
    """Derivados y QA de Topografía: contrato, coherencia de SHA/tipo/marco/es_fixture con el índice del paquete."""
    out: list[str] = []
    indice = {a["ruta"]: a for a in p["archivos"]}
    ids_marcos = {contratos.cargar_json(carpeta / r).get("id") for r in p.get("marcos", [])}
    mdt: dict[str, str] = {}  # sha256 del MDT -> marco_id de su derivado
    for d in p.get("derivados_topo", []):
        doc = contratos.cargar_json(carpeta / d["archivo"])
        errs = contratos.errores("topo-derivative-1", doc)
        out += [f"{d['archivo']}: {e}" for e in errs]
        if errs:
            continue
        if doc["tipo"] != d["tipo"]:
            out.append(f"{d['archivo']}: tipo {doc['tipo']} != {d['tipo']} declarado")
        if doc["es_fixture"] != p["es_fixture"]:
            out.append(f"{d['archivo']}: es_fixture del derivado difiere del del paquete")
        if doc["salida"]["sha256"] != indice[d["salida"]]["sha256"]:
            out.append(f"{d['archivo']}: salida.sha256 no coincide con {d['salida']} del índice")
        if doc["salida"]["archivo"] != d["salida"].rsplit("/", 1)[-1]:
            out.append(f"{d['archivo']}: salida.archivo no coincide con {d['salida']}")
        if ids_marcos and doc["marco_id"] not in ids_marcos:
            out.append(
                f"{d['archivo']}: marco_id {doc['marco_id']} no está entre los marcos del paquete"
            )
        if doc["tipo"] == "MDT_COG":
            mdt[doc["salida"]["sha256"]] = doc["marco_id"]
    for q in p.get("qa_control", []):
        doc = contratos.cargar_json(carpeta / q["archivo"])
        errs = contratos.errores("qa-control-1", doc)
        out += [f"{q['archivo']}: {e}" for e in errs]
        if errs:
            continue
        if doc["estado"] != q["estado"]:
            out.append(f"{q['archivo']}: estado {doc['estado']} != {q['estado']} declarado")
        if doc["es_fixture"] != p["es_fixture"]:
            out.append(f"{q['archivo']}: es_fixture del QA difiere del del paquete")
        sha = doc["origen"]["mdt_sha256"]
        if sha not in mdt:
            out.append(
                f"{q['archivo']}: su MDT (sha256 {sha[:12]}…) no está entre los derivados del paquete"
            )
        elif mdt[sha] != doc["marco_id"]:
            out.append(f"{q['archivo']}: marco_id difiere del del derivado del MDT")
    return out


def _validar_contenido(carpeta: Path, p: dict) -> list[str]:
    out: list[str] = _validar_marcos(carpeta, p)
    if not out:
        out += _validar_georreferencias(carpeta, p)
    out += _validar_topografia(carpeta, p)
    numeros = [v["numero"] for v in p["versiones"]]
    if contratos.cargar_json(carpeta / p["versiones_json"]) != {"versiones": numeros}:
        out.append("versiones.json no coincide con `versiones`")
    for v in p["versiones"]:
        cfg = contratos.cargar_json(carpeta / v["escena"])
        for e in contratos.errores("scene-config-1", cfg):
            out.append(f"{v['escena']}: {e}")
        if cfg.get("version") != v["numero"]:
            out.append(f"{v['escena']}: version {cfg.get('version')} != {v['numero']}")
        for k in ("glb", "meta", "manifiesto"):
            if cfg.get("modelo", {}).get(k) != v["modelo"][k]:
                out.append(f"{v['escena']}: modelo.{k} no coincide con el paquete")
    for c in p["comparaciones"]:
        for e in contratos.errores("comparison-1", contratos.cargar_json(carpeta / c["archivo"])):
            out.append(f"{c['archivo']}: {e}")
    for h in p.get("resultados_hidraulicos", []):
        res = contratos.cargar_json(carpeta / h["archivo"])
        for e in contratos.errores("hydraulic-result-1", res):
            out.append(f"{h['archivo']}: {e}")
        if res.get("resultado_sha256") != h["resultado_sha256"] or res.get("estado") != h["estado"]:
            out.append(f"{h['archivo']}: estado o resultado_sha256 no coinciden con el paquete")
    return out
