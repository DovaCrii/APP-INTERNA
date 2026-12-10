"""Carga S1b: copia de spikes/s1/load_test.py (mismo modelo de usuario y mezcla 70/20/10).

Cambios respecto al original (los únicos): --warmup (descarta las primeras muestras),
--base por defecto 127.0.0.1:8000 (sin Caddy) y --out por defecto. La latencia de PATCH incluye,\ncomo en S1, el GET previo de limit=200.
Uso: python load_test.py --base http://127.0.0.1:8000 --users 30 --minutes 1 --warmup 5 --out x.json
"""

import argparse
import asyncio
import json
import random
import time

import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--users", type=int, default=30)
ap.add_argument("--minutes", type=float, default=1.0)
ap.add_argument("--warmup", type=float, default=5.0, help="segundos descartados al inicio")
ap.add_argument("--out", default="bench_s1b.json")
args = ap.parse_args()

lat = {"list": [], "create": [], "patch": []}
errors = {"locked": 0, "5xx": 0, "other": 0, "409": 0}
sse_lat = []
sse_connected = 0
stop = asyncio.Event()
t_inicio = 0.0  # se fija al arrancar los usuarios; las muestras previas a el + warmup se descartan


def pct(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))]


async def user(i, client):
    ids = []
    while not stop.is_set():
        r = random.random()
        t0 = time.perf_counter()
        try:
            if r < 0.70 or not ids:
                resp = await client.get("/api/items?limit=50")
                kind = "list"
                if resp.status_code == 200 and not ids:
                    ids = [x["id"] for x in resp.json()][:20]
            elif r < 0.90:
                resp = await client.post(
                    "/api/items", json={"title": f"u{i}-{random.random():.4f}"}
                )
                kind = "create"
                if resp.status_code == 200:
                    ids.append(resp.json()["id"])
            else:
                iid = random.choice(ids)
                g = await client.get("/api/items?limit=200")
                cur = next((x for x in g.json() if x["id"] == iid), None)
                if not cur:
                    continue
                resp = await client.patch(
                    f"/api/items/{iid}",
                    json={"status": random.choice(["abierta", "en curso", "cerrada"])},
                    headers={"If-Match": str(cur["version"])},
                )
                kind = "patch"
                if resp.status_code == 409:
                    errors["409"] += 1
            dt = (time.perf_counter() - t0) * 1000
            if time.perf_counter() - t_inicio < args.warmup:
                await asyncio.sleep(random.uniform(0.5, 1.5))
                continue
            if resp.status_code >= 500:
                errors["5xx"] += 1
                if "locked" in resp.text.lower():
                    errors["locked"] += 1
            elif resp.status_code in (200,) or resp.status_code == 409:
                lat[kind].append(dt)
            else:
                errors["other"] += 1
        except Exception:  # noqa: BLE001
            errors["other"] += 1
        await asyncio.sleep(random.uniform(0.5, 1.5))


async def sse_client(i):
    global sse_connected
    async with httpx.AsyncClient(base_url=args.base, timeout=None) as c:
        try:
            async with c.stream("GET", "/events") as resp:
                sse_connected += 1
                async for line in resp.aiter_lines():
                    if stop.is_set():
                        break
                    if line.startswith("data:"):
                        ev = json.loads(line[5:])
                        if "t" in ev:
                            sse_lat.append((time.time() - ev["t"]) * 1000)
        except Exception:  # noqa: BLE001
            pass


async def prober(client):
    """Crea un item cada 5 s y mide cuánto tarda en llegar el evento SSE."""
    while not stop.is_set():
        await asyncio.sleep(5)
        # El evento item_created lleva t del servidor; lo contamos como probe.
        await client.post("/api/items", json={"title": "probe"})


async def main():
    global t_inicio
    limits = httpx.Limits(max_connections=200)
    async with httpx.AsyncClient(base_url=args.base, timeout=30, limits=limits) as client:
        # parche: contar item_created como 'probe' en el SSE
        tasks = [asyncio.create_task(sse_client(i)) for i in range(args.users)]
        await asyncio.sleep(2)
        t_inicio = time.perf_counter()
        users = [asyncio.create_task(user(i, client)) for i in range(args.users)]
        probe = asyncio.create_task(prober(client))
        await asyncio.sleep(args.minutes * 60)
        stop.set()
        await asyncio.gather(*users, return_exceptions=True)
        probe.cancel()
        for t in tasks:
            t.cancel()

    out = {
        "usuarios": args.users,
        "minutos": args.minutes,
        "sse_conectados": sse_connected,
        "errores": errors,
        "latencia_ms": {
            k: {"n": len(v), "p50": pct(v, 0.5), "p95": pct(v, 0.95), "max": max(v) if v else None}
            for k, v in lat.items()
        },
        "sse_ms": {
            "n": len(sse_lat),
            "p50": pct(sse_lat, 0.5),
            "p95": pct(sse_lat, 0.95),
            "max": max(sse_lat) if sse_lat else None,
        },
    }
    print(json.dumps(out, indent=2))
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)


asyncio.run(main())
