"""Etapa 4: recortar y renderizar.

Por cada momento se generan:
  - un corto vertical 9:16 (Shorts, TikTok, Reels) con subtítulos si hay transcripción,
  - un segmento horizontal 16:9 que se usa para armar el video largo.
Además: el video largo (compilación cronológica con capítulos) y una miniatura por video.
"""
from __future__ import annotations

import hashlib
import logging
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .corrida import Corrida, read_json, write_json
from .media import available_filters, media_duration, run
from .subtitulos import escribir_srt, recortar_segmentos

log = logging.getLogger(__name__)


def _clave(m: dict, formato: str, rc: dict, con_subs: bool) -> str:
    base = f"{m['ruta']}|{m['inicio']}|{m['fin']}|{formato}|{rc['vertical_modo']}|{rc['resolucion_horizontal']}|{rc['resolucion_vertical']}|{con_subs}|{rc['crf']}"
    return hashlib.sha1(base.encode()).hexdigest()[:8]


def filtro_video(formato: str, rc: dict, dur: float, subs: str | None) -> str:
    fps = rc["fps"]
    if formato == "horizontal":
        w, h = rc["resolucion_horizontal"]
        cadena = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
    else:
        w, h = rc["resolucion_vertical"]
        if rc["vertical_modo"] == "recorte":
            cadena = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        else:
            cadena = (
                f"[0:v]split=2[fondo][frente];"
                f"[fondo]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:2[fondo2];"
                f"[frente]scale={w}:{h}:force_original_aspect_ratio=decrease[frente2];"
                f"[fondo2][frente2]overlay=(W-w)/2:(H-h)/2"
            )
    cadena += f",setsar=1,fps={fps},format=yuv420p"
    if subs:
        margen = 70 if formato == "vertical" else 30
        tam = 11 if formato == "vertical" else 18
        cadena += (f",subtitles=filename={subs}:force_style='FontName=Arial,FontSize={tam},Bold=1,"
                   f"Outline=2,Shadow=0,Alignment=2,MarginV={margen}'")
    f = rc["fundido_seg"]
    if f > 0 and dur > 4 * f:
        cadena += f",fade=t=in:st=0:d={f},fade=t=out:st={dur - f:.3f}:d={f}"
    return cadena + "[v]"


def filtro_audio(rc: dict, dur: float) -> str:
    partes = []
    f = rc["fundido_seg"]
    if f > 0 and dur > 4 * f:
        partes += [f"afade=t=in:st=0:d={f}", f"afade=t=out:st={dur - f:.3f}:d={f}"]
    if rc["normalizar_audio"]:
        partes.append(f"loudnorm=I={rc['lufs']}:TP=-1.5:LRA=11")
    partes.append("aresample=48000")
    return ",".join(partes)


