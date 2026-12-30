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

from django.conf import settings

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

#: Rol de AeroBim -> códigos de `Membership.rol` equivalentes (alias, sin migración; ficha C4D, D-2).
#: DIRECCION no es un rol de AeroBim (allí es un grupo de notificación); aquí se trata como Coordinador BIM.
PERFIL_AEROBIM = {
    "Administrador": frozenset({ADMIN}),
    "Coordinador BIM": frozenset({COORDINADOR, DIRECCION}),
    "Proyectista": frozenset({ESPECIALISTA, MODELADOR, TOPOGRAFO}),
    "Revisor": frozenset({REVISOR}),
    "Mandante": frozenset({CLIENTE_OBSERVADOR}),
}

#: Perfil del kernel de seguimiento (`jej_kernel.seguimiento.ROLES`) de cada nombre de AeroBim.
_CODIGO_KERNEL = {
    "Administrador": "AD",
    "Coordinador BIM": "CO",
    "Proyectista": "PR",
    "Revisor": "RV",
    "Mandante": "MA",
}
PERFIL_KERNEL = {
    rol: _CODIGO_KERNEL[nombre] for nombre, roles_ in PERFIL_AEROBIM.items() for rol in roles_
}


def nombre_perfil(rol: str | None) -> str | None:
    """Nombre de AeroBim (Administrador, Coordinador BIM, …) de un `Membership.rol`."""
    for nombre, roles_ in PERFIL_AEROBIM.items():
        if rol in roles_:
            return nombre
    return None


def perfil_kernel(rol: str | None) -> str | None:
    """AD/CO/PR/RV/MA para el kernel de seguimiento; None si no hay membresía (no opera)."""
    return PERFIL_KERNEL.get(rol)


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
    # Seguimiento 4D / avance C3 (ficha C4D): importa y emite el Coordinador BIM; declara Coordinador o
    # Proyectista; verifica el Revisor. Las acciones sobre incidencias viven en `jej_kernel.seguimiento`.
    "seguimiento.importar_cronograma": frozenset({COORDINADOR, DIRECCION}),
    "seguimiento.emitir_corte": frozenset({COORDINADOR, DIRECCION}),
    "seguimiento.declarar_avance": frozenset({COORDINADOR, DIRECCION} | _PROYECTISTAS),
    "seguimiento.verificar_avance": frozenset({REVISOR}),
    "seguimiento.anular_avance": frozenset({COORDINADOR, DIRECCION}),
    "seguimiento.ver_avance": frozenset({COORDINADOR, DIRECCION, REVISOR} | _PROYECTISTAS),
    # Archivos 3D (encargo 42): ven los mismos roles de `topo.ver`; el Mandante no.
    "visor.ver": frozenset({ADMIN, COORDINADOR, DIRECCION, REVISOR} | _PROYECTISTAS),
    # Cargar, organizar, retirar y fijar miniatura en Archivos 3D (ADR 0054). En SOFOS Viewer se suma ADMIN.
    "visor.publicar": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    # Topografía y georreferencia (ficha UI Topo/G1, D-U2/D-U3). ADMIN solo lee (como `diseno.*`).
    # CLIENTE_OBSERVADOR (Mandante) no figura: lo compartido lo proyecta la vista (T13), no la matriz.
    # `georref.validar` exige además validador != declarante (regla de servicio, `mismo_actor`).
    "topo.ver": frozenset({ADMIN, COORDINADOR, DIRECCION, REVISOR} | _PROYECTISTAS),
    "topo.subir": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    "topo.importar_aerogeo": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    "topo.procesar": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    "georref.declarar": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    "georref.confirmar_vinculo": frozenset({COORDINADOR, DIRECCION, TOPOGRAFO}),
    "georref.validar": frozenset({COORDINADOR, DIRECCION, REVISOR}),
    "topo.publicar": frozenset({COORDINADOR, DIRECCION, REVISOR}),
    "topo.compartir_mandante": frozenset({COORDINADOR, DIRECCION}),
    "topo.archivar": frozenset({COORDINADOR, DIRECCION}),
}


class AccionDesconocida(KeyError):
    """Una acción que no está en la matriz: se rechaza, nunca se permite por omisión."""


def roles_con(accion: str) -> frozenset[str]:
    try:
        permitidos = ACCIONES[accion]
    except KeyError:
        raise AccionDesconocida(accion) from None
    if accion == "visor.publicar" and settings.VISOR_ADMIN_PUBLICA:
        permitidos = permitidos | {ADMIN}
    return permitidos


def puede(rol: str | None, accion: str) -> bool:
    return rol in roles_con(accion)


def mismo_actor(revisor_id, autor_id) -> bool:
    """Regla «revisor ≠ autor»: quien revisa no puede ser quien escribió."""
    return revisor_id is not None and revisor_id == autor_id
