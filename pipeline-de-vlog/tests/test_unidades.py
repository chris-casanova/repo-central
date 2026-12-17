"""Pruebas rápidas de las piezas que no necesitan ffmpeg."""
from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from pipeline_vlog.config import ConfigError, load_config
from pipeline_vlog.momentos import candidatos, puntuar_ventanas, tema
from pipeline_vlog.plan import generar_slots, periodo_es
from pipeline_vlog.subtitulos import escribir_srt, recortar_segmentos


class Config(unittest.TestCase):
    def test_defaults_validos(self):
        cfg = load_config()
        self.assertEqual(cfg["publicacion"]["modo"], "simulacion")
        self.assertTrue(cfg["publicacion"]["requiere_aprobacion"])

    def test_archivo_mezcla_sobre_defaults(self):
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as fh:
            fh.write('[momentos]\nduracion_max = 30\n')
        cfg = load_config(fh.name)
        self.assertEqual(cfg["momentos"]["duracion_max"], 30)
        self.assertEqual(cfg["momentos"]["duracion_min"], 8.0)
        Path(fh.name).unlink()

    def test_errores_claros(self):
        with self.assertRaises(ConfigError):
            load_config(overrides={"momentos": {"duracion_min": 20, "duracion_max": 10}})
        with self.assertRaises(ConfigError):
            load_config(overrides={"plataformas": [{"nombre": "x", "tipo": "corto", "dias": ["lunez"], "horas": ["10:00"]}]})
        with self.assertRaises(ConfigError):
            load_config(overrides={"plataformas": [{"nombre": "x", "tipo": "corto", "dias": ["lunes"], "horas": ["25:00"]}]})


class Momentos(unittest.TestCase):
    def test_puntaje_sube_con_volumen_y_palabra_clave(self):
        energia = [-90] * 10 + [-12] * 10 + [-90] * 10
        segs = [{"inicio": 5.0, "fin": 9.0, "texto": "¡Wow, mira esto!"}]
        p, motivos = puntuar_ventanas(energia, 0.5, 15.0, [], segs, ["wow"], -38)
        self.assertEqual(max(p[:10]), 0.0)
        self.assertGreater(min(p[10:18]), 0.5)
        self.assertIn("palabra clave", motivos[12])

    def test_regiones_respetan_duracion(self):
        p = [0.0] * 20 + [0.8] * 200 + [0.0] * 20  # 100 s activos con ventanas de 0.5
        cm = {"duracion_min": 8, "duracion_max": 30, "puntaje_min": 0.15}
        cand = candidatos(p, 0.5, cm)
        self.assertGreaterEqual(len(cand), 3)
        for a, b in cand:
            self.assertLessEqual((b - a) * 0.5, 30)
            self.assertGreaterEqual((b - a) * 0.5, 8)

    def test_region_corta_se_alarga(self):
        p = [0.0] * 40 + [0.9] * 4 + [0.0] * 40
        (a, b), = candidatos(p, 0.5, {"duracion_min": 8, "duracion_max": 30, "puntaje_min": 0.15})
        self.assertEqual(b - a, 16)
        self.assertLessEqual(a, 40)
        self.assertGreaterEqual(b, 44)

    def test_tema(self):
        self.assertEqual(tema("Fuimos a la playa de Progreso, la playa estaba increíble"), "Playa fuimos progreso")


class Plan(unittest.TestCase):
    def test_slots(self):
        tz = ZoneInfo("America/Merida")
        plat = {"dias": ["lunes", "miercoles"], "horas": ["18:00", "09:00"], "max_por_dia": 1}
        slots = generar_slots(plat, date(2026, 12, 14), 7, tz)  # lunes 14
        self.assertEqual([s.strftime("%a %H:%M") for s in slots], ["Mon 09:00", "Wed 09:00"])

    def test_periodo_es(self):
        self.assertEqual(periodo_es(date(2026, 12, 1), date(2026, 12, 7)), "1 al 7 de diciembre")
        self.assertEqual(periodo_es(date(2026, 11, 28), date(2026, 12, 2)), "28 de noviembre al 2 de diciembre")


class Subtitulos(unittest.TestCase):
    def test_recorte_y_srt(self):
        segs = [{"inicio": 1, "fin": 4, "texto": "hola"}, {"inicio": 10, "fin": 12, "texto": "adiós"}]
        dentro = recortar_segmentos(segs, 2, 11)
        self.assertEqual([(s["inicio"], s["fin"]) for s in dentro], [(0, 2), (8, 9)])
        with tempfile.TemporaryDirectory() as d:
            ruta = escribir_srt(dentro, Path(d) / "a.srt")
            texto = ruta.read_text()
        self.assertIn("00:00:00,000 --> 00:00:02,000", texto)
        self.assertIn("adiós", texto)


if __name__ == "__main__":
    unittest.main()
