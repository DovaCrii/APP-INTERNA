import httpx, time, statistics
c = httpx.Client(base_url="http://127.0.0.1:8080", timeout=30)
def run(path, n=200):
    ts=[]
    for _ in range(n):
        t=time.perf_counter(); r=c.get(path); ts.append((time.perf_counter()-t)*1000)
    ts.sort(); return round(ts[n//2],1), round(ts[int(n*.95)],1)
print("items secuencial p50,p95 ms:", run("/api/items?limit=50"))
print("shell (sin DB) p50,p95 ms:", run("/panel/tareas"))
c2 = httpx.Client(base_url="http://127.0.0.1:8000", timeout=30)
t=time.perf_counter()
for _ in range(100): c2.get("/api/items?limit=50")
print("directo a uvicorn (sin Caddy) ms/req:", round((time.perf_counter()-t)*10,1))
