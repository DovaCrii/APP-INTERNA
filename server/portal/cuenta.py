"""Pantallas de la propia cuenta (encargo 35): código del segundo factor, cambio de contraseña y activación."""

from __future__ import annotations

from accounts import bloqueo, servicios, totp
from accounts.models import User
from core import audit, seguridad
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from portal.acceso import con_sesion
from portal.formularios import FormularioContrasena

#: clave de sesión: contraseña correcta, falta el código. No es una sesión iniciada.
PENDIENTE = "jej_ingreso_pendiente"

MSJ_VENCIDO = "El ingreso venció. Vuelva a ingresar."
MSJ_CODIGO = "Código incorrecto."
MSJ_CODIGOS = "Demasiados códigos incorrectos. Espere {n} {unidad}."
MSJ_ACTUAL = "La contraseña actual no es correcta."
MSJ_CAMBIADA = "Contraseña cambiada. Se cerraron sus otras sesiones."
MSJ_FACTOR = "Segundo factor activo"
MSJ_ACTUALES = "Demasiados intentos con la contraseña actual. Espere {n} {unidad}."


def dejar_pendiente(request, usuario, destino: str | None) -> None:
    request.session.cycle_key()
    request.session[PENDIENTE] = {
        "usuario": usuario.pk,
        "sello": usuario.get_session_auth_hash(),  # si cambia la clave, el ingreso a medias deja de valer
        "backend": usuario.backend,
        "destino": destino or "",
        "vence": timezone.now().timestamp() + settings.SEGUNDO_FACTOR_ESPERA_SEGUNDOS,
    }


def _pendiente(request):
    """(cuenta, datos) del ingreso a medias; (None, None) si no hay o venció."""
    datos = request.session.get(PENDIENTE)
    if not datos or datos["vence"] < timezone.now().timestamp():
        return None, None
    usuario = User.objects.filter(pk=datos["usuario"], is_active=True).first()
    if usuario is None or usuario.get_session_auth_hash() != datos["sello"]:
        return None, None
    return usuario, datos


def _mensaje_fallo(usuario, resultado: str) -> str:
    if resultado != totp.BLOQUEADO:
        return MSJ_CODIGO
    n = max(1, totp.minutos_bloqueado(usuario))
    return MSJ_CODIGOS.format(n=n, unidad="minuto" if n == 1 else "minutos")


def _destino(request, bruto: str) -> str | None:
    from portal.vistas import destino_valido  # `vistas` importa este módulo

    return destino_valido(request, bruto)


@sensitive_post_parameters("codigo")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def codigo(request):
    if request.user.is_authenticated:
        return redirect("portal:inicio")
    usuario, datos = _pendiente(request)
    if usuario is None:
        if request.session.pop(PENDIENTE, None):
            messages.info(request, MSJ_VENCIDO)
        return redirect("portal:ingresar")
    error, estado = "", 200
    if request.method == "POST":
        resultado = totp.comprobar(usuario, request.POST.get("codigo", ""))
        if resultado == totp.OK:
            del request.session[PENDIENTE]
            login(request, usuario, backend=datos["backend"])
            totp.marcar_sesion(request, usuario)
            return redirect(_destino(request, datos["destino"]) or "portal:inicio")
        bloqueado = resultado == totp.BLOQUEADO
        estado = 429 if bloqueado else 200
        evento = seguridad.INGRESO_BLOQUEADO if bloqueado else seguridad.INGRESO_FALLIDO
        seguridad.registrar(evento, request, estado=estado)
        error = _mensaje_fallo(usuario, resultado)
    return render(request, "portal/codigo.html", {"error": error}, status=estado)


def _errores_de_actual(request, user, clave: str) -> tuple[list[str], int]:
    """([] si es correcta, estado HTTP). Contador propio: una sesión robada no prueba sin tope y bloquear el ingreso
    de alguien no le impide cambiar la contraseña (ni al revés)."""
    if bloqueo.reservar_cambio(user.pk):
        if user.check_password(clave):
            bloqueo.borrar_cambio(user.pk)
            return [], 200
        if not bloqueo.fallo_de_cambio(user.pk):
            seguridad.registrar(seguridad.INGRESO_FALLIDO, request, estado=200)
            return [MSJ_ACTUAL], 200
    seguridad.registrar(seguridad.INGRESO_BLOQUEADO, request, estado=429)
    n = max(1, bloqueo.minutos_de_cambio(user.pk))
    return [MSJ_ACTUALES.format(n=n, unidad="minuto" if n == 1 else "minutos")], 429


