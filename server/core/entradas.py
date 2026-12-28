"""Rechazo común de texto que la base no admite (encargo 34, hallazgo 9).

PostgreSQL no guarda ni compara texto con el byte NUL (daría 500); SQLite sí lo acepta. Las dos API lo rechazan
con 422 antes de llegar a la vista, con `api.add_decorator(rechazar_nulos)`: corre después de autenticar y de
validar el cuerpo, y revisa rutas, consulta, cuerpo y campos de formulario (claves incluidas).
"""

from __future__ import annotations

from functools import wraps

from django.core.exceptions import ValidationError
from pydantic import BaseModel

MSJ_NULO = "El texto tiene un carácter no permitido."


def tiene_nulo(valor) -> bool:
    if isinstance(valor, str):
        return "\x00" in valor
    if isinstance(valor, BaseModel):
        return tiene_nulo(valor.model_dump())
    if isinstance(valor, dict):
        return any(tiene_nulo(k) or tiene_nulo(v) for k, v in valor.items())
    if isinstance(valor, list | tuple):
        return any(tiene_nulo(v) for v in valor)
    return False


def rechazar_nulos(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if tiene_nulo(args) or tiene_nulo(kwargs):
            raise ValidationError(MSJ_NULO)
        return vista(request, *args, **kwargs)

    return envoltura
