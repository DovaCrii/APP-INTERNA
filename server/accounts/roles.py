"""Matriz única de roles y acciones, como dato. Sin Django: se puede probar sola.

Portado de AeroBim b7ded835434255c1bff86dbffa71ec873d92495e services/api/apps/accounts/roles.py — MIT © 2026 Cristóbal Muñoz — DovaCrii

Adaptación (decisión de implementación, ver informe): AeroBim guarda la matriz como `Group` +
permisos de modelo de Django; APP-INTERNA ya tiene el rol por proyecto en `Membership.rol` y la
política de diseño en `design.services`. Aquí hay UNA sola matriz acción -> roles y las dos partes
(diseño y registro) la consultan. Los códigos de rol son los de `Membership.ROLES` (no se renombran);
`PERFIL_AEROBIM` dice a qué rol de AeroBim corresponde cada uno.

Lección que viene con el código: un rol de solo lectura NUNCA es «todo permiso `view_*`»; es una lista
blanca explícita. `CLIENTE_OBSERVADOR` (Mandante) no tiene acción alguna en esta versión: no existe
aún el estado «publicado» que permita mostrarle solo lo emitido (decisión de diseño pendiente).
"""

from __future__ import annotations

ADMIN = "ADMIN"
DIRECCION = "DIRECCION"
COORDINADOR = "COORDINADOR"
ESPECIALISTA = "ESPECIALISTA"
MODELADOR = "MODELADOR"
TOPOGRAFO = "TOPOGRAFO"
REVISOR = "REVISOR"
CLIENTE_OBSERVADOR = "CLIENTE_OBSERVADOR"

ROLES = (
    ADMIN,
    DIRECCION,
    COORDINADOR,
    ESPECIALISTA,
    MODELADOR,
    TOPOGRAFO,
    REVISOR,
    CLIENTE_OBSERVADOR,
)

#: Rol de AeroBim -> códigos de `Membership.rol` equivalentes. DIRECCION no es un rol de AeroBim
#: (allí es solo un grupo de notificación); aquí ya existía con permisos de diseño y se conserva.
PERFIL_AEROBIM = {
    "Administrador": frozenset({ADMIN}),
    "Coordinador BIM": frozenset({COORDINADOR}),
    "Proyectista": frozenset({ESPECIALISTA, MODELADOR, TOPOGRAFO}),
    "Revisor": frozenset({REVISOR}),
    "Mandante": frozenset({CLIENTE_OBSERVADOR}),
}

_PROYECTISTAS = {ESPECIALISTA, MODELADOR, TOPOGRAFO}

#: La matriz. Las acciones `diseno.*` son exactamente la política que ya tenía `design.services`
#: (ADMIN no figura en ellas; no se cambió). Las `registro.*` y `administracion.*` son nuevas.
ACCIONES: dict[str, frozenset[str]] = {
    "diseno.crear_editado": frozenset({MODELADOR, ESPECIALISTA, COORDINADOR}),
    "diseno.crear_importado": frozenset({MODELADOR, ESPECIALISTA, COORDINADOR, TOPOGRAFO}),
    "diseno.revisar": frozenset({REVISOR, COORDINADOR, DIRECCION}),
    "diseno.publicar": frozenset({COORDINADOR, DIRECCION, REVISOR}),
    "registro.ver": frozenset({ADMIN, DIRECCION, COORDINADOR, REVISOR} | _PROYECTISTAS),
    "registro.descargar": frozenset({ADMIN, DIRECCION, COORDINADOR, REVISOR} | _PROYECTISTAS),
    "registro.crear_entregable": frozenset({ADMIN, COORDINADOR}),
    "registro.subir_revision": frozenset({ADMIN, COORDINADOR} | _PROYECTISTAS),
    "administracion.membresias": frozenset({ADMIN}),
}


class AccionDesconocida(KeyError):
    """Una acción que no está en la matriz: se rechaza, nunca se permite por omisión."""


def roles_con(accion: str) -> frozenset[str]:
    try:
        return ACCIONES[accion]
    except KeyError:
        raise AccionDesconocida(accion) from None


def puede(rol: str | None, accion: str) -> bool:
    return rol in roles_con(accion)


def mismo_actor(revisor_id, autor_id) -> bool:
    """Regla «revisor ≠ autor»: quien revisa no puede ser quien escribió."""
    return revisor_id is not None and revisor_id == autor_id
