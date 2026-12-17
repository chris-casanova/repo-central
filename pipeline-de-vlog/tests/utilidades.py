"""Genera grabaciones sintéticas con ffmpeg para probar el pipeline."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

HAY_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

# Config chica para que las pruebas rendericen rápido
CFG_PRUEBA = {
    "analisis": {"transcribir": "no"},
    "momentos": {"duracion_min": 3.0, "duracion_max": 8.0, "max_por_clip": 2, "max_total": 6},
    "recorte": {
        "resolucion_horizontal": [320, 180],
        "resolucion_vertical": [180, 320],
        "preset": "ultrafast",
        "crf": 30,
        "fps": 15,
        "normalizar_audio": False,
        "trabajos": 2,
    },
    "plan": {"inicio": "2026-12-08", "horizonte_dias": 14},
}


def grabacion(destino: Path, fecha_utc: str, dur: int = 20, tramos: tuple = ((3, 9), (13, 17)),
              tamano: str = "320x180", audio: bool = True) -> Path:
    """Video de prueba: imagen en movimiento y tonos en los tramos indicados (el resto en silencio)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    expr = "+".join(f"between(t,{a},{b})" for a, b in tramos) or "0"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", f"testsrc2=size={tamano}:rate=15:duration={dur}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"aevalsrc='({expr})*0.5*sin(2*PI*440*t)':s=44100:d={dur}", "-shortest", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-metadata", f"creation_time={fecha_utc}", str(destino)]
    subprocess.run(cmd, check=True)
    return destino
