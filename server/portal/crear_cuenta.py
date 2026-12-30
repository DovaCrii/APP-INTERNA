"""Crear la propia cuenta en SOFOS Viewer (encargo 62). Pública; 404 con el registro apagado.

Lo que la cuenta puede hacer lo decide el servidor: cualquier otro campo del envío (tipo, rol, proyecto) se ignora.
"""

from __future__ import annotations

from accounts import registro_libre
from django.conf import settings
from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from portal.acceso import pagina_404
from portal.formularios import FormularioCrearCuenta

MSJ_REPETIR = "Las contraseñas no coinciden."
MSJ_DEMASIADOS = "Demasiados intentos. Espere {n} {unidad}."
MSJ_NO_DISPONIBLE = "El registro no está disponible por ahora. Avise al administrador."
CAMPOS = ("nombre", "correo", "usuario", "password", "repetir")


@sensitive_post_parameters("password", "repetir", "correo")
@sensitive_variables()
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def crear(request):
    if not settings.REGISTRO_LIBRE:
        return pagina_404(request)
    if request.user.is_authenticated:
        return redirect("portal:inicio")
    errores, aviso, estado = {}, "", 200
    datos = {"nombre": "", "correo": "", "usuario": ""}
    if request.method == "POST":
        formulario = FormularioCrearCuenta(request.POST)
        valido = formulario.is_valid()
        d = formulario.cleaned_data
        datos = {c: request.POST.get(c, "") for c in datos}
        if not valido:
            errores = {c: list(e) for c, e in formulario.errors.items()}
        else:
            campos = (d["nombre"], d["correo"], d["usuario"], d["password"])
            try:
                errores = registro_libre.validar(*campos)
                if d["password"] != d["repetir"]:
                    errores["repetir"] = [MSJ_REPETIR]
                if not errores:
                    user = registro_libre.registrar(*campos, request.META.get("REMOTE_ADDR", ""))
                    login(request, user, backend="accounts.backends.BackendConBloqueo")
                    # con segundo factor obligatorio sigue a activarlo
                    return redirect("portal:inicio")
            except registro_libre.Bloqueado as e:
                unidad = "minuto" if e.minutos == 1 else "minutos"
                aviso, estado = MSJ_DEMASIADOS.format(n=e.minutos, unidad=unidad), 429
            except registro_libre.NoDisponible:
                aviso, estado = MSJ_NO_DISPONIBLE, 503
            except ValidationError as e:
                errores = e.message_dict
        if errores:
            estado = 422
    contexto = {
        "datos": datos,
        "dominio": settings.REGISTRO_DOMINIO,
        "errores": errores,
        "aviso": aviso,
        "foco": next((c for c in CAMPOS if c in errores), ""),
    }
    return render(request, "portal/crear_cuenta.html", contexto, status=estado)
