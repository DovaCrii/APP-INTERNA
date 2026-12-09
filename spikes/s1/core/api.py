from ninja import NinjaAPI, Schema
from ninja.errors import HttpError

from core.models import Item
from core.tasks import heavy
from core import bus

api = NinjaAPI(urls_namespace="s1")


class ItemIn(Schema):
    title: str


class ItemPatch(Schema):
    status: str


def _dump(i: Item) -> dict:
    return {"id": i.id, "title": i.title, "status": i.status, "version": i.version}


@api.get("/items")
async def list_items(request, limit: int = 50):
    out = []
    async for i in Item.objects.order_by("-id")[:limit]:
        out.append(_dump(i))
    return out


@api.post("/items")
async def create_item(request, body: ItemIn):
    i = await Item.objects.acreate(title=body.title)
    bus.publish({"type": "item_created", "id": i.id})
    return _dump(i)


@api.patch("/items/{item_id}")
async def patch_item(request, item_id: int, body: ItemPatch):
    """Concurrencia optimista: If-Match con la versión esperada; 409 si cambió."""
    expected = request.headers.get("If-Match")
    if expected is None:
        raise HttpError(428, "If-Match requerido")
    updated = await Item.objects.filter(id=item_id, version=int(expected)).aupdate(
        status=body.status, version=int(expected) + 1
    )
    if not updated:
        raise HttpError(409, "versión cambiada")
    bus.publish({"type": "item_updated", "id": item_id})
    return {"ok": True, "version": int(expected) + 1}


@api.post("/jobs/heavy")
def enqueue_heavy(request, name: str, seconds: int = 20):
    r = heavy.enqueue(name, seconds)
    return {"id": str(r.id)}
