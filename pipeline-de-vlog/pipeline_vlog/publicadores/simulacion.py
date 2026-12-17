from __future__ import annotations

import hashlib
from pathlib import Path

from .base import Publicador


class PublicadorSimulado(Publicador):
    """No publica nada: comprueba que el archivo existe y devuelve una URL ficticia."""

    programa_nativo = False

    def publicar(self, item: dict) -> dict:
        ruta = Path(item["ruta"])
        if not ruta.exists():
            raise FileNotFoundError(f"No existe el video {ruta}")
        falso = hashlib.sha1(item["id"].encode()).hexdigest()[:10]
        return {"id": f"sim-{falso}", "url": f"simulacion://{item['plataforma']}/{falso}"}
