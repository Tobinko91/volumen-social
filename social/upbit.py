"""Upbit-Listing-Alarm (Wunsch Tobias 29.12.2026): neue Coins auf Upbit sofort an Tobias im Redaktions-Bot.

Quellen (beide oeffentlich, ohne Schluessel; nicht offiziell dokumentiert, koennen sich aendern):
- Ankuendigungen  api-manager.upbit.com/api/v1/announcements (Kategorie trade) -> meist Minuten bis Stunden vor Handelsstart
- Marktliste      api.upbit.com/v1/market/all -> neuer KRW-/USDT-/BTC-Markt = Handel ist offen (Rueckfallebene)
Dazu: Gibt es den Coin als Perp auf Bitunix (Kurs beim Alarm)? Nachmeldung nach 1 Std. und 24 Std. mit der echten
Kursveraenderung auf Bitunix, damit wir eine eigene, ehrliche Statistik bekommen (stand.json -> verlauf).
"""
from __future__ import annotations

import re
import time

import requests

ANKUENDIGUNGEN = "https://api-manager.upbit.com/api/v1/announcements"
MAERKTE = "https://api.upbit.com/v1/market/all"
BITUNIX = "https://fapi.bitunix.com/api/v1/futures/market/tickers"
NOTIZ_URL = "https://upbit.com/service_center/notice?id={id}"

LISTING_WORTE = ["디지털 자산 추가", "신규 거래지원", "market support for", "new digital asset", "거래지원 개시"]
AUSSCHLUSS = ["종료", "유의", "swap", "migrat", "rebrand", "변경", "중단", "end of", "termination", "caution", "delist"]
KEIN_TICKER = {"KRW", "BTC", "USDT", "ETH", "NFT", "API"}
TICKER_RE = re.compile(r"\(([A-Z0-9]{2,12})\)")


def ist_listing(titel: str) -> bool:
    t = titel.lower()
    return any(w in t for w in LISTING_WORTE) and not any(w in t for w in AUSSCHLUSS)


def ticker(titel: str) -> list[str]:
    out = []
    for tk in TICKER_RE.findall(titel):
        if tk not in KEIN_TICKER and not tk.isdigit() and tk not in out:
            out.append(tk)
    return out


def maerkte_im_titel(titel: str) -> list[str]:
    return [m for m in ("KRW", "USDT", "BTC") if m in titel.upper()]


def _titel_suchen(obj) -> list[dict]:
    """Findet in verschachteltem JSON alle Eintraege mit 'title' (Aufbau der Schnittstelle aendert sich gelegentlich)."""
    gef = []
    if isinstance(obj, dict):
        if isinstance(obj.get("title"), str):
            gef.append(obj)
        for v in obj.values():
            gef += _titel_suchen(v)
    elif isinstance(obj, list):
        for v in obj:
            gef += _titel_suchen(v)
    return gef


