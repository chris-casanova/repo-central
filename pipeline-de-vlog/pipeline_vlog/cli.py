"""Línea de comandos: `vlog <comando>` o `python -m pipeline_vlog <comando>`."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

from . import __version__
from .analisis import analizar
from .config import ConfigError, load_config
from .corrida import ETAPAS, Corrida, read_json
from .ingesta import ingerir, parse_fecha
from .media import FFmpegError, require_ffmpeg
from .momentos import elegir_momentos
from .plan import cambiar_estado, editar, planear
from .preview import generar_preview, servir
from .publicar import publicar
from .recorte import recortar

log = logging.getLogger("vlog")


def _base(cfg: dict, args) -> Path:
    return Path(args.salida or cfg["proyecto"]["carpeta_salida"]).expanduser()


def _periodo(args) -> tuple[date, date]:
    if args.ultimos:
        hoy = date.today()
        return hoy - timedelta(days=args.ultimos - 1), hoy
    if not (args.desde and args.hasta):
        raise SystemExit("Indica el periodo con --desde AAAA-MM-DD --hasta AAAA-MM-DD, o con --ultimos N (días)")
    return parse_fecha(args.desde), parse_fecha(args.hasta)


def _corrida(cfg: dict, args) -> Corrida:
    base = _base(cfg, args)
    if getattr(args, "desde", None) or getattr(args, "ultimos", None):
        a, b = _periodo(args)
        return Corrida(base, a, b)
    if args.corrida:
        return Corrida.desde_id(base, args.corrida)
    return Corrida.ultima(base)


def _entrada(cfg: dict, args) -> Path:
    entrada = args.entrada or cfg["ingesta"]["carpeta"]
    if not entrada:
        raise SystemExit("Indica la carpeta de grabaciones con --entrada o en ingesta.carpeta de la configuración")
    return Path(entrada)


def cmd_procesar(cfg, args):
    require_ffmpeg()
    a, b = _periodo(args)
    corrida = Corrida(_base(cfg, args), a, b)
    print(f"▶ Corrida {corrida.id} → {corrida.dir}")
    man = ingerir(_entrada(cfg, args), corrida, cfg)
    print(f"  1/6 Ingesta: {len(man['clips'])} grabaciones ({man['duracion_total'] / 60:.1f} min), {len(man['descartados'])} descartadas")
    if not man["clips"]:
        print("  No hay grabaciones en ese periodo. Revisa la carpeta y las fechas.")
        return 1
    analizar(corrida, cfg, forzar=args.forzar)
    print("  2/6 Análisis listo")
    momentos = elegir_momentos(corrida, cfg)
    print(f"  3/6 Momentos elegidos: {len(momentos)}")
    if not momentos:
        print("  No encontré momentos con suficiente puntaje. Prueba bajar momentos.puntaje_min.")
        return 1
    salidas = recortar(corrida, cfg)
    print(f"  4/6 Videos renderizados: {len(salidas)}")
    plan = planear(corrida, cfg)
    print(f"  5/6 Publicaciones planeadas: {len(plan['publicaciones'])} (desde {plan['inicio']})")
    ruta = generar_preview(corrida, cfg)
    print(f"  6/6 Preview: {ruta}")
    print("\nSiguiente: revisa el preview (vlog preview --servir), aprueba y corre vlog publicar.")
    return 0


def cmd_ingerir(cfg, args):
    require_ffmpeg()
    man = ingerir(_entrada(cfg, args), _corrida(cfg, args), cfg)
    print(f"{len(man['clips'])} grabaciones, {len(man['descartados'])} descartadas")


def cmd_analizar(cfg, args):
    require_ffmpeg()
    print(f"{len(analizar(_corrida(cfg, args), cfg, forzar=args.forzar))} clips analizados")


def cmd_momentos(cfg, args):
    for m in elegir_momentos(_corrida(cfg, args), cfg):
        print(f"{m['id']}  {m['nombre_clip']}  {m['inicio']:7.1f}-{m['fin']:7.1f}s  puntaje {m['puntaje']:.2f}  {m['tema']}")


def cmd_recortar(cfg, args):
    require_ffmpeg()
    corrida = _corrida(cfg, args)
    for s in recortar(corrida, cfg):
        print(f"{s['id']:10s} {s['formato']:10s} {s['duracion']:6.1f}s  {s['ruta']}")
    if corrida.plan.exists():  # mantener plan y preview al día con los videos nuevos
        planear(corrida, cfg)
        generar_preview(corrida, cfg)
        print("Plan y preview actualizados.")


def cmd_planear(cfg, args):
    plan = planear(_corrida(cfg, args), cfg)
    for p in plan["publicaciones"]:
        print(f"{p['fecha'][:16]}  {p['plataforma']:16s} {p['estado']:10s} {p['titulo']}")


def cmd_preview(cfg, args):
    corrida = _corrida(cfg, args)
    if args.servir:
        servir(corrida, cfg, puerto=args.puerto, abrir=not args.no_abrir)
    else:
        print(generar_preview(corrida, cfg))


def _cmd_estado_items(estado):
    def f(cfg, args):
        corrida = _corrida(cfg, args)
        tocados = cambiar_estado(corrida, args.ids, estado, nota=args.nota)
        generar_preview(corrida, cfg)
        print(f"{len(tocados)} publicaciones → {estado}" + ("" if tocados else " (ninguna coincidió)"))
        for t in tocados:
            print("  " + t)
    return f


def cmd_editar(cfg, args):
    corrida = _corrida(cfg, args)
    p = editar(corrida, args.id, titulo=args.titulo, descripcion=args.descripcion, fecha=args.fecha)
    generar_preview(corrida, cfg)
    print(f"{p['id']}: {p['fecha'][:16]}  {p['titulo']}")


def cmd_publicar(cfg, args):
    corrida = _corrida(cfg, args)
    if args.real and cfg["publicacion"]["modo"] != "real":
        print("Pediste --real pero publicacion.modo no es 'real' en la configuración: voy a simular.")
    hechos = publicar(corrida, cfg, real=args.real, ignorar_fecha=args.ignorar_fecha, solo=args.solo)
    generar_preview(corrida, cfg)
    if not hechos:
        print("Nada para publicar ahora (¿falta aprobar o todavía no es la hora?).")
    for p in hechos:
        print(f"{p['estado']:10s} {p['id']}  {p.get('url') or p.get('nota') or ''}")


def cmd_estado(cfg, args):
    corrida = _corrida(cfg, args)
    est = corrida.estado()["etapas"]
    print(f"Corrida {corrida.id}  ({corrida.dir})")
    for e in ETAPAS:
        info = est.get(e)
        print(f"  {'✓' if info else '·'} {e:12s} {info['terminada'] if info else ''}")
    plan = read_json(corrida.plan)
    if plan:
        cuenta: dict[str, int] = {}
        for p in plan["publicaciones"]:
            cuenta[p["estado"]] = cuenta.get(p["estado"], 0) + 1
        print("  Publicaciones: " + ", ".join(f"{k} {v}" for k, v in cuenta.items()))


def cmd_youtube(cfg, args):
    from .publicadores.youtube import autorizar
    print(f"Credencial guardada en {autorizar(args.secreto)}")


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vlog", description="Pipeline de vlog: de grabaciones a publicaciones.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("-c", "--config", help="archivo TOML de configuración (por defecto vlog.toml si existe)")
    p.add_argument("-v", "--verboso", action="store_true")
    sub = p.add_subparsers(dest="comando", required=True)

    def comun(sp, periodo=True):
        sp.add_argument("--salida", help="carpeta base de salida (sobrescribe proyecto.carpeta_salida)")
        sp.add_argument("--corrida", help="id de la corrida (AAAA-MM-DD_AAAA-MM-DD); por defecto la más reciente")
        if periodo:
            sp.add_argument("--desde")
            sp.add_argument("--hasta")
            sp.add_argument("--ultimos", type=int, help="procesar los últimos N días (incluye hoy)")
        return sp

    sp = comun(sub.add_parser("procesar", help="todo el pipeline hasta el preview"))
    sp.add_argument("-e", "--entrada", help="carpeta con las grabaciones")
    sp.add_argument("--forzar", action="store_true", help="re-analizar aunque ya exista")
    sp.set_defaults(func=cmd_procesar)

    sp = comun(sub.add_parser("ingerir", help="1. buscar grabaciones del periodo"))
    sp.add_argument("-e", "--entrada")
    sp.set_defaults(func=cmd_ingerir)
    sp = comun(sub.add_parser("analizar", help="2. volumen, escenas y transcripción"))
    sp.add_argument("--forzar", action="store_true")
    sp.set_defaults(func=cmd_analizar)
    comun(sub.add_parser("momentos", help="3. elegir mejores momentos")).set_defaults(func=cmd_momentos)
    comun(sub.add_parser("recortar", help="4. renderizar cortos y video largo")).set_defaults(func=cmd_recortar)
    comun(sub.add_parser("planear", help="5. calendario de publicaciones")).set_defaults(func=cmd_planear)
    sp = comun(sub.add_parser("preview", help="6. generar/servir el preview"))
    sp.add_argument("--servir", action="store_true", help="servidor local con botones de aprobar")
    sp.add_argument("--puerto", type=int, default=8765)
    sp.add_argument("--no-abrir", action="store_true")
    sp.set_defaults(func=cmd_preview)

    for nombre, estado in (("aprobar", "aprobado"), ("rechazar", "rechazado"), ("pendiente", "pendiente")):
        sp = comun(sub.add_parser(nombre, help=f"marcar publicaciones como {estado} (ids, plataforma, salida o 'todo')"), periodo=False)
        sp.add_argument("ids", nargs="+")
        sp.add_argument("--nota")
        sp.set_defaults(func=_cmd_estado_items(estado))

    sp = comun(sub.add_parser("editar", help="cambiar título, descripción o fecha de una publicación"), periodo=False)
    sp.add_argument("id")
    sp.add_argument("--titulo")
    sp.add_argument("--descripcion")
    sp.add_argument("--fecha", help="AAAA-MM-DDTHH:MM (hora local)")
    sp.set_defaults(func=cmd_editar)

    sp = comun(sub.add_parser("publicar", help="7. publicar lo aprobado cuya hora ya llegó"), periodo=False)
    sp.add_argument("--real", action="store_true", help="publicar de verdad (requiere publicacion.modo = 'real')")
    sp.add_argument("--ignorar-fecha", action="store_true", help="no esperar a la fecha del plan")
    sp.add_argument("--solo", nargs="+", help="solo estos ids o plataformas")
    sp.set_defaults(func=cmd_publicar)

    comun(sub.add_parser("estado", help="ver qué etapas ya corrieron"), periodo=False).set_defaults(func=cmd_estado)

    sp = sub.add_parser("youtube-autorizar", help="autorizar la subida a YouTube (una sola vez)")
    sp.add_argument("--secreto", required=True, help="client_secret.json de Google Cloud (app de escritorio)")
    sp.set_defaults(func=cmd_youtube)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verboso else logging.INFO, format="  %(message)s")
    try:
        ruta_cfg = args.config or ("vlog.toml" if Path("vlog.toml").exists() else None)
        cfg = load_config(ruta_cfg)
        return args.func(cfg, args) or 0
    except (ConfigError, FFmpegError, FileNotFoundError, ValueError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
