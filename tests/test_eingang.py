import sys
import unittest


class PrivatPaketTest(unittest.TestCase):
    """12.12.2026: Privat-Paket (Bitunix-Stil) wird nur zugestellt, nie gepostet."""

    def test_zustellung(self):
        import tempfile
        from pathlib import Path as _P
        sys.path.insert(0, str(_P(__file__).parent.parent / "tools"))
        import eingang

        class Fake:
            def __init__(self): self.log = []
            def text_senden(self, g, t): self.log.append(("text", t)); return True
            def bild_senden(self, g, f, t): self.log.append(("bild", f.name)); return True
            def video_senden(self, g, f, t): self.log.append(("video", f.name)); return True

        with tempfile.TemporaryDirectory() as t:
            ziel = _P(t)
            self.assertEqual(eingang.privat_senden(ziel, {}, Fake()), "")
            (ziel / "privat").mkdir()
            (ziel / "privat" / "x-bild.png").write_bytes(b"x")
            (ziel / "privat" / "reel.mp4").write_bytes(b"x")
            (ziel / "privat" / "x.txt").write_text("Hallo X")
            (ziel / "privat" / "insta.txt").write_text("Hallo Insta")
            f = Fake()
            hw = eingang.privat_senden(ziel, {}, f)
            self.assertIn("2 Dateien", hw)
            arten = [a for a, _ in f.log]
            self.assertEqual(arten.count("text"), 3)
            self.assertIn(("bild", "x-bild.png"), f.log)
            self.assertIn(("video", "reel.mp4"), f.log)
            self.assertTrue(any("Hallo Insta" in t for a, t in f.log if a == "text"))
