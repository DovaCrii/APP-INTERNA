from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from accounts import bloqueo


class BackendConBloqueo(ModelBackend):
    """`ModelBackend` con bloqueo por fallos. Protege la API y también `/admin/`."""

    def user_can_authenticate(self, user):
        """En producción el superusuario no entra por la web: ni ingresa ni conserva sesión (U2)."""
        if user.is_superuser and not settings.INGRESO_SUPERUSUARIO:
            return False
        return super().user_can_authenticate(user)

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if username is None or password is None:
            return None
        if not bloqueo.reservar_intento(username):  # cuenta el intento ANTES de mirar la contraseña
            raise PermissionDenied  # Django lo traduce a «no autenticado»
        usuario = super().authenticate(request, username=username, password=password, **kwargs)
        if usuario is None:
            bloqueo.registrar_fallo(username)
        else:
            bloqueo.registrar_exito(username)
        return usuario
