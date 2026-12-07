"""05.12.2026: X-Sperre-Schalter (config x.gesperrt) schaltet alle X-Aufrufe ab."""
import os
import unittest

from social import kanaele

G = {"x_api_key": "a", "x_api_secret": "b", "x_access_token": "c", "x_access_secret": "d"}


class SperreTest(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("SOCIAL_X_GESPERRT", None)

    def test_gesperrt_heisst_nicht_verfuegbar(self):
        os.environ["SOCIAL_X_GESPERRT"] = "1"
        self.assertFalse(kanaele.verfuegbar(G)["x"])
        os.environ["SOCIAL_X_GESPERRT"] = "0"
        self.assertTrue(kanaele.verfuegbar(G)["x"])


if __name__ == "__main__":
    unittest.main()
