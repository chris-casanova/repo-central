"""Prueba de punta a punta con grabaciones sintéticas (requiere ffmpeg)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pipeline_vlog.analisis import analizar
from pipeline_vlog.config import load_config
from pipeline_vlog.corrida import Corrida, read_json
from pipeline_vlog.ingesta import ingerir
from pipeline_vlog.media import probe
from pipeline_vlog.momentos import elegir_momentos
from pipeline_vlog.plan import cambiar_estado, planear
from pipeline_vlog.preview import generar_preview
from pipeline_vlog.publicar import publicar
from pipeline_vlog.recorte import recortar
from datetime import date

from tests.utilidades import CFG_PRUEBA, HAY_FFMPEG, grabacion

TZ = ZoneInfo("America/Merida")


@unittest.skipUnless(HAY_FFMPEG, "requiere ffmpeg")
class PipelineCompleto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.entrada = base / "grabaciones"
        grabacion(cls.entrada / "dia1.mp4", "2026-12-01T16:00:00Z")
        grabacion(cls.entrada / "sub" / "dia3_vertical.mov", "2026-12-03T22:30:00Z", tamano="180x320", tramos=((2, 12),))
        grabacion(cls.entrada / "sin_audio.mp4", "2026-12-04T15:00:00Z", dur=12, audio=False)
        grabacion(cls.entrada / "fuera.mp4", "2026-11-20T15:00:00Z", dur=6)  # fuera del periodo
        cls.cfg = load_config(overrides=CFG_PRUEBA)
        cls.corrida = Corrida(base / "salida", date(2026, 12, 1), date(2026, 12, 7))

        cls.man = ingerir(cls.entrada, cls.corrida, cls.cfg)
        analizar(cls.corrida, cls.cfg)
        cls.momentos = elegir_momentos(cls.corrida, cls.cfg)
        cls.salidas = recortar(cls.corrida, cls.cfg)
        cls.plan = planear(cls.corrida, cls.cfg, ahora=datetime(2026, 12, 7, 12, 0, tzinfo=TZ))
        cls.preview = generar_preview(cls.corrida, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_ingesta_filtra_periodo(self):
        nombres = {c["nombre"] for c in self.man["clips"]}
        self.assertEqual(nombres, {"dia1.mp4", "dia3_vertical.mov", "sin_audio.mp4"})
        self.assertEqual(len(self.man["descartados"]), 1)
        fechas = [c["grabado"] for c in self.man["clips"]]
        self.assertEqual(fechas, sorted(fechas))

    def test_momentos_caen_en_zonas_con_sonido(self):
        self.assertGreater(len(self.momentos), 0)
        dia1 = [m for m in self.momentos if m["nombre_clip"] == "dia1.mp4"]
        self.assertTrue(dia1)
        for m in dia1:
            # el tramo elegido debe tocar alguno de los tramos con sonido (3-9 o 13-17)
            self.assertTrue(m["inicio"] < 9 and m["fin"] > 3 or m["inicio"] < 17 and m["fin"] > 13, m)
            self.assertLessEqual(m["duracion"], CFG_PRUEBA["momentos"]["duracion_max"] + 0.01)

    def test_videos_tienen_formato_correcto(self):
        cortos = [s for s in self.salidas if s["tipo"] == "corto"]
        self.assertEqual(len(cortos), len(self.momentos))
        for s in cortos:
            meta = probe(s["ruta"])
            self.assertEqual((meta["ancho"], meta["alto"]), (180, 320))
            self.assertTrue(meta["tiene_audio"], "el corto debe llevar pista de audio aunque el original no tenga")
            self.assertTrue(Path(s["miniatura"]).exists())
        largo = next(s for s in self.salidas if s["tipo"] == "largo")
        meta = probe(largo["ruta"])
        self.assertEqual((meta["ancho"], meta["alto"]), (320, 180))
        self.assertAlmostEqual(largo["duracion"], sum(s["duracion"] for s in self.salidas if s["tipo"] == "segmento"), delta=1.5)
        self.assertEqual(largo["capitulos"][0]["marca"], "0:00")

    def test_plan_respeta_calendario(self):
        pubs = self.plan["publicaciones"]
        self.assertTrue(pubs)
        largos = [p for p in pubs if p["plataforma"] == "youtube"]
        self.assertEqual(len(largos), 1)
        self.assertEqual(datetime.fromisoformat(largos[0]["fecha"]).weekday(), 6)  # domingo
        for p in pubs:
            self.assertEqual(p["estado"], "pendiente")
            self.assertGreaterEqual(p["fecha"][:10], "2026-12-08")
        porDia = {}
        for p in pubs:
            clave = (p["plataforma"], p["fecha"][:10])
            porDia[clave] = porDia.get(clave, 0) + 1
        self.assertTrue(all(v == 1 for v in porDia.values()))
        self.assertTrue((self.corrida.dir / "plan.ics").read_text().startswith("BEGIN:VCALENDAR"))

    def test_preview_y_publicacion_simulada(self):
        html = self.preview.read_text()
        self.assertIn("<video", html)
        self.assertIn("Plan de publicaciones", html)
        primero = self.plan["publicaciones"][0]
        # sin aprobar no se publica nada
        self.assertEqual(publicar(self.corrida, self.cfg, ignorar_fecha=True), [])
        cambiar_estado(self.corrida, [primero["id"]], "aprobado")
        hechos = publicar(self.corrida, self.cfg, real=True, ignorar_fecha=True)  # modo simulacion manda
        self.assertEqual([h["id"] for h in hechos], [primero["id"]])
        self.assertEqual(hechos[0]["estado"], "simulado")
        plan = read_json(self.corrida.plan)
        self.assertEqual(next(p for p in plan["publicaciones"] if p["id"] == primero["id"])["estado"], "simulado")
        self.assertIn("SIMULADO", self.corrida.bitacora.read_text())
        # replanear no pierde lo ya hecho
        plan2 = planear(self.corrida, self.cfg, ahora=datetime(2026, 12, 7, 12, 0, tzinfo=TZ))
        self.assertEqual(next(p for p in plan2["publicaciones"] if p["id"] == primero["id"])["estado"], "simulado")

    def test_cache_no_rerenderiza(self):
        antes = {s["ruta"]: Path(s["ruta"]).stat().st_mtime for s in self.salidas if s["tipo"] == "corto"}
        recortar(self.corrida, self.cfg)
        despues = {r: Path(r).stat().st_mtime for r in antes}
        self.assertEqual(antes, despues)


if __name__ == "__main__":
    unittest.main()
