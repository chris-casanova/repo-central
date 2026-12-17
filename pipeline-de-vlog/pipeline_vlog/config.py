"""Carga y validación de la configuración (TOML).

La configuración del usuario se mezcla sobre DEFAULTS, así que un archivo
puede traer solo lo que quiere cambiar.
"""
from __future__ import annotations

import copy
import tomllib
from pathlib import Path
from typing import Any

DIAS_SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]

DEFAULTS: dict[str, Any] = {
    "proyecto": {
        "nombre": "Mi vlog",
        "zona_horaria": "America/Merida",
        "carpeta_salida": "salida",
    },
    "ingesta": {
        "carpeta": "",  # carpeta con las grabaciones; se puede pasar con --entrada
        "extensiones": [".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts", ".webm"],
        "recursivo": True,
        "duracion_min_seg": 2.0,
    },
    "analisis": {
        "transcribir": "auto",  # auto | si | no
        "modelo_whisper": "small",
        "idioma": "es",
        "umbral_escena": 0.3,
        "silencio_db": -38.0,
        "ventana_seg": 0.5,
    },
    "momentos": {
        "duracion_min": 8.0,
        "duracion_max": 45.0,
        "max_por_clip": 3,
        "max_total": 12,
        "puntaje_min": 0.15,
        "palabras_clave": ["increíble", "mira", "wow", "no manches", "jajaja", "qué bonito"],
    },
    "recorte": {
        "crf": 20,
        "preset": "veryfast",
        "fps": 30,
        "resolucion_horizontal": [1920, 1080],
        "resolucion_vertical": [1080, 1920],
        "vertical_modo": "desenfoque",  # desenfoque | recorte
        "normalizar_audio": True,
        "lufs": -14.0,
        "subtitulos_quemados": True,
        "fundido_seg": 0.25,
        "video_largo": True,
        "largo_max_seg": 600.0,
        "trabajos": 2,  # renders en paralelo
    },
    "plataformas": [
        {"nombre": "youtube", "tipo": "largo", "dias": ["domingo"], "horas": ["10:00"], "max_por_dia": 1, "metodo": "api"},
        {"nombre": "youtube_shorts", "tipo": "corto", "dias": DIAS_SEMANA, "horas": ["18:00"], "max_por_dia": 1, "metodo": "api"},
        {"nombre": "tiktok", "tipo": "corto", "dias": DIAS_SEMANA, "horas": ["19:00"], "max_por_dia": 1, "metodo": "api"},
        {"nombre": "instagram_reels", "tipo": "corto", "dias": ["martes", "jueves", "sabado"], "horas": ["13:00"], "max_por_dia": 1, "metodo": "manual"},
    ],
    "plan": {
        "inicio": "",  # AAAA-MM-DD; vacío = el día siguiente al fin del periodo (o mañana si ya pasó)
        "horizonte_dias": 21,
        "orden": "puntaje",  # puntaje (lo mejor primero) | cronologico
        "plantilla_titulo": "{tema} | {fecha}",
        "plantilla_titulo_largo": "{proyecto}: {periodo}",
        "hashtags_base": ["#vlog"],
        "hashtags_por_plataforma": {
            "youtube_shorts": ["#shorts"],
            "tiktok": ["#fyp"],
            "instagram_reels": ["#reels"],
        },
    },
    "publicacion": {
        "modo": "simulacion",  # simulacion | real
        "requiere_aprobacion": True,
        "youtube_privacidad": "private",  # private + publishAt = YouTube lo publica a la hora del plan
        "categoria_youtube": "22",  # People & Blogs
        "tiktok_privacidad": "SELF_ONLY",  # apps de TikTok sin auditar solo pueden publicar en privado
        "carpeta_manual": "para_subir",  # adónde van los videos de plataformas con metodo = "manual"
    },
}

PLATAFORMAS_CONOCIDAS = {"youtube", "youtube_shorts", "tiktok", "instagram_reels", "facebook_reels"}


class ConfigError(ValueError):
    pass


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def validate(cfg: dict) -> dict:
    m = cfg["momentos"]
    if m["duracion_min"] <= 0 or m["duracion_max"] < m["duracion_min"]:
        raise ConfigError("momentos.duracion_max debe ser mayor o igual que duracion_min y ambas positivas")
    if cfg["analisis"]["transcribir"] not in {"auto", "si", "no"}:
        raise ConfigError("analisis.transcribir debe ser auto, si o no")
    if cfg["recorte"]["vertical_modo"] not in {"desenfoque", "recorte"}:
        raise ConfigError("recorte.vertical_modo debe ser desenfoque o recorte")
    if cfg["publicacion"]["modo"] not in {"simulacion", "real"}:
        raise ConfigError("publicacion.modo debe ser simulacion o real")
    for p in cfg["plataformas"]:
        if p.get("tipo") not in {"corto", "largo"}:
            raise ConfigError(f"plataforma {p.get('nombre')}: tipo debe ser corto o largo")
        if p.get("metodo", "api") not in {"api", "manual"}:
            raise ConfigError(f"plataforma {p.get('nombre')}: metodo debe ser api o manual")
        for d in p.get("dias", []):
            if d not in DIAS_SEMANA:
                raise ConfigError(f"plataforma {p.get('nombre')}: día desconocido '{d}' (usa {', '.join(DIAS_SEMANA)})")
        for h in p.get("horas", []):
            hh, _, mm = h.partition(":")
            if not (hh.isdigit() and mm.isdigit() and 0 <= int(hh) < 24 and 0 <= int(mm) < 60):
                raise ConfigError(f"plataforma {p.get('nombre')}: hora inválida '{h}' (formato HH:MM)")
    return cfg


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        p = Path(path)
        if not p.exists():
            raise ConfigError(f"No encuentro el archivo de configuración: {p}")
        with p.open("rb") as fh:
            cfg = _merge(cfg, tomllib.load(fh))
    if overrides:
        cfg = _merge(cfg, overrides)
    return validate(cfg)
