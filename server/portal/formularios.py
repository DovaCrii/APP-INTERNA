"""Formulario de ingreso (encargo 31, T3). No autentica: eso lo hace `authenticate()` en la vista."""

from __future__ import annotations

from core.entradas import MSJ_NULO, tiene_caracter_no_permitido
from django import forms

#: largo del campo `username` de Django; uno más largo no puede ser una cuenta.
LARGO_USUARIO_MAX = 150


class FormularioIngreso(forms.Form):
    username = forms.CharField(error_messages={"required": "Ingrese su usuario."})
    password = forms.CharField(strip=False, error_messages={"required": "Ingrese su contraseña."})

    def clean(self):
        datos = super().clean()
        for campo, valor in list(datos.items()):
            if tiene_caracter_no_permitido(valor):
                self.add_error(campo, MSJ_NULO)  # la vista muestra el mensaje común de credenciales
        return datos


class FormularioContrasena(forms.Form):
    """Cambio de contraseña. Las reglas de la nueva las aplica la vista con `validate_password`."""

    actual = forms.CharField(
        strip=False, error_messages={"required": "Ingrese su contraseña actual."}
    )
    nueva = forms.CharField(
        strip=False, error_messages={"required": "Ingrese la contraseña nueva."}
    )
    repetir = forms.CharField(
        strip=False, error_messages={"required": "Repita la contraseña nueva."}
    )

    def clean(self):
        datos = super().clean()
        for campo, valor in list(datos.items()):
            if tiene_caracter_no_permitido(valor):
                self.add_error(campo, MSJ_NULO)
        return datos


class _SinNulos(forms.Form):
    def clean(self):
        datos = super().clean()
        for campo, valor in list(datos.items()):
            if tiene_caracter_no_permitido(valor):
                self.add_error(campo, MSJ_NULO)
        return datos


class FormularioRol(_SinNulos):
    rol = forms.CharField(error_messages={"required": "Elija un rol."})


class FormularioPersona(FormularioRol):
    usuario = forms.CharField(
        max_length=LARGO_USUARIO_MAX, error_messages={"required": "Ingrese el usuario."}
    )


class FormularioInvitar(FormularioPersona):
    nombre = forms.CharField(max_length=150, error_messages={"required": "Ingrese el nombre."})


class FormularioAceptar(_SinNulos):
    password = forms.CharField(strip=False, error_messages={"required": "Ingrese una contraseña."})
    repetir = forms.CharField(strip=False, error_messages={"required": "Repita la contraseña."})


class FormularioCrearCuenta(_SinNulos):
    """Registro libre (encargo 62). Formato y reglas de la contraseña: `accounts.registro_libre.validar`."""

    nombre = forms.CharField(error_messages={"required": "Ingrese su nombre y apellido."})
    correo = forms.CharField(error_messages={"required": "Ingrese su correo de la oficina."})
    usuario = forms.CharField(error_messages={"required": "Ingrese un usuario."})
    password = forms.CharField(strip=False, error_messages={"required": "Ingrese una contraseña."})
    repetir = forms.CharField(strip=False, error_messages={"required": "Repita la contraseña."})
