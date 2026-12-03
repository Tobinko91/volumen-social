"""S33 Copy-Trades: Screenshot erkennen, Tagesliste, Reel-Ordner, TikTok-Sperre fuer Werbung."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image

from social import copytrades as C

HIER = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((HIER / "config.yaml").read_text(encoding="utf-8"))
sys.path.insert(0, str(HIER / "tools"))


def png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (600, 1200), (20, 20, 20)).save(b, "PNG")
    return b.getvalue()


class Antwort:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return {"content": [{"type": "text", "text": json.dumps(self.d)}], "stop_reason": "end_turn"}


T = 1764750000.0   # fester Zeitpunkt


class ErkennenTest(unittest.TestCase):
    def test_ok_und_bild_wird_mitgeschickt(self):
        gesendet = {}

        def post(url, headers=None, json=None, timeout=None):
            gesendet.update(json)
            return Antwort({"ok": True, "coin": "SOLUSDT", "richtung": "Long", "hebel": 10, "pnl_pct": 42.31,
                            "pnl_usdt": 12.5})
        t = C.erkennen(png(), CFG, "k", post=post)
        self.assertEqual((t["coin"], t["richtung"], t["pnl_pct"]), ("SOL", "long", 42.31))
        self.assertEqual(gesendet["messages"][0]["content"][0]["type"], "image")

    def test_nicht_erkannt(self):
        t = C.erkennen(png(), CFG, "k", post=lambda *a, **k: Antwort({"ok": False, "grund": "Chart"}))
        self.assertFalse(t["ok"])


class ListeTest(unittest.TestCase):
    def test_speichern_entfernen_beitrag(self):
        with tempfile.TemporaryDirectory() as d:
            a = Path(d)
            gew = {"ok": True, "coin": "SOL", "richtung": "long", "hebel": 10, "pnl_pct": 42.31, "pnl_usdt": 12.5}
            verl = dict(gew, coin="ETH", pnl_pct=-5.0, pnl_usdt=-1.0)
            self.assertIn("Kommt ins Reel", C.speichern(a, png(), gew, T))
            self.assertIn("nicht ins Reel", C.speichern(a, png(), verl, T))
            C.speichern(a, png(), dict(gew, coin="ARB", pnl_pct=12.0), T)
            self.assertIn("ETH", C.uebersicht(a, T))
            self.assertIn("entfernt", C.entfernen(a, 3, T))
            ordner = C.beitrag(a, CFG, T)
            self.assertTrue((ordner / C.KEIN_TIKTOK).exists())
            self.assertTrue(C.ist_werbung(ordner))
            spec = json.loads((ordner / "reel.json").read_text())
            self.assertEqual(len(spec["szenen"]), 2)           # 1 Gewinner + Abspann, Verlierer nicht
            x = (ordner / "post_x.txt").read_text()
            self.assertLessEqual(len(x), 280)
            tg = (ordner / "post_telegram.txt").read_text()
            for pflicht in ("#ad", "Not available in the US", "Not financial advice.", "AltcoinCopyWhales"):
                self.assertIn(pflicht, tg)
            self.assertNotIn("ETH", tg)
            for w in CFG["pruefung"]["verboten"]:
                if w != "financial advice":
                    self.assertNotIn(w, (x + tg).lower())

    def test_ohne_gewinner_kein_beitrag(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(C.beitrag(Path(d), CFG, T))

    def test_ist_werbung_am_text(self):
        with tempfile.TemporaryDirectory() as d:
            o = Path(d)
            (o / "post_telegram.txt").write_text("Sign up: https://www.bitunix.com/register?vipCode=X")
            self.assertTrue(C.ist_werbung(o))
            (o / "post_telegram.txt").write_text("BTC news")
            self.assertFalse(C.ist_werbung(o))


class FreigabeTest(unittest.TestCase):
    def test_tiktok_knopf_gesperrt(self):
        import freigabe
        with tempfile.TemporaryDirectory() as d:
            alt = freigabe.AUSGABE
            freigabe.AUSGABE = Path(d)
            try:
                o = Path(d) / "chat_20261203-copy-trading"
                o.mkdir()
                (o / "post.png").write_bytes(png())
                (o / "post_telegram.txt").write_text("#ad · Bitunix partner")
                self.assertIn("Nicht auf TikTok", freigabe.posten({}, o.name, "tt"))
            finally:
                freigabe.AUSGABE = alt

    def test_befehl_copy(self):
        import freigabe
        with tempfile.TemporaryDirectory() as d:
            alt = freigabe.AUSGABE
            freigabe.AUSGABE = Path(d)
            try:
                self.assertIn("noch keine Copy-Trades", freigabe.befehl({}, "/copy"))
            finally:
                freigabe.AUSGABE = alt


if __name__ == "__main__":
    unittest.main()
