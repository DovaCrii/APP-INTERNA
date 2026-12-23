"""Formulario de ingreso (encargo 31, T3). No autentica: eso lo hace `authenticate()` en la vista."""

from __future__ import annotations

from django import forms

#: largo del campo `username` de Django; uno más largo no puede ser una cuenta.
LARGO_USUARIO_MAX = 150


class FormularioIngreso(forms.Form):
    username = forms.CharField(error_messages={"required": "Ingrese su usuario."})
    password = forms.CharField(strip=False, error_messages={"required": "Ingrese su contraseña."})
