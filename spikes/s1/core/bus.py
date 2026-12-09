"""Bus de eventos en memoria (1 proceso). Para el spike basta; en producción,
LISTEN/NOTIFY de PostgreSQL o similar si hay >1 proceso web."""
import asyncio
import json
import time

_subs: set[asyncio.Queue] = set()


def publish(event: dict) -> None:
    event["t"] = time.time()
    data = json.dumps(event)
    for q in list(_subs):
        try:
            q.put_nowait(data)
        except asyncio.QueueFull:
            pass


def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    _subs.add(q)
    return q


def unsubscribe(q: asyncio.Queue) -> None:
    _subs.discard(q)
