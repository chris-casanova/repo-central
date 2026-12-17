"""Una "corrida" es el procesamiento de un periodo: todo vive en su carpeta.

salida/<AAAA-MM-DD>_<AAAA-MM-DD>/
    manifiesto.json     clips encontrados (ingesta)
    analisis/           un json (y .srt) por clip
    momentos.json       segmentos elegidos
    render/             videos finales, miniaturas, subtítulos
    salidas.json        lista de videos renderizados
    plan.json / plan.csv / plan.ics
    preview.html / resumen.md
    publicaciones.log   bitácora de publicaciones (simuladas o reales)
    estado.json         qué etapas ya corrieron
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ETAPAS = ["ingesta", "analisis", "momentos", "recorte", "plan", "preview", "publicacion"]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, default=str)
    os.replace(tmp, path)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


class Corrida:
    def __init__(self, base: Path, desde: date, hasta: date):
        if hasta < desde:
            raise ValueError("La fecha 'hasta' no puede ser antes que 'desde'")
        self.desde, self.hasta = desde, hasta
        self.id = f"{desde.isoformat()}_{hasta.isoformat()}"
        self.dir = Path(base) / self.id
        self.dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def desde_id(cls, base: Path, corrida_id: str) -> "Corrida":
        a, _, b = corrida_id.partition("_")
        return cls(base, date.fromisoformat(a), date.fromisoformat(b))

    @classmethod
    def ultima(cls, base: Path) -> "Corrida":
        base = Path(base)
        candidatas = sorted(p.name for p in base.glob("????-??-??_????-??-??") if p.is_dir()) if base.exists() else []
        if not candidatas:
            raise FileNotFoundError(f"No hay corridas en {base}. Corre primero: vlog procesar …")
        return cls.desde_id(base, candidatas[-1])

    # rutas
    @property
    def manifiesto(self) -> Path: return self.dir / "manifiesto.json"
    @property
    def dir_analisis(self) -> Path: return self.dir / "analisis"
    @property
    def momentos(self) -> Path: return self.dir / "momentos.json"
    @property
    def dir_render(self) -> Path: return self.dir / "render"
    @property
    def salidas(self) -> Path: return self.dir / "salidas.json"
    @property
    def plan(self) -> Path: return self.dir / "plan.json"
    @property
    def preview(self) -> Path: return self.dir / "preview.html"
    @property
    def bitacora(self) -> Path: return self.dir / "publicaciones.log"
    @property
    def estado_path(self) -> Path: return self.dir / "estado.json"

    def estado(self) -> dict:
        return read_json(self.estado_path, {"corrida": self.id, "etapas": {}})

    def marcar(self, etapa: str, **info: Any) -> None:
        est = self.estado()
        est["etapas"][etapa] = {"terminada": datetime.now(timezone.utc).isoformat(timespec="seconds"), **info}
        write_json(self.estado_path, est)

    def hecha(self, etapa: str) -> bool:
        return etapa in self.estado().get("etapas", {})
