"""Etapa 7: publicar lo aprobado cuya fecha ya llegó.

Por seguridad publica de verdad solo si se cumplen las dos cosas:
  - publicacion.modo = "real" en la configuración, y
  - se pasa --real en la línea de comandos.
En cualquier otro caso simula y lo anota en publicaciones.log.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import publicadores
from .corrida import Corrida, read_json
from .plan import guardar_plan

log = logging.getLogger(__name__)


def _anotar(corrida: Corrida, linea: str) -> None:
    with corrida.bitacora.open("a", encoding="utf-8") as fh:
        fh.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {linea}\n")


def publicar(corrida: Corrida, cfg: dict, real: bool = False, ahora: datetime | None = None,
             ignorar_fecha: bool = False, solo: list[str] | None = None) -> list[dict]:
    plan = read_json(corrida.plan)
    if not plan:
        raise FileNotFoundError("No hay plan: corre la etapa planear")
    real = real and cfg["publicacion"]["modo"] == "real"
    tz = ZoneInfo(cfg["proyecto"]["zona_horaria"])
    ahora = (ahora or datetime.now(tz)).astimezone(tz)
    plataformas = {p["nombre"]: p for p in cfg["plataformas"]}
    cache: dict[str, publicadores.Publicador] = {}
    hechos = []

    for item in plan["publicaciones"]:
        if solo and item["id"] not in solo and item["plataforma"] not in solo:
            continue
        if item["estado"] != "aprobado":
            continue
        plat = plataformas.get(item["plataforma"])
        if plat is None:
            log.warning("%s: la plataforma %s ya no está en la configuración", item["id"], item["plataforma"])
            continue
        pub = cache.get(plat["nombre"]) or publicadores.obtener(plat, cfg, corrida.dir, real)
        cache[plat["nombre"]] = pub
        llego = datetime.fromisoformat(item["fecha"]) <= ahora
        if not (llego or ignorar_fecha or (real and pub.programa_nativo)):
            continue
        try:
            pub.verificar()
            res = pub.publicar(item)
            item["estado"] = "publicado" if real else "simulado"
            item["url"] = res.get("url")
            item["id_remoto"] = res.get("id")
            item["publicado_en"] = datetime.now(tz).isoformat(timespec="seconds")
            _anotar(corrida, f"{'REAL' if real else 'SIMULADO'} {item['id']} -> {item['url']}")
            log.info("%s %s: %s", "Publicado" if real else "Simulado", item["id"], item["url"])
        except publicadores.NoConfigurado as e:
            item["nota"] = str(e)
            _anotar(corrida, f"SIN CONFIGURAR {item['id']}: {e}")
            log.warning("%s: %s", item["id"], e)
            continue
        except Exception as e:  # noqa: BLE001 - un error no debe frenar las demás
            item["estado"] = "error"
            item["nota"] = str(e)[:500]
            _anotar(corrida, f"ERROR {item['id']}: {e}")
            log.error("%s falló: %s", item["id"], e)
        hechos.append(item)
        guardar_plan(corrida, plan)  # guardar después de cada una por si se corta

    corrida.marcar("publicacion", procesadas=len(hechos), real=real)
    return hechos
