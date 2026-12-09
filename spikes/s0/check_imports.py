"""S0: verifica que cada librería del plan importa y reporta su versión."""
import importlib
import sys
import time

MODS = [
    ("numpy", "numpy"),
    ("osgeo.gdal", "osgeo.gdal"),
    ("pyproj", "pyproj"),
    ("pdal", "pdal"),
    ("ifcopenshell", "ifcopenshell"),
    ("cadquery", "cadquery"),
    ("ezdxf", "ezdxf"),
    ("trimesh", "trimesh"),
    ("django", "django"),
    ("uvicorn", "uvicorn"),
]

fails = 0
for label, name in MODS:
    t = time.time()
    try:
        m = importlib.import_module(name)
        v = getattr(m, "__version__", None) or getattr(m, "VERSION", None) or ""
        if label == "osgeo.gdal":
            v = m.__version__
        print(f"OK   {label:14s} {v}  ({time.time() - t:.1f}s)")
    except Exception as e:  # noqa: BLE001
        fails += 1
        print(f"FAIL {label:14s} {type(e).__name__}: {e}")

print("python", sys.version.split()[0])
sys.exit(1 if fails else 0)
