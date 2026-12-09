from core.models import AuditEvent


def registrar(
    accion,
    objeto_tipo,
    objeto_id,
    *,
    actor=None,
    origen="USUARIO",
    proyecto=None,
    antes=None,
    despues=None,
):
    return AuditEvent.objects.create(
        actor=actor,
        origen=origen,
        accion=accion,
        objeto_tipo=objeto_tipo,
        objeto_id=str(objeto_id),
        proyecto=proyecto,
        antes=antes,
        despues=despues,
    )
