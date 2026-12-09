"""Encola 2 jobs pesados cada 25 s durante N minutos (mantiene 2 workers ocupados)."""
import sys
import time

import httpx

minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 30
end = time.time() + minutes * 60
n = 0
while time.time() < end:
    for k in range(2):
        r = httpx.post(f"http://127.0.0.1:8080/api/jobs/heavy?name=h{n}_{k}&seconds=20", timeout=30)
        assert r.status_code == 200, r.text
    n += 1
    time.sleep(25)
print("jobs encolados:", n * 2)
