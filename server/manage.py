#!/usr/bin/env python
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    # El worker (jej_worker) vive fuera de server/: se agrega al path (ficha §1).
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
