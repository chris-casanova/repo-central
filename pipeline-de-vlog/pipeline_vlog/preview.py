"""Etapa 6: preview revisable de lo que se hizo, antes de publicar.

Genera preview.html (se puede abrir directo) y resumen.md.
Con `vlog preview --servir` levanta un servidor local con botones para
aprobar, rechazar y editar títulos, que guardan en plan.json.
"""
from __future__ import annotations

import html
import json
import os
import re
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import plan as plan_mod
from .corrida import Corrida, read_json

E = html.escape


def _rel(ruta: str | None, base: Path) -> str:
    if not ruta:
        return ""
    return Path(os.path.relpath(ruta, base)).as_posix()


def _hms(seg: float) -> str:
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m {s:02d}s"


CSS = """
:root{--bg:#0f1115;--card:#171a21;--txt:#e8e8ea;--sub:#9aa0aa;--ok:#2fbf71;--no:#e5484d;--pen:#f5a524;--acc:#5b8cff}
@media (prefers-color-scheme: light){:root{--bg:#f6f7f9;--card:#fff;--txt:#16181d;--sub:#5d6370}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 -apple-system,system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt)}
header{padding:24px 28px}h1{margin:0 0 4px;font-size:24px}h2{margin:28px 28px 12px;font-size:18px}.sub{color:var(--sub)}
.kpis{display:flex;gap:12px;flex-wrap:wrap;padding:0 28px}.kpi{background:var(--card);border-radius:12px;padding:12px 16px;min-width:140px}
.kpi b{display:block;font-size:22px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;padding:0 28px}
.card{background:var(--card);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
video{width:100%;background:#000;max-height:420px}.body{padding:12px 14px;display:flex;flex-direction:column;gap:6px}
.badge{display:inline-block;border-radius:99px;padding:2px 10px;font-size:12px;font-weight:600;color:#000}
.pendiente{background:var(--pen)}.aprobado{background:var(--ok)}.rechazado{background:var(--no);color:#fff}.publicado,.simulado{background:var(--acc);color:#fff}.error{background:var(--no);color:#fff}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}button{border:0;border-radius:8px;padding:6px 12px;font-weight:600;cursor:pointer}
.b-ok{background:var(--ok)}.b-no{background:var(--no);color:#fff}.b-ed{background:#3a3f4b;color:#fff}
.desc{white-space:pre-wrap;color:var(--sub);font-size:13px;max-height:120px;overflow:auto}
table{border-collapse:collapse;margin:0 28px;width:calc(100% - 56px)}td,th{padding:6px 8px;border-bottom:1px solid #8883;text-align:left;font-size:14px}
.timeline{margin:0 28px 10px;background:var(--card);border-radius:10px;padding:10px 12px}
.bar{position:relative;height:14px;background:#8883;border-radius:7px;margin:6px 0 2px}.seg{position:absolute;top:0;height:14px;background:var(--acc);border-radius:7px}
code{background:#8882;padding:1px 6px;border-radius:6px}.oculto{display:none}
"""

JS = """
const servido = location.protocol.startsWith('http');
document.querySelectorAll('.acciones').forEach(el => { if (servido) el.classList.remove('oculto'); });
document.querySelectorAll('.cli').forEach(el => { if (servido) el.classList.add('oculto'); });
async function estado(id, nuevo){
  const r = await fetch('/api/estado', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ids:[id], estado:nuevo})});
  if (r.ok){ const b = document.getElementById('st-'+id); b.textContent = nuevo; b.className = 'badge ' + nuevo; }
  else alert('No se pudo guardar: ' + await r.text());
}
async function editar(id){
  const t = document.getElementById('ti-'+id);
  const nuevo = prompt('Nuevo título', t.textContent);
  if (!nuevo) return;
  const r = await fetch('/api/editar', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({id, titulo:nuevo})});
  if (r.ok) t.textContent = nuevo; else alert('No se pudo guardar: ' + await r.text());
}
"""