def renderizar_segmento(m: dict, formato: str, destino: Path, rc: dict, srt_rel: str | None, tiene_audio: bool) -> None:
    dur = m["fin"] - m["inicio"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-ss", f"{m['inicio']:.3f}", "-t", f"{dur:.3f}", "-i", m["ruta"]]
    if not tiene_audio:
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-filter_complex", filtro_video(formato, rc, dur, srt_rel), "-map", "[v]"]
    if tiene_audio:
        cmd += ["-map", "0:a:0", "-af", filtro_audio(rc, dur)]
    else:
        cmd += ["-map", "1:a:0"]
    cmd += ["-c:v", "libx264", "-preset", rc["preset"], "-crf", str(rc["crf"]),
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-shortest", destino.name]
    # se corre dentro de la carpeta de render para que la ruta del .srt no necesite escapes
    import subprocess
    proc = subprocess.run(cmd, cwd=destino.parent, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg falló al renderizar {destino.name}:\n{proc.stderr[-1500:]}")


def miniatura(video: Path, t: float, destino: Path) -> Path:
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{max(0.0, t):.2f}", "-i", str(video),
         "-frames:v", "1", "-q:v", "3", str(destino)])
    return destino


def _fmt_t(t: float) -> str:
    t = int(t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _render_momento(m: dict, corrida: Corrida, cfg: dict, tiene_audio: bool, usar_subs: bool) -> list[dict]:
    rc = cfg["recorte"]
    rdir = corrida.dir_render
    analisis = read_json(corrida.dir_analisis / f"{m['clip']}.json") or {}
    segs = recortar_segmentos(analisis.get("transcripcion", []), m["inicio"], m["fin"])
    srt_path = escribir_srt(segs, rdir / f"{m['id']}.srt") if segs else None
    salidas = []
    for formato, sufijo in (("vertical", "v"), ("horizontal", "h")):
        con_subs = bool(srt_path and usar_subs)
        nombre = f"{m['id']}-{sufijo}-{_clave(m, formato, rc, con_subs)}.mp4"
        destino = rdir / nombre
        if not destino.exists():
            log.info("Renderizando %s (%s, %.1f s)…", m["id"], formato, m["duracion"])
            renderizar_segmento(m, formato, destino, rc, srt_path.name if con_subs else None, tiene_audio)
        mini = rdir / f"{m['id']}-{sufijo}.jpg"
        if not mini.exists():
            miniatura(destino, min(m["pico"], m["duracion"] - 0.1), mini)
        salidas.append({
            "id": f"{m['id']}-{sufijo}",
            "momento": m["id"],
            "tipo": "corto" if formato == "vertical" else "segmento",
            "formato": formato,
            "ruta": str(destino),
            "duracion": round(media_duration(destino), 2),
            "miniatura": str(mini),
            "srt": str(srt_path) if srt_path else None,
            "puntaje": m["puntaje"],
            "tema": m["tema"],
            "texto": m["texto"],
            "grabado": m["grabado"],
            "subtitulado": con_subs,
        })
    return salidas


def video_largo(segmentos: list[dict], corrida: Corrida, cfg: dict) -> dict | None:
    rc = cfg["recorte"]
    elegidos, total = [], 0.0
    for s in segmentos:  # ya vienen en orden cronológico
        if total + s["duracion"] > rc["largo_max_seg"] and elegidos:
            break
        elegidos.append(s)
        total += s["duracion"]
    if len(elegidos) < 2:
        return None
    lista = corrida.dir_render / "largo.txt"
    lista.write_text("".join(f"file '{Path(s['ruta']).name}'\n" for s in elegidos), encoding="utf-8")
    destino = corrida.dir_render / "largo.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", str(lista), "-c", "copy", "-movflags", "+faststart", str(destino)])
    capitulos, t = [], 0.0
    for s in elegidos:
        capitulos.append({"t": round(t, 2), "marca": _fmt_t(t), "titulo": s["tema"]})
        t += s["duracion"]
    mejor = max(elegidos, key=lambda s: s["puntaje"])
    offset = next(c["t"] for c, s in zip(capitulos, elegidos) if s is mejor)
    mini = miniatura(destino, offset + 1.0, corrida.dir_render / "largo.jpg")
    return {
        "id": "largo",
        "tipo": "largo",
        "formato": "horizontal",
        "ruta": str(destino),
        "duracion": round(media_duration(destino), 2),
        "miniatura": str(mini),
        "capitulos": capitulos,
        "momentos": [s["momento"] for s in elegidos],
        "puntaje": round(sum(s["puntaje"] for s in elegidos) / len(elegidos), 4),
        "tema": mejor["tema"],
        "texto": " ".join(s["texto"] for s in elegidos if s["texto"])[:500],
        "grabado": elegidos[0]["grabado"],
    }


def recortar(corrida: Corrida, cfg: dict) -> list[dict]:
    datos = read_json(corrida.momentos)
    if not datos:
        raise FileNotFoundError("Faltan los momentos: corre la etapa momentos")
    manifiesto = read_json(corrida.manifiesto)
    audio = {c["id"]: c["tiene_audio"] for c in manifiesto["clips"]}
    corrida.dir_render.mkdir(parents=True, exist_ok=True)
    rc = cfg["recorte"]
    usar_subs = rc["subtitulos_quemados"] and "subtitles" in available_filters()
    if rc["subtitulos_quemados"] and not usar_subs:
        log.warning("Tu ffmpeg no trae libass: los subtítulos irán como .srt aparte, no quemados.")

    momentos = datos["momentos"]
    with ThreadPoolExecutor(max_workers=max(1, int(rc.get("trabajos", 2)))) as pool:
        resultados = list(pool.map(lambda m: _render_momento(m, corrida, cfg, audio.get(m["clip"], True), usar_subs), momentos))
    salidas = [s for grupo in resultados for s in grupo]
    if rc["video_largo"]:
        largo = video_largo([s for s in salidas if s["tipo"] == "segmento"], corrida, cfg)
        if largo:
            salidas.append(largo)
    write_json(corrida.salidas, {"corrida": corrida.id, "salidas": salidas})
    _borrar_viejos(corrida, salidas)
    corrida.marcar("recorte", videos=len(salidas))
    return salidas


def _borrar_viejos(corrida: Corrida, salidas: list[dict]) -> None:
    """Borra renders de momentos que ya no existen (p. ej. tras cambiar la configuración)."""
    vigentes = {Path(s["ruta"]).name for s in salidas}
    for f in corrida.dir_render.glob("m*-[vh]-*.mp4"):
        if f.name not in vigentes:
            f.unlink(missing_ok=True)


def limpiar_render(corrida: Corrida) -> None:
    shutil.rmtree(corrida.dir_render, ignore_errors=True)
