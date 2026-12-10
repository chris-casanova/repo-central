import math

import pandas as pd
import pytest

from mercados import metricas as m
from mercados.escenario_2030 import analizar, a_markdown


def serie_crecimiento(tasa: float, anios: int = 10) -> pd.Series:
    idx = pd.date_range("2016-01-01", periods=anios * 365 + 1, freq="D")
    dias = (idx - idx[0]).days / 365.25
    return pd.Series(100 * (1 + tasa) ** dias, index=idx)


def test_cuadruplicar_en_4_anios_requiere_41_por_ciento():
    assert m.cagr_requerido(4, 4) == pytest.approx(0.4142, abs=1e-4)


def test_cagr_recupera_tasa_conocida():
    assert m.cagr(serie_crecimiento(0.10)) == pytest.approx(0.10, abs=1e-6)


def test_cagr_ventana_5_anios():
    assert m.cagr_ventana(serie_crecimiento(0.20), 5) == pytest.approx(0.20, abs=1e-3)


def test_cagr_ventana_sin_historia_suficiente():
    assert math.isnan(m.cagr_ventana(serie_crecimiento(0.2, anios=3), 10))


def test_anios_para_multiplo():
    assert m.anios_para_multiplo(0.03, 4) == pytest.approx(46.9, abs=0.1)
    assert math.isinf(m.anios_para_multiplo(-0.05, 4))


def test_caida_maxima():
    s = pd.Series([100, 200, 50, 150], index=pd.date_range("2020-01-01", periods=4))
    assert m.caida_maxima(s) == pytest.approx(-0.75)


def test_reporte_completo_sin_red():
    df = pd.DataFrame({
        "RAPIDO": analizar(serie_crecimiento(0.60), 4, 2030, False),
        "LENTO": analizar(serie_crecimiento(0.05), 4, 2030, True),
    }).T
    md = a_markdown(df, 4, 2030, "PIB de prueba")
    assert "| RAPIDO |" in md and "✅" in md and "❌" in md
