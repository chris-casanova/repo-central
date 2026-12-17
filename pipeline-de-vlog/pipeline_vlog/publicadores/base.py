from __future__ import annotations

import json
import os
from pathlib import Path


class NoConfigurado(RuntimeError):
    """Faltan credenciales o configuración para publicar de verdad."""


class Publicador:
    #: True si la plataforma acepta subir antes y publicar sola a la hora indicada
    programa_nativo = False

    def __init__(self, plataforma: dict, cfg: dict, carpeta_corrida: Path):
        self.plataforma = plataforma
        self.cfg = cfg
        self.carpeta = Path(carpeta_corrida)

    def verificar(self) -> None:
        """Lanza NoConfigurado si no se puede publicar."""

    def publicar(self, item: dict) -> dict:  # pragma: no cover - interfaz
        raise NotImplementedError


def dir_credenciales() -> Path:
    base = Path(os.environ.get("VLOG_CREDENCIALES", Path.home() / ".config" / "pipeline-de-vlog"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def leer_credencial(nombre: str) -> dict | None:
    p = dir_credenciales() / f"{nombre}.json"
    return json.loads(p.read_text()) if p.exists() else None


def guardar_credencial(nombre: str, datos: dict) -> Path:
    p = dir_credenciales() / f"{nombre}.json"
    p.write_text(json.dumps(datos, indent=2))
    os.chmod(p, 0o600)
    return p
