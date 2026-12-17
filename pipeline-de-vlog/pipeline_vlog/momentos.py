"""Etapa 3: elegir los mejores momentos de cada clip.

Cada ventana de tiempo recibe un puntaje que combina:
  - volumen (hay acción o alguien hablando),
  - habla (según la transcripción, si existe),
  - emoción (picos de volumen respecto a lo normal del clip),
  - cambios de escena cercanos,
  - palabras clave dichas en ese momento.
Luego se juntan las ventanas buenas en regiones y se recortan al largo deseado.
"""
from __future__ import annotations

import re
import statistics
import unicodedata
from collections import Counter

from .corrida import Corrida, read_json, write_json

STOPWORDS = set("""
a al algo algún alguna algunas alguno algunos ante antes aquí así aun aunque bien cada casi como con contra cual
cuando de del desde donde dos el ella ellas ellos en entre era eran es esa esas ese eso esos esta estaba estamos
están estar este esto estos estoy fue fueron ha había han hasta hay la las le les lo los mas más me mi mis mucho
muy nada ni no nos nosotros o otra otro para pero poco por porque que qué se sea ser si sí sin sobre solo son su
sus también tan tanto te tengo tiene todo todos tu tú un una unas uno unos va vamos voy y ya yo eh este pues
entonces okay ok bueno tipo verdad osea creo hacer hace aquí allá ahí está ahorita
""".split())


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def puntuar_ventanas(
    energia: list[float],
    ventana: float,
    duracion: float,
    escenas: list[float],
    segmentos: list[dict],
    palabras_clave: list[str],
    silencio_db: float,
) -> tuple[list[float], list[set[str]]]:
    n = max(1, int(round(duracion / ventana)))
    puntajes = [0.0] * n
    motivos: list[set[str]] = [set() for _ in range(n)]
    claves = [_norm(k) for k in palabras_clave if k.strip()]

    tiene_audio = any(e > silencio_db for e in energia)
    activos = [e for e in energia if e > silencio_db]
    mediana = statistics.median(activos) if activos else silencio_db
    desv = statistics.pstdev(activos) if len(activos) > 1 else 1.0

    # índice de habla y palabras clave por ventana
    habla = [0.0] * n
    clave = [0.0] * n
    for s in segmentos:
        a, b = int(s["inicio"] / ventana), int(s["fin"] / ventana) + 1
        tiene_clave = any(k in _norm(s["texto"]) for k in claves)
        for i in range(max(0, a), min(n, b)):
            habla[i] = 1.0
            if tiene_clave:
                clave[i] = 1.0

    for i in range(n):
        t = i * ventana
        db = energia[i] if i < len(energia) else -90.0
        if tiene_audio:
            volumen = min(1.0, max(0.0, (db - silencio_db) / max(1.0, -6.0 - silencio_db)))
            emocion = min(1.0, max(0.0, (db - mediana) / (desv + 1.0)))
        else:
            volumen, emocion = 0.4, 0.0  # sin audio: que lo visual decida
        h = habla[i] if segmentos else (0.5 if volumen > 0 else 0.0)
        escena = 1.0 if any(abs(t - e) <= 2.0 for e in escenas) else 0.0
        p = 0.35 * volumen + 0.25 * h + 0.2 * emocion + 0.1 * escena + 0.4 * clave[i]
        puntajes[i] = round(min(1.5, p), 4)
        if volumen > 0.5:
            motivos[i].add("volumen alto")
        if emocion > 0.6:
            motivos[i].add("pico de emoción")
        if segmentos and habla[i]:
            motivos[i].add("habla")
        if escena:
            motivos[i].add("cambio de escena")
        if clave[i]:
            motivos[i].add("palabra clave")
    return puntajes, motivos


def _regiones(puntajes: list[float], umbral: float, max_hueco: int) -> list[tuple[int, int]]:
    regs: list[list[int]] = []
    for i, p in enumerate(puntajes):
        if p >= umbral:
            if regs and i - regs[-1][1] <= max_hueco:
                regs[-1][1] = i + 1
            else:
                regs.append([i, i + 1])
    return [(a, b) for a, b in regs]


def _mejor_subventana(puntajes: list[float], a: int, b: int, largo: int) -> tuple[int, int]:
    pref = [0.0]
    for p in puntajes[a:b]:
        pref.append(pref[-1] + p)
    mejor, inicio = -1.0, a
    for i in range(0, (b - a) - largo + 1):
        s = pref[i + largo] - pref[i]
        if s > mejor:
            mejor, inicio = s, a + i
    return inicio, inicio + largo


