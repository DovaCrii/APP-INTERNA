"""Job pesado de prueba: CPU (numpy) + escrituras en lote a SQLite."""
import time

import numpy as np
from django.tasks import task

from core.models import JobResult


@task()
def heavy(name: str, seconds: int = 20) -> str:
    t0 = time.time()
    rng = np.random.default_rng(1)
    n = 0
    while time.time() - t0 < seconds:
        a = rng.random((600, 600))
        v = float(np.linalg.norm(a @ a))
        JobResult.objects.bulk_create(
            [JobResult(job=name, n=n + i, value=v) for i in range(50)]
        )
        n += 50
    return f"{name}: {n} filas en {time.time() - t0:.1f}s"