def ankuendigungen(get=requests.get) -> list[dict]:
    r = get(ANKUENDIGUNGEN, params={"os": "web", "page": 1, "per_page": 20, "category": "trade"},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    out = []
    for a in _titel_suchen(r.json()):
        if ist_listing(a["title"]) and ticker(a["title"]):
            out.append({"id": f"a-{a.get('id') or a['title']}", "notiz": a.get("id"), "titel": a["title"],
                        "ticker": ticker(a["title"]), "maerkte": maerkte_im_titel(a["title"])})
    return out


def maerkte(get=requests.get) -> set[str]:
    r = get(MAERKTE, timeout=15)
    r.raise_for_status()
    return {m["market"] for m in r.json() if m.get("market")}


def bitunix_kurse(get=requests.get) -> dict:
    r = get(BITUNIX, timeout=15)
    r.raise_for_status()
    out = {}
    for x in r.json().get("data") or []:
        s = x.get("symbol", "")
        if s.endswith("USDT"):
            try:
                out[s[:-4]] = float(x.get("lastPrice") or x.get("last") or 0)
            except (TypeError, ValueError):
                pass
    return out


def _preis(p: float) -> str:
    return f"{p:.6g}"


def meldung(tk: str, titel: str, maerkte_: list[str], kurs: float | None, notiz=None, quelle="Ankündigung") -> str:
    z = [f"🚨 UPBIT-LISTING: {tk}", "", titel, ""]
    if maerkte_:
        z.append("Märkte: " + ", ".join(maerkte_))
    z.append(f"Bitunix-Perp: ja · Kurs jetzt {_preis(kurs)} USDT" if kurs else "Bitunix-Perp: nein (noch nicht gelistet)")
    z.append(f"Quelle: Upbit-{quelle}")
    if notiz:
        z.append(NOTIZ_URL.format(id=notiz))
    z += ["", "Nachmeldung mit der echten Kursveränderung kommt nach 1 Std. und 24 Std."]
    return "\n".join(z)


def pruefen(stand: dict, get=requests.get, jetzt: float | None = None) -> list[str]:
    """Ein Durchlauf. Gibt die zu sendenden Nachrichten zurueck und aktualisiert `stand` (seen, maerkte, offen, verlauf).
    Beim ersten Lauf wird nur gemerkt (sonst kaemen alte Listings als neu)."""
    jetzt = jetzt or time.time()
    erst = not stand.get("bereit")
    seen = set(stand.get("seen", []))
    nachrichten, neu = [], []          # neu: (ticker, titel, maerkte, notiz, quelle)
    try:
        for a in ankuendigungen(get):
            if a["id"] in seen:
                continue
            seen.add(a["id"])
            for tk in a["ticker"]:
                neu.append((tk, a["titel"], a["maerkte"], a["notiz"], "Ankündigung"))
    except Exception as e:  # noqa: BLE001
        stand["fehler_ank"] = f"{time.strftime('%F %T')} {str(e)[:120]}"
    try:
        jetzt_m = maerkte(get)
        alt = set(stand.get("maerkte", []))
        if alt:
            for m in sorted(jetzt_m - alt):
                if not m.startswith("KRW-"):   # Pump-Ausloeser ist der KRW-Markt
                    continue
                quote, _, tk = m.partition("-")
                neu.append((tk, f"Neuer Markt {m} ist offen (Handel gestartet)", [quote], None, "Marktliste"))
        stand["maerkte"] = sorted(jetzt_m)
    except Exception as e:  # noqa: BLE001
        stand["fehler_markt"] = f"{time.strftime('%F %T')} {str(e)[:120]}"
    gemeldet = stand.setdefault("gemeldet", {})    # ticker -> ts (je Coin hoechstens 1 Alarm in 7 Tagen)
    offen = stand.setdefault("offen", [])
    if neu and not erst:
        try:
            kurse = bitunix_kurse(get)
        except Exception:  # noqa: BLE001
            kurse = {}
        for tk, titel, mk, notiz, quelle in neu:
            if tk in gemeldet and jetzt - gemeldet[tk] < 7 * 86400:
                continue
            gemeldet[tk] = jetzt
            k = kurse.get(tk)
            nachrichten.append(meldung(tk, titel, mk, k, notiz, quelle))
            if k:
                offen.append({"tk": tk, "ts": jetzt, "kurs": k, "n1": False, "n24": False})
    # Nachmeldungen 1 Std. / 24 Std.
    if any(not (o["n1"] and o["n24"]) for o in offen):
        try:
            kurse = bitunix_kurse(get)
        except Exception:  # noqa: BLE001
            kurse = {}
        for o in offen:
            k = kurse.get(o["tk"])
            if not k:
                continue
            for feld, std in (("n1", 1), ("n24", 24)):
                if not o[feld] and jetzt - o["ts"] >= std * 3600:
                    o[feld] = True
                    chg = (k / o["kurs"] - 1) * 100
                    o[f"chg{std}"] = round(chg, 1)
                    nachrichten.append(f"📊 Upbit-Listing {o['tk']} nach {std} Std.: {chg:+.1f} % auf Bitunix "
                                       f"({_preis(o['kurs'])} → {_preis(k)})")
    verlauf = stand.setdefault("verlauf", [])
    for o in [o for o in offen if o["n1"] and o["n24"]]:
        verlauf.append(o)
        offen.remove(o)
    stand["verlauf"] = verlauf[-200:]
    stand["seen"] = sorted(seen)[-500:]
    stand["bereit"] = True
    return nachrichten