def generar_preview(corrida: Corrida, cfg: dict) -> Path:
    base = corrida.dir
    man = read_json(corrida.manifiesto, {"clips": [], "descartados": [], "duracion_total": 0})
    momentos = (read_json(corrida.momentos, {}) or {}).get("momentos", [])
    salidas = (read_json(corrida.salidas, {}) or {}).get("salidas", [])
    plan = read_json(corrida.plan, {"publicaciones": [], "sin_lugar": []}) or {"publicaciones": [], "sin_lugar": []}
    pubs = plan["publicaciones"]
    largo = next((s for s in salidas if s["tipo"] == "largo"), None)
    total_final = sum(s["duracion"] for s in salidas if s["tipo"] in ("corto", "largo"))
    estados = {}
    for p in pubs:
        estados[p["estado"]] = estados.get(p["estado"], 0) + 1

    h = [f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Preview {E(corrida.id)}</title><style>{CSS}</style></head><body>"]
    h.append(f"<header><h1>{E(cfg['proyecto']['nombre'])}: {E(plan_mod.periodo_es(corrida.desde, corrida.hasta))}</h1>"
             f"<div class='sub'>Generado {datetime.now().strftime('%Y-%m-%d %H:%M')} · corrida {E(corrida.id)}</div></header>")
    kpis = [
        ("Grabaciones", len(man["clips"])),
        ("Material bruto", _hms(man.get("duracion_total", 0))),
        ("Momentos elegidos", len(momentos)),
        ("Videos finales", len([s for s in salidas if s["tipo"] in ("corto", "largo")])),
        ("Duración final", _hms(total_final)),
        ("Publicaciones", len(pubs)),
    ]
    h.append("<div class='kpis'>" + "".join(f"<div class='kpi'><span class='sub'>{E(k)}</span><b>{E(str(v))}</b></div>" for k, v in kpis) + "</div>")
    if estados:
        h.append("<p style='margin:12px 28px' class='sub'>Estados: " + " · ".join(f"<span class='badge {E(k)}'>{E(k)}</span> {v}" for k, v in estados.items()) + "</p>")

    # Línea de tiempo: qué se tomó de cada grabación
    h.append("<h2>Qué se tomó de cada grabación</h2>")
    por_clip: dict[str, list] = {}
    for m in momentos:
        por_clip.setdefault(m["clip"], []).append(m)
    for c in man["clips"]:
        segs = "".join(
            f"<div class='seg' title='{E(m['id'])} {m['inicio']:.0f}–{m['fin']:.0f} s · {E(m['tema'])}' "
            f"style='left:{100 * m['inicio'] / max(c['duracion'], 0.1):.2f}%;width:{max(0.6, 100 * m['duracion'] / max(c['duracion'], 0.1)):.2f}%'></div>"
            for m in por_clip.get(c["id"], []))
        usados = sum(m["duracion"] for m in por_clip.get(c["id"], []))
        h.append(f"<div class='timeline'><div class='row'><b>{E(c['nombre'])}</b><span class='sub'>{E(c['grabado'][:16].replace('T', ' '))} · "
                 f"{_hms(c['duracion'])} · se usó {_hms(usados)}</span></div><div class='bar'>{segs}</div></div>")
    if man.get("descartados"):
        h.append("<details style='margin:0 28px'><summary class='sub'>Archivos descartados ("
                 f"{len(man['descartados'])})</summary><ul>" + "".join(
                     f"<li>{E(Path(d['archivo']).name)}: {E(d['motivo'])}</li>" for d in man["descartados"]) + "</ul></details>")

    if largo:
        h.append("<h2>Video largo</h2><div class='grid'><div class='card' style='grid-column:1/-1;max-width:900px'>"
                 f"<video controls preload='metadata' poster='{E(_rel(largo['miniatura'], base))}' src='{E(_rel(largo['ruta'], base))}'></video>"
                 f"<div class='body'><b>{_hms(largo['duracion'])} · {len(largo['momentos'])} momentos</b><div class='desc'>"
                 + E("\n".join(f"{c['marca']} {c['titulo']}" for c in largo['capitulos'])) + "</div></div></div></div>")

    h.append("<h2>Plan de publicaciones</h2>")
    if not pubs:
        h.append("<p style='margin:0 28px' class='sub'>Todavía no hay plan.</p>")
    else:
        h.append("<table><tr><th>Fecha</th><th>Plataforma</th><th>Título</th><th>Estado</th></tr>" + "".join(
            f"<tr><td>{E(p['fecha'][:16].replace('T', ' '))}</td><td>{E(p['plataforma'])}</td><td>{E(p['titulo'])}</td>"
            f"<td><span class='badge {E(p['estado'])}'>{E(p['estado'])}</span></td></tr>" for p in pubs) + "</table>")
        if plan.get("sin_lugar"):
            h.append(f"<p style='margin:8px 28px' class='sub'>{len(plan['sin_lugar'])} videos no cupieron en el calendario; "
                     "sube plan.horizonte_dias o agrega horarios.</p>")

    h.append("<h2>Cada publicación</h2><div class='grid'>")
    for p in pubs:
        pid = E(p["id"])
        h.append(
            f"<div class='card'><video controls preload='none' poster='{E(_rel(p.get('miniatura'), base))}' src='{E(_rel(p['ruta'], base))}'></video>"
            f"<div class='body'><div class='row'><span id='st-{pid}' class='badge {E(p['estado'])}'>{E(p['estado'])}</span>"
            f"<span class='sub'>{E(p['plataforma'])} · {E(p['fecha'][:16].replace('T', ' '))} · {p['duracion']:.0f} s</span></div>"
            f"<b id='ti-{pid}'>{E(p['titulo'])}</b><div class='desc'>{E(p['descripcion'])}</div>"
            f"<div class='row acciones oculto'><button class='b-ok' onclick=\"estado('{pid}','aprobado')\">Aprobar</button>"
            f"<button class='b-no' onclick=\"estado('{pid}','rechazado')\">Rechazar</button>"
            f"<button class='b-ed' onclick=\"editar('{pid}')\">Editar título</button></div>"
            f"<div class='cli sub'>Aprobar: <code>vlog aprobar {pid}</code></div></div></div>")
    h.append("</div>")

    resto = [s for s in salidas if s["tipo"] == "corto" and not any(p["salida"] == s["id"] for p in pubs)]
    if resto:
        h.append("<h2>Cortos sin publicación asignada</h2><div class='grid'>" + "".join(
            f"<div class='card'><video controls preload='none' poster='{E(_rel(s['miniatura'], base))}' src='{E(_rel(s['ruta'], base))}'></video>"
            f"<div class='body'><b>{E(s['tema'])}</b><span class='sub'>{s['duracion']:.0f} s · puntaje {s['puntaje']:.2f}</span></div></div>"
            for s in resto) + "</div>")
    h.append(f"<p style='margin:28px' class='sub'>Siguiente paso: aprueba lo que te guste y corre <code>vlog publicar</code>. "
             f"Modo de publicación: <b>{E(cfg['publicacion']['modo'])}</b>.</p><script>{JS}</script></body></html>")
    corrida.preview.write_text("".join(h), encoding="utf-8")
    _resumen_md(corrida, cfg, man, momentos, salidas, plan)
    corrida.marcar("preview")
    return corrida.preview


def _resumen_md(corrida, cfg, man, momentos, salidas, plan) -> None:
    lineas = [f"# {cfg['proyecto']['nombre']}: {plan_mod.periodo_es(corrida.desde, corrida.hasta)}", "",
              f"- Grabaciones: {len(man['clips'])} ({_hms(man.get('duracion_total', 0))} de material)",
              f"- Momentos elegidos: {len(momentos)}",
              f"- Videos finales: {len([s for s in salidas if s['tipo'] in ('corto', 'largo')])}",
              f"- Publicaciones planeadas: {len(plan['publicaciones'])}", "", "## Calendario", "",
              "| Fecha | Plataforma | Título | Estado |", "|---|---|---|---|"]
    for p in plan["publicaciones"]:
        titulo = p["titulo"].replace("|", "\\|")
        lineas.append(f"| {p['fecha'][:16].replace('T', ' ')} | {p['plataforma']} | {titulo} | {p['estado']} |")
    (corrida.dir / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


# ---------- servidor local de revisión ----------

_RANGO = re.compile(r"bytes=(\d*)-(\d*)")


def _handler(corrida: Corrida, cfg: dict):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(corrida.dir), **kw)

        def log_message(self, fmt, *args):  # silencioso
            pass

        def _json(self, code: int, data) -> None:
            body = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                datos = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/api/estado":
                    tocados = plan_mod.cambiar_estado(corrida, datos["ids"], datos["estado"])
                elif self.path == "/api/editar":
                    tocados = [plan_mod.editar(corrida, datos["id"], titulo=datos.get("titulo"), descripcion=datos.get("descripcion"))["id"]]
                else:
                    return self._json(404, {"error": "ruta desconocida"})
                generar_preview(corrida, cfg)
                self._json(200, {"ok": True, "tocados": tocados})
            except Exception as e:  # noqa: BLE001
                self._json(400, {"error": str(e)})

        def send_head(self):
            # Soporte de Range para que Safari pueda reproducir los videos
            rango = self.headers.get("Range")
            ruta = Path(self.translate_path(self.path))
            if not rango or not ruta.is_file():
                return super().send_head()
            m = _RANGO.match(rango)
            tam = ruta.stat().st_size
            if not m:
                return super().send_head()
            ini = int(m.group(1)) if m.group(1) else max(0, tam - int(m.group(2) or 0))
            fin = int(m.group(2)) if m.group(1) and m.group(2) else tam - 1
            fin = min(fin, tam - 1)
            if ini > fin:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return None
            fh = ruta.open("rb")
            fh.seek(ini)
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", self.guess_type(str(ruta)))
            self.send_header("Content-Range", f"bytes {ini}-{fin}/{tam}")
            self.send_header("Content-Length", str(fin - ini + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self._restante = fin - ini + 1
            return fh

        def copyfile(self, source, outputfile):
            restante = getattr(self, "_restante", None)
            if restante is None:
                return super().copyfile(source, outputfile)
            while restante > 0:
                trozo = source.read(min(1 << 16, restante))
                if not trozo:
                    break
                outputfile.write(trozo)
                restante -= len(trozo)

    return Handler


def servir(corrida: Corrida, cfg: dict, puerto: int = 8765, abrir: bool = True) -> None:
    generar_preview(corrida, cfg)
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), _handler(corrida, cfg))
    url = f"http://127.0.0.1:{puerto}/preview.html"
    print(f"Preview en {url}  (Ctrl+C para cerrar)")
    if abrir:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
