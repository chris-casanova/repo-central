"""Utilidades de subtítulos (SRT)."""
from __future__ import annotations

import textwrap
from pathlib import Path


def _ts(t: float) -> str:
    t = max(0.0, t)
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def recortar_segmentos(segmentos: list[dict], inicio: float, fin: float) -> list[dict]:
    """Segmentos de transcripción que caen en [inicio, fin], con tiempos relativos al inicio."""
    out = []
    for s in segmentos:
        a, b = max(s["inicio"], inicio), min(s["fin"], fin)
        if b - a > 0.2:
            out.append({"inicio": a - inicio, "fin": b - inicio, "texto": s["texto"].strip()})
    return out


def escribir_srt(segmentos: list[dict], ruta: Path, ancho: int = 32) -> Path | None:
    """Escribe un SRT. Parte el texto en líneas cortas para que se lea bien en vertical."""
    lineas, n = [], 0
    for s in segmentos:
        texto = s["texto"].strip()
        if not texto:
            continue
        n += 1
        envuelto = "\n".join(textwrap.wrap(texto, ancho)[:2])
        lineas.append(f"{n}\n{_ts(s['inicio'])} --> {_ts(s['fin'])}\n{envuelto}\n")
    if not lineas:
        return None
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return ruta


def texto_plano(segmentos: list[dict]) -> str:
    return " ".join(s["texto"].strip() for s in segmentos if s["texto"].strip())
