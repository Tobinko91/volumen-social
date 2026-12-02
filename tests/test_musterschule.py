"""S32 Pattern School: Reihe, Statistik aus Bot-Daten, Texte ohne fremde Zahlen, Bilder."""
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from social import musterschule as M
from social import pruefung

CFG = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml").read_text(encoding="utf-8"))
S = {"n": 12518, "treffer_pct": 51.9, "zufall_pct": 45.0, "vorsprung_pp": 6.8}


class ReiheTest(unittest.TestCase):
    def test_dreissig_folgen_vollstaendig(self):
        f = M.reihe()
        self.assertEqual(len(f), 30)
        self.assertEqual(len({x["key"] for x in f}), 30)
        for x in f:
            self.assertIn(x["richtung"], ("up", "down", "beide"))
            self.assertTrue(x.get("linie") or x.get("kerzen"), x["key"])
            if x["richtung"] == "beide":
                self.assertTrue(x.get("pfeil_hoch") and x.get("pfeil_runter"), x["key"])
            else:
                self.assertTrue(x.get("pfeil"), x["key"])
            for feld in ("erkennen", "lehrbuch", "warum"):   # keine Zahlen ohne Bot-Daten
                self.assertNotRegex(x[feld], r"\d", x["key"])

    def test_naechste(self):
        f = M.reihe()
        self.assertEqual(M.naechste(f, [])[0], 1)
        self.assertEqual(M.naechste(f, [f[0]["key"]])[1]["key"], f[1]["key"])
        self.assertIsNone(M.naechste(f, [x["key"] for x in f]))


class StatistikTest(unittest.TestCase):
    def _web(self, d):
        t = tempfile.mkdtemp()
        (Path(t) / "muster_des_tages.json").write_text(json.dumps(d))
        return t

    def test_quellen(self):
        self.assertEqual(M.statistik(self._web({"statistik_alle": {"HAMMER": S}}), "HAMMER"), S)
        self.assertEqual(M.statistik(self._web({"muster": "HAMMER", "statistik": S}), "HAMMER"), S)
        self.assertEqual(M.statistik(self._web({"lehrbuch_falsch": [{"muster": "DOUBLE_TOP", "statistik": S}]}),
                                     "DOUBLE_TOP"), S)
        self.assertIsNone(M.statistik(self._web({"statistik_alle": {"HAMMER": S}}), "DOJI"))
        self.assertIsNone(M.statistik(self._web({}), None))
        self.assertIsNone(M.statistik("/gibt/es/nicht", "HAMMER"))


class TexteTest(unittest.TestCase):
    def test_pruefung_und_schluss(self):
        f = M.reihe()
        for i, x in enumerate(f):
            s = S if x.get("bot") else None
            tx = M.texte(x, i + 1, 30, s, f[i + 1] if i + 1 < 30 else None)
            self.assertTrue(tx["zeilen"][-1].split(". ", 1)[-1].startswith("Follow us for more. Like and comment:")
                            or "Follow us for more. Like and comment:" in tx["zeilen"][-1])
            fehler = pruefung.pruefen(tx["zeilen"], {"fakten": {"statistik": s or {}}, "szenen": tx["zeilen"]},
                                      dict(CFG, sprache="en"), set())
            self.assertEqual([e for e in fehler if not e.startswith("zu lang")], [], x["key"])
            self.assertLessEqual(len(tx["x"]), 280)
            self.assertIn("Not financial advice.", tx["x"])

    def test_urteil(self):
        self.assertIn("edge", M.urteil(S))
        self.assertIn("Worse than random", M.urteil({"treffer_pct": 49.5, "zufall_pct": 55.0, "vorsprung_pp": -5.5}))
        self.assertIn("No real edge", M.urteil({"treffer_pct": 54.5, "zufall_pct": 55.0}))


class BildTest(unittest.TestCase):
    def test_alle_schemas_zeichnen(self):
        for x in M.reihe():
            for p in ("beide", "lehrbuch", ""):
                img = M.bild(x, x["name"], "UP or DOWN?", pfeile=p, karte_zeilen=[("a", "#FFFFFF", 40)])
                self.assertEqual(img.size, (1080, 1920))

    def test_szenen(self):
        f = M.reihe()
        with tempfile.TemporaryDirectory() as t:
            folgen, tx = M.szenen(f[1], 2, 30, S, f[2], Path(t), CFG)
            self.assertEqual(len(folgen), len(tx["zeilen"]))
            for sz in folgen:
                for png, sek in sz:
                    self.assertTrue(Path(png).exists())
                    self.assertGreater(sek, 0)


if __name__ == "__main__":
    unittest.main()
