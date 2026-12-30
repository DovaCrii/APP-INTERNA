"""Dejar en su lugar la carpeta de un paquete terminado. Solo biblioteca estándar.

Lo usan quien prepara el paquete (`jej_worker.preparar`) y quien lo publica (`visor.publicacion`): así el
servidor no depende del worker.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

log = logging.getLogger(__name__)

ESPERAS_PUBLICAR_S = (0.2, 0.4, 0.8, 1.6)  # 5 intentos en total
WINERROR_TRANSITORIO = (5, 32)  # acceso denegado y archivo en uso


class EntradaInvalida(ValueError):
    """El origen o lo declarado sobre él no permite preparar el paquete."""


def publicar(paquete: Path, destino: Path) -> None:
    """Renombra la carpeta terminada a su destino; reintenta si Windows la tiene tomada un momento.

    Solo renombra: nunca copia ni borra, así el destino queda completo o no existe.
    """
    for intento, espera in enumerate((*ESPERAS_PUBLICAR_S, None), start=1):
        if destino.exists():
            raise EntradaInvalida(f"el destino ya existe: {destino}")
        try:
            paquete.rename(destino)
            return
        except PermissionError as e:
            codigo = getattr(e, "winerror", None)
            if codigo not in WINERROR_TRANSITORIO or espera is None:
                raise
            log.warning(
                "reintento de publicación %d (winerror %s), espera %.1f s", intento, codigo, espera
            )
            time.sleep(espera)
