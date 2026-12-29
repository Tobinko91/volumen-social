import unittest

from social import upbit


class Antwort:
    def __init__(self, daten):
        self.daten = daten

    def raise_for_status(self):
        pass

    def json(self):
        return self.daten


def falsch_get(ank, maerkte, kurse):
    def get(url, **kw):
        if url == upbit.ANKUENDIGUNGEN:
            return Antwort({"success": True, "data": {"notices": [{"id": i, "title": t} for i, t in ank]}})
        if url == upbit.MAERKTE:
            return Antwort([{"market": m} for m in maerkte])
        if url == upbit.BITUNIX:
            return Antwort({"data": [{"symbol": f"{k}USDT", "lastPrice": str(v)} for k, v in kurse.items()]})
        raise AssertionError(url)
    return get


class ErkennungTest(unittest.TestCase):
    def test_listing_titel(self):
        self.assertTrue(upbit.ist_listing("[거래] 아이오넷(IO) KRW, USDT 마켓 디지털 자산 추가"))
        self.assertTrue(upbit.ist_listing("Market Support for io.net(IO) (KRW, USDT Market)"))
        self.assertFalse(upbit.ist_listing("[거래] 아이오넷(IO) 거래지원 종료 안내"))
        self.assertFalse(upbit.ist_listing("[거래] 유의 종목 지정 안내 (XYZ)"))
        self.assertEqual(upbit.ticker("Market Support for io.net(IO) (KRW, USDT Market)"), ["IO"])
        self.assertEqual(upbit.maerkte_im_titel("아이오넷(IO) KRW, USDT 마켓 디지털 자산 추가"), ["KRW", "USDT"])


class AblaufTest(unittest.TestCase):
    def test_erster_lauf_nur_merken_dann_alarm_und_nachmeldung(self):
        stand = {}
        alt = [(1, "[거래] 무브먼트(MOVE) KRW 마켓 디지털 자산 추가")]
        self.assertEqual(upbit.pruefen(stand, falsch_get(alt, ["KRW-BTC"], {"MOVE": 1}), 1000), [])
        neu = alt + [(2, "[거래] 아이오넷(IO) KRW, USDT 마켓 디지털 자산 추가")]
        n = upbit.pruefen(stand, falsch_get(neu, ["KRW-BTC"], {"IO": 0.5}), 2000)
        self.assertEqual(len(n), 1)
        self.assertIn("UPBIT-LISTING: IO", n[0])
        self.assertIn("Kurs jetzt 0.5", n[0])
        self.assertIn("notice?id=2", n[0])
        # gleiche Meldung + neuer KRW-Markt desselben Coins -> kein zweiter Alarm (7 Tage je Coin)
        self.assertEqual(upbit.pruefen(stand, falsch_get(neu, ["KRW-BTC", "KRW-IO"], {"IO": 0.55}), 2100), [])
        n = upbit.pruefen(stand, falsch_get(neu, ["KRW-BTC", "KRW-IO"], {"IO": 0.6}), 2000 + 3600)
        self.assertEqual(n, ["📊 Upbit-Listing IO nach 1 Std.: +20.0 % auf Bitunix (0.5 → 0.6)"])
        n = upbit.pruefen(stand, falsch_get(neu, ["KRW-BTC", "KRW-IO"], {"IO": 0.4}), 2000 + 86400)
        self.assertIn("nach 24 Std.: -20.0 %", n[0])
        self.assertEqual(stand["verlauf"][0]["chg24"], -20.0)
        self.assertEqual(stand["offen"], [])

    def test_neuer_krw_markt_ohne_ankuendigung(self):
        stand = {}
        upbit.pruefen(stand, falsch_get([], ["KRW-BTC", "USDT-ABC"], {}), 1000)
        n = upbit.pruefen(stand, falsch_get([], ["KRW-BTC", "USDT-ABC", "USDT-XYZ", "KRW-ZZZ"], {}), 1060)
        self.assertEqual(len(n), 1)
        self.assertIn("UPBIT-LISTING: ZZZ", n[0])
        self.assertIn("Bitunix-Perp: nein", n[0])

    def test_fehler_der_quelle_bricht_nicht_ab(self):
        def kaputt(url, **kw):
            raise ConnectionError("weg")
        stand = {}
        self.assertEqual(upbit.pruefen(stand, kaputt, 1000), [])
        self.assertIn("weg", stand["fehler_ank"])


if __name__ == "__main__":
    unittest.main()