def candidatos(puntajes: list[float], ventana: float, cfg_m: dict) -> list[tuple[int, int]]:
    n = len(puntajes)
    vmin = max(1, int(round(cfg_m["duracion_min"] / ventana)))
    vmax = max(vmin, int(round(cfg_m["duracion_max"] / ventana)))
    out = []
    pendientes = _regiones(puntajes, cfg_m["puntaje_min"], max_hueco=int(1.5 / ventana))
    while pendientes:
        a, b = pendientes.pop()
        largo = b - a
        if largo > vmax:
            x, y = _mejor_subventana(puntajes, a, b, vmax)
            out.append((x, y))
            for ra, rb in ((a, x), (y, b)):
                if rb - ra >= vmin:
                    pendientes.append((ra, rb))
            continue
        if largo < vmin:  # alargar hacia ambos lados
            falta = vmin - largo
            a = max(0, a - falta // 2)
            b = min(n, a + vmin)
            a = max(0, b - vmin)
        out.append((a, b))
    return out


def _ajustar_a_frases(inicio: float, fin: float, segmentos: list[dict], dur_max: float, duracion: float) -> tuple[float, float]:
    """No cortar a media frase: mover bordes al inicio/fin de la frase cercana."""
    for s in segmentos:
        if s["inicio"] < inicio < s["fin"] and inicio - s["inicio"] <= 2.0:
            inicio = s["inicio"]
        if s["inicio"] < fin < s["fin"] and s["fin"] - fin <= 3.0 and s["fin"] - inicio <= dur_max + 3:
            fin = s["fin"]
    return max(0.0, inicio), min(duracion, fin)


def tema(texto: str, n: int = 3) -> str:
    palabras = [w for w in re.findall(r"[a-záéíóúñü]+", texto.lower()) if len(w) > 3 and w not in STOPWORDS]
    comunes = [w for w, _ in Counter(palabras).most_common(n)]
    return " ".join(comunes).capitalize()


def elegir_momentos(corrida: Corrida, cfg: dict) -> list[dict]:
    manifiesto = read_json(corrida.manifiesto)
    if not manifiesto:
        raise FileNotFoundError("Falta el manifiesto: corre primero la ingesta")
    cm, ca = cfg["momentos"], cfg["analisis"]
    todos = []
    for clip in manifiesto["clips"]:
        datos = read_json(corrida.dir_analisis / f"{clip['id']}.json")
        if not datos:
            raise FileNotFoundError(f"Falta el análisis de {clip['nombre']}: corre la etapa analizar")
        ventana = datos["ventana_seg"]
        puntajes, motivos = puntuar_ventanas(
            datos["energia_db"], ventana, clip["duracion"], datos["escenas"],
            datos["transcripcion"], cm["palabras_clave"], ca["silencio_db"],
        )
        if clip["duracion"] <= cm["duracion_min"]:
            regiones = [(0, len(puntajes))] if statistics.mean(puntajes) >= cm["puntaje_min"] else []
        else:
            regiones = candidatos(puntajes, ventana, cm)
        propios = []
        for a, b in regiones:
            inicio, fin = _ajustar_a_frases(a * ventana, b * ventana, datos["transcripcion"], cm["duracion_max"], clip["duracion"])
            trozo = puntajes[a:b] or [0.0]
            razones = Counter(m for ms in motivos[a:b] for m in ms)
            texto = " ".join(s["texto"] for s in datos["transcripcion"] if s["fin"] > inicio and s["inicio"] < fin).strip()
            pico = a + max(range(len(trozo)), key=trozo.__getitem__)
            propios.append({
                "clip": clip["id"],
                "ruta": clip["ruta"],
                "nombre_clip": clip["nombre"],
                "grabado": clip["grabado"],
                "inicio": round(inicio, 2),
                "fin": round(fin, 2),
                "duracion": round(fin - inicio, 2),
                "pico": round(pico * ventana - inicio, 2),
                "puntaje": round(statistics.mean(trozo), 4),
                "motivos": [m for m, _ in razones.most_common(4)],
                "texto": texto,
                "tema": tema(texto),
            })
        propios.sort(key=lambda m: m["puntaje"], reverse=True)
        todos.extend(propios[: cm["max_por_clip"]])

    todos.sort(key=lambda m: m["puntaje"], reverse=True)
    elegidos = sorted(todos[: cm["max_total"]], key=lambda m: (m["grabado"], m["inicio"]))
    for i, m in enumerate(elegidos, 1):
        m["id"] = f"m{i:02d}"
        if not m["tema"]:
            m["tema"] = f"Momento {i}"
    write_json(corrida.momentos, {"corrida": corrida.id, "momentos": elegidos})
    corrida.marcar("momentos", elegidos=len(elegidos))
    return elegidos
