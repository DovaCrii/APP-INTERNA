import asyncio

from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import render

from core import bus


async def events(request):
    q = bus.subscribe()

    async def gen():
        try:
            yield ": conectado\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            bus.unsubscribe(q)

    resp = StreamingHttpResponse(gen(), content_type="text/event-stream")
    resp["Cache-Control"] = "no-cache"
    resp["X-Accel-Buffering"] = "no"
    return resp


def auth_check(request):
    """Caddy forward_auth: 200 si trae X-Auth: ok; 401 si no."""
    if request.headers.get("X-Auth") == "ok":
        return HttpResponse("ok")
    return HttpResponse("no", status=401)


def shell(request):
    return render(request, "shell.html")


def panel(request, name):
    if name not in {"tareas", "elemento", "evidencia", "incidencia"}:
        return HttpResponse("no existe", status=404)
    return render(request, "panel.html", {"name": name})
