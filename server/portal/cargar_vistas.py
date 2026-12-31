"""«Cargar proyecto» de SOFOS Viewer (ADR 0055): crear un proyecto y ver los propios donde se publica."""

from __future__ import annotations

from accounts import roles, servicios
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from projects import services

from portal import consultas
from portal.acceso import con_sesion, pagina_403

MSJ_CODIGO_REPETIDO = "Ya existe un proyecto con ese código."
MSJ_CODIGO_WINDOWS = "Ese código no sirve como nombre de carpeta en Windows. Use otro."
MSJ_CODIGO = "Use mayúsculas, números, punto o guion (hasta 32), partiendo con letra o número."


def _errores(e: ValidationError) -> dict[str, str]:
    errores = {}
    for campo, lista in e.error_dict.items():
        if campo == "codigo":
            motivo = {x.code for x in lista}
            errores[campo] = (
                MSJ_CODIGO_REPETIDO
                if "unique" in motivo
                else MSJ_CODIGO_WINDOWS
                if "windows" in motivo
                else MSJ_CODIGO
            )
        else:
            errores[campo] = " ".join(m for x in lista for m in x.messages)
    return errores


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def cargar(request):
    if not servicios.cuenta_aprobada(request.user):
        return pagina_403(request)
    datos, errores, estado = {}, {}, 200
    if request.method == "POST":
        datos = {c: request.POST.get(c, "").strip() for c in ("codigo", "nombre")}
        try:
            project = services.crear(datos["codigo"], datos["nombre"], actor=request.user)
        except ValidationError as e:
            errores, estado = _errores(e), 422
        else:
            messages.success(request, f"Proyecto {project.codigo} creado.")
            return redirect("portal:cargar")
    contexto = {
        "barra": {"proyecto": None, "seccion": "cargar"},
        "datos": datos,
        "errores": errores,
        "proyectos": [
            p
            for p in consultas.proyectos_de(request.user)
            if roles.puede(p["rol"], "visor.publicar")
        ],
    }
    return render(request, "viewer/cargar.html", contexto, status=estado)
