"""Ejecuta un proceso y mide duración y pico de memoria (Windows, sin dependencias). Spike E42 T0.

  python -I medir.py <comando> [args...]
"""

import ctypes
import json
import subprocess
import sys
import time
from ctypes import wintypes


class Contadores(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (n, ctypes.c_size_t) for n in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]


psapi = ctypes.WinDLL("psapi")
psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Contadores), wintypes.DWORD]

inicio = time.perf_counter()
p = subprocess.Popen(sys.argv[1:], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
p.wait()
segundos = time.perf_counter() - inicio
c = Contadores(cb=ctypes.sizeof(Contadores))
if not psapi.GetProcessMemoryInfo(int(p._handle), ctypes.byref(c), c.cb):
    raise ctypes.WinError()
print(json.dumps({"codigo": p.returncode, "segundos": round(segundos, 2),
                  "pico_ram_mb": round(c.PeakWorkingSetSize / 2**20, 1),
                  "pico_commit_mb": round(c.PeakPagefileUsage / 2**20, 1)}))
sys.exit(p.returncode)
