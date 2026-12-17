"""Etapa 5: planear publicaciones (calendario por plataforma, títulos, descripciones, hashtags)."""
from __future__ import annotations

import csv
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import DIAS_SEMANA
from .corrida import Corrida, read_json, write_json

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

LIMITE_TITULO = {"youtube": 100, "youtube_shorts": 100, "tiktok": 150, "instagram_reels": 150, "facebook_reels": 150}
LIMITE_DESCRIPCION = {"youtube": 5000, "youtube_shorts": 5000, "tiktok": 2200, "instagram_reels": 2200, "facebook_reels": 2200}

ESTADOS = ["pendiente", "aprobado", "rechazado", "publicado", "simulado", "error"]


def fecha_es(d: date) -> str:
    return f"{d.day} de {MESES[d.month - 1]}"


def periodo_es(a: date, b: date) -> str:
    if a == b:
        return fecha_es(a)
    if a.month == b.month and a.year == b.year:
        return f"{a.day} al {b.day} de {MESES[b.month - 1]}"
    return f"{fecha_es(a)} al {fecha_es(b)}"


def generar_slots(plat: dict, inicio: date, dias: int, tz: ZoneInfo) -> list[datetime]:
    slots = []
    horas = sorted(plat.get("horas", []))[: max(1, int(plat.get("max_por_dia", 1)))]
    for i in range(dias):
        d = inicio + timedelta(days=i)
        if DIAS_SEMANA[d.weekday()] not in plat.get("dias", DIAS_SEMANA):
            continue
        for h in horas:
            hh, mm = (int(x) for x in h.split(":"))
            slots.append(datetime.combine(d, time(hh, mm), tz))
    return slots


def _recortar(texto: str, limite: int) -> str:
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def metadatos(salida: dict, plat: str, cfg: dict, corrida: Corrida) -> dict:
    pc = cfg["plan"]
    grabado = datetime.fromisoformat(salida["grabado"]).date()
    campos = {
        "tema": salida.get("tema") or "Momento del vlog",
        "fecha": fecha_es(grabado),
        "proyecto": cfg["proyecto"]["nombre"],
        "periodo": periodo_es(corrida.desde, corrida.hasta),
    }
    plantilla = pc["plantilla_titulo_largo"] if salida["tipo"] == "largo" else pc["plantilla_titulo"]
    titulo = _recortar(plantilla.format(**campos), LIMITE_TITULO.get(plat, 100))
    hashtags = list(dict.fromkeys(pc["hashtags_base"] + pc["hashtags_por_plataforma"].get(plat, [])))
    partes = []
    if salida.get("texto"):
        partes.append(_recortar(salida["texto"], 300))
    if salida["tipo"] == "largo" and salida.get("capitulos"):
        partes.append("\n".join(f"{c['marca']} {c['titulo'] or 'Momento'}" for c in salida["capitulos"]))
    partes.append(" ".join(hashtags))
    descripcion = _recortar("\n\n".join(partes), LIMITE_DESCRIPCION.get(plat, 2200))
    return {"titulo": titulo, "descripcion": descripcion, "hashtags": hashtags}


def inicio_plan(corrida: Corrida, cfg: dict, ahora: datetime) -> date:
    if cfg["plan"]["inicio"]:
        return date.fromisoformat(cfg["plan"]["inicio"])
    return max(corrida.hasta + timedelta(days=1), ahora.date() + timedelta(days=1))


