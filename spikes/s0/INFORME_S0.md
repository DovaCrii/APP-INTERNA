# Informe S0 — Instalación con un comando (2026-12-09)

Plan v2 §3 (spike S0). Máquina: Windows 11 Pro, PC de oficina (no es un Windows limpio: ya tenía Python 3.12, Node, uv, Git, Cargo y Docker).

## Resultado: PASA (con salvedades)
| Criterio del plan | Umbral | Medido |
|---|---|---|
| Instalación completa | ≤ 15 min | **58 s** (`pixi install`, caché fría de este equipo) |
| Reinstalación | ≤ 3 min | **< 1 s** |
| Imports OK | todos | **10/10** (`pixi run check`, exit 0) |
| PDAL funcional | — | `pdal` 3.5.5 + `Pipeline` OK |
| GDAL con COG | — | 3.13.3, 204 drivers, driver `COG` presente |

## Versiones resueltas desde conda-forge
numpy 2.4.6 · GDAL 3.13.3 · pyproj 3.7.2 · python-pdal 3.5.5 · ifcopenshell **0.8.5** · cadquery 2.8.0 · ezdxf **1.4.4** · trimesh 5.2.3 · Django **6.0.7** · uvicorn 0.48.0 · Python 3.12.16.

## Salvedades
1. **Django resolvió 6.0.7, no 6.1** (el plan asumía 6.1). conda-forge aún no lo trae o el solver lo limitó. Para S1 basta 6.0.x; si se exige 6.1, instalar vía `pip` dentro del entorno pixi (`[pypi-dependencies]`). Decidir en el ADR 0002.
2. **IfcOpenShell 0.8.5** en conda-forge frente a 0.9.0.post1 en PyPI (plan §2). Verificar si el pipeline necesita 0.9; si sí, también por PyPI.
3. **ezdxf 1.4.4** (plan: 1.4.5). Sin impacto previsible.
4. **Tamaño del entorno: ~5,8 GB** en `.pixi`. Es alto; hay que decidirlo antes de replicarlo en el servidor o en equipos de terreno (el offline/PWA no lo necesita: es solo servidor/worker).
5. **No es un Windows limpio**, así que el criterio "en un Windows limpio" queda **parcialmente verificado**. Falta probarlo en una VM o PC sin herramientas previas.
6. **Caddy y pixi se instalaron con scoop**, no desde pixi: Caddy 2.11.9 y pixi 0.86.0. No se verificó si Caddy está en conda-forge (sigue NV).
7. No se probó `cadquery` generando un sólido ni IfcOpenShell abriendo un IFC; solo importan. Eso entra en la equivalencia con el pipeline (cuando llegue el código).

## Archivos
- `pixi.toml`, `pixi.lock` y `check_imports.py` en esta carpeta.
- Desechable: no forma parte del producto.

## Decisión sugerida
S0 en verde para este equipo. Continuar con S1 (servidor) y S2 (shell persistente).
