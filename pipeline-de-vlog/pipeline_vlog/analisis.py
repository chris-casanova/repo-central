"""Etapa 2: analizar cada clip (volumen, silencios, cambios de escena, transcripción)."""
from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path

from .corrida import Corrida, read_json, write_json
from .media import FFmpegError, run
from .subtitulos import escribir_srt

log = logging.getLogger(__name__)

_PTS = re.compile(r"pts_time:([0-9.]+)")
_RMS = re.compile(r"lavfi\.astats\.Overall\.RMS_level=(-?[0-9.]+|-inf|inf|nan)")


def energia_audio(ruta: str, ventana: float = 0.5) -> list[float]:
    """Volumen RMS (dBFS) por ventana. Lista vacía si el clip no tiene audio."""
    n = max(1, int(8000 * ventana))
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", ruta, "-vn",
        "-af", f"aresample=8000,asetnsamples=n={n}:p=0,astats=metadata=1:reset=1,"
               "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    valores = []
    for m in _RMS.finditer(proc.stdout):
        v = m.group(1)
        valores.append(-90.0 if v in ("-inf", "nan") else max(-90.0, float(v)))
    return valores


def cambios_escena(ruta: str, umbral: float) -> list[float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", ruta, "-an",
        "-vf", f"scale=320:-2,select='gt(scene,{umbral})',metadata=mode=print:file=-",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    return sorted({round(float(m.group(1)), 2) for m in _PTS.finditer(proc.stdout)})


def _whisper_disponible() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


_MODELO = None


def transcribir(ruta: str, cfg: dict) -> list[dict]:
    global _MODELO
    from faster_whisper import WhisperModel  # import perezoso: dependencia opcional

    if _MODELO is None:
        log.info("Cargando modelo Whisper '%s' (la primera vez se descarga)…", cfg["analisis"]["modelo_whisper"])
        _MODELO = WhisperModel(cfg["analisis"]["modelo_whisper"], device="auto", compute_type="int8")
    segmentos, _ = _MODELO.transcribe(ruta, language=cfg["analisis"]["idioma"] or None, vad_filter=True)
    return [{"inicio": round(s.start, 2), "fin": round(s.end, 2), "texto": s.text.strip()} for s in segmentos]


def analizar(corrida: Corrida, cfg: dict, forzar: bool = False) -> dict:
    manifiesto = read_json(corrida.manifiesto)
    if not manifiesto:
        raise FileNotFoundError("Falta el manifiesto: corre primero la ingesta")
    a = cfg["analisis"]
    modo = a["transcribir"]
    puede_transcribir = _whisper_disponible()
    if modo == "si" and not puede_transcribir:
        raise RuntimeError("analisis.transcribir = 'si' pero falta faster-whisper: pip install faster-whisper")
    usar_whisper = modo == "si" or (modo == "auto" and puede_transcribir)
    if modo == "auto" and not puede_transcribir:
        log.info("Sin faster-whisper: analizo solo audio y escenas (sin subtítulos). Ver README para activarlo.")

    resumen = {}
    for clip in manifiesto["clips"]:
        destino = corrida.dir_analisis / f"{clip['id']}.json"
        previo = read_json(destino)
        if previo and not forzar and (previo.get("con_whisper") or not usar_whisper):
            resumen[clip["id"]] = previo
            continue
        log.info("Analizando %s (%.0f s)…", clip["nombre"], clip["duracion"])
        energia = energia_audio(clip["ruta"], a["ventana_seg"]) if clip["tiene_audio"] else []
        escenas = cambios_escena(clip["ruta"], a["umbral_escena"])
        segmentos: list[dict] = []
        if usar_whisper and clip["tiene_audio"]:
            try:
                segmentos = transcribir(clip["ruta"], cfg)
            except Exception as e:  # la transcripción nunca debe tumbar el pipeline
                log.warning("No pude transcribir %s: %s", clip["nombre"], e)
        srt = escribir_srt(segmentos, corrida.dir_analisis / f"{clip['id']}.srt") if segmentos else None
        datos = {
            "clip": clip["id"],
            "ventana_seg": a["ventana_seg"],
            "energia_db": energia,
            "escenas": escenas,
            "transcripcion": segmentos,
            "con_whisper": usar_whisper,
            "srt": str(srt) if srt else None,
        }
        write_json(destino, datos)
        resumen[clip["id"]] = datos
    corrida.marcar("analisis", clips=len(resumen), con_transcripcion=usar_whisper)
    return resumen
