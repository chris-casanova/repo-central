"""Etapa 1: encontrar las grabaciones del periodo y armar el manifiesto."""
from __future__ import annotations

import hashlib
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .corrida import Corrida, write_json
from .media import FFmpegError, probe

log = logging.getLogger(__name__)


def huella(path: Path) -> str:
    """Huella rápida: tamaño + primer y último MB. Suficiente para no reprocesar."""
    h = hashlib.sha1()
    size = path.stat().st_size
    h.update(str(size).encode())
    with path.open("rb") as fh:
        h.update(fh.read(1 << 20))
        if size > 2 << 20:
            fh.seek(-(1 << 20), 2)
            h.update(fh.read(1 << 20))
    return h.hexdigest()[:12]


def fecha_grabacion(path: Path, meta: dict, tz: ZoneInfo) -> datetime:
    """Usa la fecha que guarda la cámara; si no hay, la fecha de modificación del archivo."""
    raw = meta.get("creado")
    if raw:
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt.year > 1971:  # algunas cámaras guardan 1970 cuando no tienen reloj
                return dt.astimezone(tz)
        except ValueError:
            pass
    return datetime.fromtimestamp(path.stat().st_mtime, tz)


def ingerir(entrada: Path, corrida: Corrida, cfg: dict) -> dict:
    entrada = Path(entrada).expanduser()
    if not entrada.exists():
        raise FileNotFoundError(f"No existe la carpeta de entrada: {entrada}")
    tz = ZoneInfo(cfg["proyecto"]["zona_horaria"])
    exts = {e.lower() for e in cfg["ingesta"]["extensiones"]}
    patron = "**/*" if cfg["ingesta"]["recursivo"] else "*"
    archivos = sorted(p for p in entrada.glob(patron) if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("."))

    clips, descartados = [], []
    for p in archivos:
        try:
            meta = probe(p)
        except FFmpegError as e:
            descartados.append({"archivo": str(p), "motivo": f"no se pudo leer: {e}".splitlines()[0]})
            continue
        grabado = fecha_grabacion(p, meta, tz)
        if not (corrida.desde <= grabado.date() <= corrida.hasta):
            descartados.append({"archivo": str(p), "motivo": f"fuera del periodo ({grabado.date()})"})
            continue
        if meta["duracion"] < cfg["ingesta"]["duracion_min_seg"]:
            descartados.append({"archivo": str(p), "motivo": "demasiado corto"})
            continue
        clips.append({
            "id": f"c{len(clips) + 1:03d}_{huella(p)}",
            "ruta": str(p.resolve()),
            "nombre": p.name,
            "grabado": grabado.isoformat(timespec="seconds"),
            **meta,
        })

    clips.sort(key=lambda c: c["grabado"])
    # reenumerar en orden cronológico manteniendo la huella
    for i, c in enumerate(clips, 1):
        c["id"] = f"c{i:03d}_{c['id'].split('_', 1)[1]}"

    manifiesto = {
        "corrida": corrida.id,
        "entrada": str(entrada.resolve()),
        "desde": corrida.desde.isoformat(),
        "hasta": corrida.hasta.isoformat(),
        "clips": clips,
        "descartados": descartados,
        "duracion_total": round(sum(c["duracion"] for c in clips), 2),
    }
    write_json(corrida.manifiesto, manifiesto)
    corrida.marcar("ingesta", clips=len(clips), descartados=len(descartados))
    log.info("Ingesta: %d clips del periodo, %d descartados", len(clips), len(descartados))
    return manifiesto


def parse_fecha(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except ValueError as e:
        raise ValueError(f"Fecha inválida '{s}', usa AAAA-MM-DD") from e
