import asyncio

from django.http import StreamingHttpResponse

from s1b_app.s1bcore import bus


async def events(request):
    q = bus.subscribe()

    async def gen():
        try:
            yield ": conectado\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {data}\n\n"
                except TimeoutError:
                    yield ": ping\n\n"
        finally:
            bus.unsubscribe(q)

    resp = StreamingHttpResponse(gen(), content_type="text/event-stream")
    resp["Cache-Control"] = "no-cache"
    resp["X-Accel-Buffering"] = "no"
    return resp
