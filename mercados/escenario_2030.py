"""Reporte: ¿qué tanto han crecido los activos y qué haría falta para un ×N al año meta?

    python -m mercados.escenario_2030
    python -m mercados.escenario_2030 --multiplo 4 --meta 2030 --tickers NVDA BTC-USD
"""
from __future__ import annotations

import argparse
import math
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from . import datos, metricas as m

RAIZ = Path(__file__).resolve().parent.parent


def analizar(serie: pd.Series, multiplo: float, anio_meta: int, es_cripto: bool) -> dict:
    hoy = serie.dropna().index[-1]
    anios_restantes = max((pd.Timestamp(f"{anio_meta}-12-31") - hoy).days / 365.25, 0.01)
    c5, c10 = m.cagr_ventana(serie, 5), m.cagr_ventana(serie, 10)
    base = c5 if not math.isnan(c5) else m.cagr(serie)
    ultimo = float(serie.dropna().iloc[-1])
    return {
        "precio": ultimo,
        "cagr_5a": c5,
        "cagr_10a": c10,
        "cagr_requerido": m.cagr_requerido(multiplo, anios_restantes),
        "anios_al_multiplo": m.anios_para_multiplo(base, multiplo),
        f"proyeccion_{anio_meta}": m.proyectar(ultimo, base, anios_restantes) if not math.isnan(base) else float("nan"),
        "volatilidad": m.volatilidad_anual(serie, m.DIAS_CRIPTO if es_cripto else m.DIAS_HABILES),
        "caida_max": m.caida_maxima(serie),
    }


def pct(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.1%}"


def anios(x: float) -> str:
    return "nunca" if math.isinf(x) else f"{x:.1f}"


def a_markdown(df: pd.DataFrame, multiplo: float, anio_meta: int, pib_txt: str) -> str:
    req = df["cagr_requerido"].iloc[0]
    lineas = [
        f"# Escenario ×{multiplo:g} para {anio_meta} · {date.today():%Y-%m-%d}",
        "",
        f"Para hacer ×{multiplo:g} al cierre de {anio_meta} se necesita crecer **{req:.1%} al año**.",
        "",
        pib_txt,
        "",
        "| Activo | CAGR 5a | CAGR 10a | ¿Alcanza el ritmo? | Años al ×%g | Volatilidad | Caída máx |" % multiplo,
        "|---|---|---|---|---|---|---|",
    ]
    for t, f in df.iterrows():
        base = f["cagr_5a"] if not math.isnan(f["cagr_5a"]) else f["cagr_10a"]
        alcanza = "—" if math.isnan(base) else ("✅" if base >= f["cagr_requerido"] else "❌")
        lineas.append(
            f"| {t} | {pct(f['cagr_5a'])} | {pct(f['cagr_10a'])} | {alcanza} | {anios(f['anios_al_multiplo'])} "
            f"| {f['volatilidad']:.0%} | {f['caida_max']:.0%} |"
        )
    lineas += ["", "_Rendimiento pasado no garantiza rendimiento futuro. No es recomendación de inversión._"]
    return "\n".join(lineas)


def resumen_pib(multiplo: float) -> str:
    try:
        s = datos.pib("WLD")
        c = m.cagr(s[s.index >= s.index[-1] - pd.DateOffset(years=10)])
        return (f"**Economía mundial (PIB real, Banco Mundial):** creció {c:.1%} al año en los últimos 10 años; "
                f"a ese ritmo tarda {anios(m.anios_para_multiplo(c, multiplo))} años en hacer ×{multiplo:g}.")
    except Exception as e:  # sin red, API caída, etc.
        return f"_(No se pudo descargar el PIB mundial: {e})_"


def main() -> None:
    cfg = yaml.safe_load((RAIZ / "config" / "watchlist.yaml").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser()
    p.add_argument("--multiplo", type=float, default=cfg["escenario"]["multiplo"])
    p.add_argument("--meta", type=int, default=cfg["escenario"]["anio_meta"])
    p.add_argument("--tickers", nargs="*", help="sobrescribe la watchlist")
    a = p.parse_args()

    tickers = a.tickers or (cfg.get("acciones", []) + cfg.get("cripto", []))
    precios = datos.precios(tickers, anios=10)
    filas = {t: analizar(precios[t], a.multiplo, a.meta, t.endswith("-USD")) for t in precios.columns if precios[t].notna().sum() > 30}
    if not filas:
        raise SystemExit("No se descargaron precios. Revisa tu conexión o los tickers en config/watchlist.yaml.")
    df = pd.DataFrame(filas).T.sort_values("cagr_5a", ascending=False)

    salida = RAIZ / "reportes"
    salida.mkdir(exist_ok=True)
    nombre = f"escenario_{date.today():%Y-%m-%d}"
    df.to_csv(salida / f"{nombre}.csv")
    md = a_markdown(df, a.multiplo, a.meta, resumen_pib(a.multiplo))
    (salida / f"{nombre}.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"\nGuardado en reportes/{nombre}.md y .csv")


if __name__ == "__main__":
    main()
