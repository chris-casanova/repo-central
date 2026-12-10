"""Funciones puras de crecimiento y riesgo. Sin red, fáciles de probar."""
from __future__ import annotations

import math

import pandas as pd

DIAS_HABILES = 252  # acciones
DIAS_CRIPTO = 365   # cripto cotiza todos los días


def cagr(serie: pd.Series) -> float:
    """Crecimiento anual compuesto entre el primer y el último valor de una serie con índice de fechas."""
    s = serie.dropna()
    if len(s) < 2 or s.iloc[0] <= 0:
        return float("nan")
    anios = (s.index[-1] - s.index[0]).days / 365.25
    if anios <= 0:
        return float("nan")
    return (s.iloc[-1] / s.iloc[0]) ** (1 / anios) - 1


def cagr_ventana(serie: pd.Series, anios: float) -> float:
    """CAGR de los últimos `anios` años (NaN si no hay suficiente historia)."""
    s = serie.dropna()
    if s.empty:
        return float("nan")
    inicio = s.index[-1] - pd.DateOffset(days=int(anios * 365.25))
    if s.index[0] > inicio + pd.Timedelta(days=30):
        return float("nan")
    return cagr(s[s.index >= inicio])


def cagr_requerido(multiplo: float, anios: float) -> float:
    """Tasa anual necesaria para multiplicar un valor por `multiplo` en `anios` años."""
    if multiplo <= 0 or anios <= 0:
        raise ValueError("multiplo y anios deben ser positivos")
    return multiplo ** (1 / anios) - 1


def anios_para_multiplo(tasa: float, multiplo: float) -> float:
    """Años que tarda en multiplicarse por `multiplo` creciendo a `tasa` anual. inf si no crece."""
    if tasa <= 0 or math.isnan(tasa):
        return math.inf
    return math.log(multiplo) / math.log(1 + tasa)


def proyectar(valor: float, tasa: float, anios: float) -> float:
    return valor * (1 + tasa) ** anios


def volatilidad_anual(serie: pd.Series, dias_por_anio: int = DIAS_HABILES) -> float:
    r = serie.dropna().pct_change().dropna()
    if r.empty:
        return float("nan")
    return float(r.std() * math.sqrt(dias_por_anio))


def caida_maxima(serie: pd.Series) -> float:
    """Peor caída desde un máximo previo, como número negativo (-0.5 = -50%)."""
    s = serie.dropna()
    if s.empty:
        return float("nan")
    return float((s / s.cummax() - 1).min())
