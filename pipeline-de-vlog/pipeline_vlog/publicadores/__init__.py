"""Adaptadores de publicación por plataforma.

Cada adaptador recibe una publicación del plan y devuelve {"id": ..., "url": ...}.
"""
from __future__ import annotations

from .base import NoConfigurado, Publicador
from .manual import PublicadorManual
from .simulacion import PublicadorSimulado
from .tiktok import PublicadorTikTok
from .youtube import PublicadorYouTube

API = {
    "youtube": PublicadorYouTube,
    "youtube_shorts": PublicadorYouTube,
    "tiktok": PublicadorTikTok,
}


def obtener(plataforma: dict, cfg: dict, carpeta_corrida, real: bool) -> Publicador:
    if not real:
        return PublicadorSimulado(plataforma, cfg, carpeta_corrida)
    if plataforma.get("metodo", "api") == "manual" or plataforma["nombre"] not in API:
        return PublicadorManual(plataforma, cfg, carpeta_corrida)
    return API[plataforma["nombre"]](plataforma, cfg, carpeta_corrida)


__all__ = ["obtener", "Publicador", "NoConfigurado"]
