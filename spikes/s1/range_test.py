import httpx, time
b="http://127.0.0.1:8080/files/big.bin"
r=httpx.get(b); print("sin auth:", r.status_code)
h={"X-Auth":"ok"}
r=httpx.get(b,headers={**h,"Range":"bytes=0-1023"}); print("range 1KB:", r.status_code, r.headers.get("content-range"), len(r.content))
t=time.perf_counter(); n=0
with httpx.stream("GET",b,headers={**h,"Range":"bytes=100000000-299999999"},timeout=120) as s:
    for c in s.iter_bytes(1<<20): n+=len(c)
dt=time.perf_counter()-t; print(f"rango 200MB: {n/1e6:.0f} MB en {dt:.2f}s = {n/1e6/dt:.0f} MB/s status {s.status_code}")
t=time.perf_counter(); n=0
with httpx.stream("GET",b,headers=h,timeout=300) as s:
    for c in s.iter_bytes(1<<20): n+=len(c)
dt=time.perf_counter()-t; print(f"completo 1GB: {n/1e6:.0f} MB en {dt:.2f}s = {n/1e6/dt:.0f} MB/s")