def planear(corrida: Corrida, cfg: dict, ahora: datetime | None = None) -> dict:
    datos = read_json(corrida.salidas)
    if not datos:
        raise FileNotFoundError("Faltan los videos: corre la etapa recortar")
    tz = ZoneInfo(cfg["proyecto"]["zona_horaria"])
    ahora = (ahora or datetime.now(tz)).astimezone(tz)
    inicio = inicio_plan(corrida, cfg, ahora)
    previo = {p["id"]: p for p in (read_json(corrida.plan, {}) or {}).get("publicaciones", [])}
    requiere = cfg["publicacion"]["requiere_aprobacion"]

    publicaciones, sin_lugar = [], []
    for plat in cfg["plataformas"]:
        nombre = plat["nombre"]
        candidatas = [s for s in datos["salidas"] if (s["tipo"] == "largo") == (plat["tipo"] == "largo") and s["tipo"] != "segmento"]
        if cfg["plan"]["orden"] == "cronologico":
            candidatas.sort(key=lambda s: s["grabado"])
        else:
            candidatas.sort(key=lambda s: s["puntaje"], reverse=True)
        slots = generar_slots(plat, inicio, cfg["plan"]["horizonte_dias"], tz)
        for salida, cuando in zip(candidatas, slots):
            pid = f"{nombre}-{salida['id']}"
            item = {
                "id": pid,
                "plataforma": nombre,
                "salida": salida["id"],
                "ruta": salida["ruta"],
                "miniatura": salida.get("miniatura"),
                "duracion": salida["duracion"],
                "fecha": cuando.isoformat(),
                **metadatos(salida, nombre, cfg, corrida),
                "estado": "pendiente" if requiere else "aprobado",
                "url": None,
            }
            viejo = previo.get(pid)
            if viejo:  # no perder aprobaciones ni ediciones manuales al replanear
                for campo in ("estado", "url", "titulo", "descripcion", "nota"):
                    if viejo.get(campo) is not None and (campo != "estado" or viejo[campo] != "pendiente"):
                        item[campo] = viejo[campo]
                if viejo.get("estado") in ("publicado", "simulado"):
                    item["fecha"] = viejo["fecha"]
            publicaciones.append(item)
        for salida in candidatas[len(slots):]:
            sin_lugar.append({"plataforma": nombre, "salida": salida["id"]})

    publicaciones.sort(key=lambda p: p["fecha"])
    plan = {
        "corrida": corrida.id,
        "zona_horaria": cfg["proyecto"]["zona_horaria"],
        "inicio": inicio.isoformat(),
        "publicaciones": publicaciones,
        "sin_lugar": sin_lugar,
    }
    guardar_plan(corrida, plan)
    corrida.marcar("plan", publicaciones=len(publicaciones), sin_lugar=len(sin_lugar))
    return plan


def guardar_plan(corrida: Corrida, plan: dict) -> None:
    write_json(corrida.plan, plan)
    exportar_csv(plan, corrida.dir / "plan.csv")
    exportar_ics(plan, corrida.dir / "plan.ics")


def exportar_csv(plan: dict, ruta: Path) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["fecha", "plataforma", "id", "titulo", "estado", "duracion_seg", "archivo"])
        for p in plan["publicaciones"]:
            w.writerow([p["fecha"], p["plataforma"], p["id"], p["titulo"], p["estado"], p["duracion"], Path(p["ruta"]).name])


def _ics_txt(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def exportar_ics(plan: dict, ruta: Path) -> None:
    ahora = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//pipeline-de-vlog//ES", "CALSCALE:GREGORIAN"]
    for p in plan["publicaciones"]:
        ini = datetime.fromisoformat(p["fecha"]).astimezone(timezone.utc)
        fin = ini + timedelta(minutes=15)
        lineas += [
            "BEGIN:VEVENT",
            f"UID:{p['id']}@{plan['corrida']}.pipeline-de-vlog",
            f"DTSTAMP:{ahora}",
            f"DTSTART:{ini.strftime('%Y%m%dT%H%M%SZ')}",
            f"DTEND:{fin.strftime('%Y%m%dT%H%M%SZ')}",
            f"SUMMARY:{_ics_txt('[' + p['plataforma'] + '] ' + p['titulo'])}",
            f"DESCRIPTION:{_ics_txt('Estado: ' + p['estado'] + chr(10) + p['descripcion'])}",
            "END:VEVENT",
        ]
    lineas.append("END:VCALENDAR")
    ruta.write_text("\r\n".join(lineas) + "\r\n", encoding="utf-8")


def cambiar_estado(corrida: Corrida, ids: list[str], estado: str, nota: str | None = None) -> list[str]:
    if estado not in ESTADOS:
        raise ValueError(f"Estado desconocido: {estado}")
    plan = read_json(corrida.plan)
    if not plan:
        raise FileNotFoundError("No hay plan todavía: corre la etapa planear")
    tocados = []
    for p in plan["publicaciones"]:
        coincide = "todo" in ids or p["id"] in ids or p["salida"] in ids or p["plataforma"] in ids
        if coincide and p["estado"] not in ("publicado", "simulado"):
            p["estado"] = estado
            if nota:
                p["nota"] = nota
            tocados.append(p["id"])
    guardar_plan(corrida, plan)
    return tocados


def editar(corrida: Corrida, pid: str, titulo: str | None = None, descripcion: str | None = None, fecha: str | None = None) -> dict:
    plan = read_json(corrida.plan)
    for p in plan["publicaciones"]:
        if p["id"] == pid:
            if titulo:
                p["titulo"] = titulo
            if descripcion:
                p["descripcion"] = descripcion
            if fecha:
                tz = ZoneInfo(plan["zona_horaria"])
                dt = datetime.fromisoformat(fecha)
                p["fecha"] = (dt if dt.tzinfo else dt.replace(tzinfo=tz)).isoformat()
            plan["publicaciones"].sort(key=lambda x: x["fecha"])
            guardar_plan(corrida, plan)
            return p
    raise KeyError(f"No existe la publicación {pid}")
