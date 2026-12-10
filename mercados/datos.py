"""Descarga de datos: precios (Yahoo Finance vía yfinance) y PIB mundial (Banco Mundial, sin API key)."""
from __future__ import annotations

import pandas as pd
import requests

BANCO_MUNDIAL = "https://api.worldbank.org/v2/country/{pais}/indicator/{indicador}"
PIB_USD_CORRIENTES = "NY.GDP.MKTP.CD"
PIB_USD_CONSTANTES = "NY.GDP.MKTP.KD"  # real, sin inflación


def precios(tickers: list[str], anios: int = 10) -> pd.DataFrame:
    """Precios de cierre ajustados, una columna por ticker."""
    import yfinance as yf

    df = yf.download(tickers, period=f"{anios}y", auto_adjust=True, progress=False)["Close"]
    if isinstance(df, pd.Series):
        df = df.to_frame(tickers[0])
    return df


def pib(pais: str = "WLD", indicador: str = PIB_USD_CONSTANTES, desde: int = 2000) -> pd.Series:
    """PIB anual del Banco Mundial. pais: WLD (mundo), MEX, USA, CHN..."""
    url = BANCO_MUNDIAL.format(pais=pais, indicador=indicador)
    r = requests.get(url, params={"format": "json", "per_page": 100, "date": f"{desde}:2100"}, timeout=30)
    r.raise_for_status()
    filas = r.json()[1] or []
    datos = {pd.Timestamp(f"{f['date']}-12-31"): f["value"] for f in filas if f["value"] is not None}
    return pd.Series(datos, name=f"PIB {pais}").sort_index()
