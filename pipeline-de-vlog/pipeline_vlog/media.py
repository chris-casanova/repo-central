"""Envoltorios finos sobre ffprobe y ffmpeg."""
from __future__ import annotations

import json
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def require_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise FFmpegError(
                f"No encuentro '{tool}'. Instálalo (Mac: brew install ffmpeg · Ubuntu: sudo apt install ffmpeg)."
            )


def run(cmd: list[str], *, capture: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=capture, text=True)
    if proc.returncode != 0:
        tail = (proc.stderr or "")[-1500:]
        raise FFmpegError(f"Falló: {' '.join(cmd[:6])} …\n{tail}")
    return proc


@lru_cache(maxsize=1)
def available_filters() -> frozenset[str]:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    names = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and "->" in parts[2]:
            names.add(parts[1])
    return frozenset(names)


def probe(path: str | Path) -> dict:
    """Devuelve metadatos útiles de un video."""
    proc = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ])
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise FFmpegError(f"{path} no tiene pista de video")

    rotation = 0
    for sd in video.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(float(sd["rotation"]))
    if not rotation and "rotate" in (video.get("tags") or {}):
        rotation = int(video["tags"]["rotate"])
    w, h = int(video.get("width", 0)), int(video.get("height", 0))
    if abs(rotation) % 180 == 90:
        w, h = h, w

    fps = 0.0
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
    num, _, den = rate.partition("/")
    try:
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 0.0

    duration = float(fmt.get("duration") or video.get("duration") or 0.0)
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    creation = tags.get("creation_time") or tags.get("com.apple.quicktime.creationdate")
    return {
        "duracion": duration,
        "ancho": w,
        "alto": h,
        "fps": round(fps, 3),
        "rotacion": rotation,
        "tiene_audio": audio is not None,
        "creado": creation,
        "codec": video.get("codec_name"),
    }


def media_duration(path: str | Path) -> float:
    proc = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(proc.stdout.strip() or 0)