def _errores_de_cambio(user, datos) -> dict:
    errores: dict[str, list[str]] = {}
    if datos["nueva"] != datos["repetir"]:
        errores["repetir"] = ["Las contraseñas no coinciden."]
    if datos["nueva"] == datos["actual"]:
        errores["nueva"] = ["La contraseña nueva debe ser distinta de la actual."]
    else:
        try:
            validate_password(datos["nueva"], user)
        except ValidationError as e:
            errores["nueva"] = e.messages
    return errores


@sensitive_post_parameters()
@sensitive_variables()
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def contrasena(request):
    user = request.user
    es_envio = request.method == "POST"
    destino = _destino(request, (request.POST if es_envio else request.GET).get("next", ""))
    vence = user.clave_temporal_vence
    vencida = user.debe_cambiar_clave and vence is not None and vence <= timezone.now()
    errores: dict[str, list[str]] = {}
    estado = 200
    if es_envio and not vencida:
        formulario = FormularioContrasena(request.POST)
        if formulario.is_valid():
            datos = formulario.cleaned_data
            actual, estado = _errores_de_actual(request, user, datos["actual"])
            # bloqueado: no se evalúa nada más
            errores = {} if estado == 429 else _errores_de_cambio(user, datos)
            if actual:
                errores["actual"] = actual
        else:
            errores = {c: list(e) for c, e in formulario.errors.items()}
        if not errores:
            voluntario = not user.debe_cambiar_clave
            user.set_password(formulario.cleaned_data["nueva"])
            user.debe_cambiar_clave, user.clave_temporal_vence = False, None
            user.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_vence"])
            servicios.borrar_factor_pendiente(user)
            update_session_auth_hash(request, user)  # esta sigue; las demás sesiones se cierran
            audit.registrar("CLAVE_CAMBIADA", "User", user.pk, actor=user)
            if voluntario and not destino:
                messages.success(request, MSJ_CAMBIADA)
                return redirect("portal:contrasena")
            return redirect(destino or "portal:inicio")
    contexto = {
        "obligada": user.debe_cambiar_clave,
        "vencida": vencida,
        "errores": errores,
        "foco": next((c for c in ("actual", "nueva", "repetir") if c in errores), ""),
        "destino": destino or "",
    }
    if not user.debe_cambiar_clave:
        contexto["barra"] = _barra()
    return render(request, "portal/contrasena.html", contexto, status=estado)


def _barra() -> dict:
    from portal.vistas import barra_de_plataforma

    return barra_de_plataforma("cuenta")


@sensitive_post_parameters("codigo")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def segundo_factor(request):
    user = request.user
    es_envio = request.method == "POST"
    destino = _destino(request, (request.POST if es_envio else request.GET).get("next", ""))
    # voluntario: la sesión no está limitada a esta pantalla (barra lateral y «Cancelar»)
    obligado = getattr(request, "cuenta_limitada", False)
    contexto = {} if obligado else {"barra": _barra()}
    if totp.factor_activo(user) is not None:
        contexto["activo"] = True
        return render(request, "portal/segundo_factor.html", contexto)
    factor = totp.preparar(user)
    error, estado = "", 200
    if es_envio:
        resultado = totp.comprobar(user, request.POST.get("codigo", ""), activar=True)
        if resultado == totp.OK:
            request.session.cycle_key()
            totp.marcar_sesion(request, user)
            if obligado:
                return redirect(destino or "portal:inicio")
            messages.success(request, MSJ_FACTOR)
            return redirect("portal:segundo_factor")
        estado = 429 if resultado == totp.BLOQUEADO else 200
        error = _mensaje_fallo(user, resultado)
    contexto.update(
        activo=False,
        obligado=obligado,
        secreto=factor.secreto,
        clave=totp.en_grupos(factor.secreto),
        uri=totp.uri(factor.secreto, user.get_username()),
        error=error,
        destino=destino or "",
    )
    return render(request, "portal/segundo_factor.html", contexto, status=estado)
