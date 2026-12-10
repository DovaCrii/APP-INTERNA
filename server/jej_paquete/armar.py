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
FRASE_MARCOS = (
    f"{georref_estado.FRASE_NO_VALIDADA}: los marcos de levantamiento del paquete son FIXTURE y la plataforma "
    "no valida EPSG ni datum."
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


def armar_fx(
    salida: Path,
    *,
    hidraulica: bool = True,
    ruta_hidraulica: Path | None = None,
    marcos: bool = False,
) -> dict:
    """Arma un paquete FIXTURE en `salida` (carpeta nueva o vacía) y devuelve el `paquete.json`.

    `marcos=True` suma los marcos de levantamiento y el vínculo FIXTURE (roles MARCO_LEVANTAMIENTO y VINCULO_MARCOS);
    por defecto el paquete no cambia."""
    salida = Path(salida)
    if salida.exists() and any(salida.iterdir()):
        raise ErrorPaquete(f"{salida} no está vacía: no se sobrescribe un paquete")
    salida.mkdir(parents=True, exist_ok=True)
    _, rutas = generar_datos_visor(salida)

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
        _archivo(salida, "georef-validada.json", "GEORREFERENCIA"),
        _archivo(salida, "comparacion-v1-v2.json", "COMPARACION"),
    ]
    rutas_marcos: list[str] = []
    rutas_vinculos: list[str] = []
    if marcos:
        for nombre in MARCOS_FX:
            doc = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / nombre)
            destino = f"marcos/{doc['id']}.json"
            (salida / "marcos").mkdir(exist_ok=True)
            (salida / destino).write_bytes(
                (contratos.DIR_FIXTURES / "georref" / nombre).read_bytes()
            )
            rutas_marcos.append(destino)
            archivos.append(_archivo(salida, destino, "MARCO_LEVANTAMIENTO"))
        for nombre in VINCULOS_FX:
            doc = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / nombre)
            destino = f"vinculos/{doc['id']}.json"
            (salida / "vinculos").mkdir(exist_ok=True)
            (salida / destino).write_bytes(
                (contratos.DIR_FIXTURES / "georref" / nombre).read_bytes()
            )
            rutas_vinculos.append(destino)
            archivos.append(_archivo(salida, destino, "VINCULO_MARCOS"))
    fuentes = {v["route_sha256"] for v in versiones}
    fuentes.add(sha_bytes(TOLERANCIA_C1.read_bytes()))
    paquete: dict = {
        "schema": "jej.project-package/1",
        "es_fixture": True,
        "proyecto": PROYECTO_FX,
        "linea": LINEA_FX,
        "versiones_json": "versiones.json",
        "versiones": versiones,
        "georeferencia": {"actual": "georef.json", "validada": "georef-validada.json"},
        "comparaciones": [
            {"tipo": "C1", "a": "v1", "b": "v2", "archivo": "comparacion-v1-v2.json"}
        ],
    }
    if marcos:
        paquete["marcos"], paquete["vinculos"] = rutas_marcos, rutas_vinculos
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
            "que_no_demuestra": [*QUE_NO_DEMUESTRA, *([FRASE_MARCOS] if marcos else [])],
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


def _validar_contenido(carpeta: Path, p: dict) -> list[str]:
    out: list[str] = _validar_marcos(carpeta, p)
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
