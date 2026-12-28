"""Rechazo común de texto que no se puede guardar ni mostrar (encargo 34, hallazgo 9; E41 T4).

PostgreSQL no guarda ni compara texto con el byte NUL (daría 500); SQLite sí lo acepta. Un sustituto Unicode suelto
(U+D800 a U+DFFF) no se puede codificar en UTF-8 y también da 500. Las dos API los rechazan con 422 antes de llegar a
la vista, con `api.add_decorator(rechazar_nulos)`: corre después de autenticar y de validar el cuerpo, y revisa rutas,
consulta, cuerpo y campos de formulario (claves incluidas). Las pantallas usan las mismas dos funciones.
"""

from __future__ import annotations

import re
from functools import wraps

from django.core.exceptions import ValidationError
from pydantic import BaseModel

MSJ_NULO = "El texto tiene un carácter no permitido."

_NO_PERMITIDOS = re.compile("[\x00\ud800-\udfff]")


def tiene_caracter_no_permitido(valor) -> bool:
    if isinstance(valor, str):
        return _NO_PERMITIDOS.search(valor) is not None
    if isinstance(valor, BaseModel):
        return tiene_caracter_no_permitido(valor.model_dump())
    if isinstance(valor, dict):
        return any(
            tiene_caracter_no_permitido(k) or tiene_caracter_no_permitido(v)
            for k, v in valor.items()
        )
    if isinstance(valor, list | tuple):
        return any(tiene_caracter_no_permitido(v) for v in valor)
    return False


def sin_caracteres_no_permitidos(texto: str) -> str:
    """Para filtros y textos que se devuelven a la pantalla: se quitan en vez de rechazar."""
    return _NO_PERMITIDOS.sub("", texto)


def rechazar_nulos(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if tiene_caracter_no_permitido(args) or tiene_caracter_no_permitido(kwargs):
            raise ValidationError(MSJ_NULO)
        return vista(request, *args, **kwargs)

    return envoltura
