"""S31 Zeitversetzt posten (Entscheidung Tobias 02.11.2026): einmal freigeben, jeder Kanal zu seiner Zeit.

- Telegram und X sofort (Telegram zuerst: „Live alerts first on Telegram“ bleibt wahr).
- Instagram, TikTok, YouTube zur US-Hauptzeit (Fenster in deutscher Zeit, config zeitplan.fenster).
  Freigabe innerhalb des Fensters: sofort. Davor: wartet bis Fensterbeginn. Danach: naechster Tag.
- News und Redaktions-Beitraege (Eilmeldungen, Wahl) gehen ueberall sofort raus (zeitplan.sofort_formate).
- TikTok bei „Alle Kanäle“ nur Videos und Bilderserien (zeitplan.nur_video), einzeln per Knopf geht alles.
- Reels verteilen (Wunsch Tobias 23.12.2026, keine Klumpen): Reels aus dem Redaktions-Chat folgen jetzt auch den
  Fenstern (zeitplan.sofort_nur_bilder), und je Kanal liegen mindestens zeitplan.abstand_min Minuten zwischen zwei
  Posts. Ist der Platz belegt, rueckt der Post nach hinten; passt er nicht mehr vor Fensterende, kommt er am
  naechsten Tag zu Fensterbeginn. Datei `sofort` im Beitragsordner (Eilmeldung) = ueberall sofort.
Nur fuer „Alle Kanäle“ und das Freigabe-Tor; ein einzelner Kanal-Knopf postet immer sofort.
"""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")


def faellig(fenster: str, jetzt: float, ende: str = "23:59") -> float:
    """Zeitpunkt (Unix), zu dem in diesem Fenster gepostet wird: jetzt, wenn wir drin sind, sonst Fensterbeginn."""
    t = dt.datetime.fromtimestamp(jetzt, BERLIN)
    h, m = map(int, fenster.split(":"))
    eh, em = map(int, ende.split(":"))
    start = t.replace(hour=h, minute=m, second=0, microsecond=0)
    schluss = t.replace(hour=eh, minute=em, second=59, microsecond=0)
    if start <= t <= schluss:
        return jetzt
    if t < start:
        return start.timestamp()
    return (start + dt.timedelta(days=1)).timestamp()


def freier_platz(wann: float, fenster: str, ende: str, belegt: list[float], abstand_s: float) -> float:
    """Fruehester Zeitpunkt ab `wann`, der von allen belegten Zeiten mindestens abstand_s entfernt ist und im Fenster
    liegt (sonst naechster Tag zu Fensterbeginn)."""
    for _ in range(200):
        nah = [b for b in belegt if abs(wann - b) < abstand_s]
        if not nah:
            t = dt.datetime.fromtimestamp(wann, BERLIN)
            eh, em = map(int, ende.split(":"))
            if t > t.replace(hour=eh, minute=em, second=59, microsecond=0):   # zu spaet am Tag
                wann = faellig(fenster, wann + 1, ende)
                continue
            return wann
        wann = max(nah) + abstand_s
        if dt.datetime.fromtimestamp(wann, BERLIN).date() != dt.datetime.fromtimestamp(max(nah), BERLIN).date():
            wann = faellig(fenster, wann, ende)
    return wann


def aufteilen(ziele: list[str], format_: str, ist_bild: bool, cfg: dict, jetzt: float,
              belegt: dict | None = None, eilig: bool = False) -> tuple[list[str], dict]:
    """-> (jetzt posten, {kanal: zeitpunkt} spaeter). ist_bild = einzelnes Bild (kein Video, keine Bilderserie).
    belegt = {kanal: [Zeitpunkte schon geposteter/geplanter Beitraege]}, eilig = Datei `sofort` im Ordner."""
    z = cfg.get("zeitplan") or {}
    if not z.get("aktiv"):
        return ziele, {}
    if ist_bild:
        ziele = [k for k in ziele if k not in (z.get("nur_video") or [])]
    if eilig:
        return ziele, {}
    if format_ in (z.get("sofort_formate") or []) and not (format_ in (z.get("sofort_nur_bilder") or []) and not ist_bild):
        return ziele, {}
    abstand = float(z.get("abstand_min", 0)) * 60
    sofort, spaeter = [], {}
    for k in ziele:
        f = (z.get("fenster") or {}).get(k)
        wann = faellig(f, jetzt, z.get("ende", "23:59")) if f else jetzt
        if f and abstand:
            wann = freier_platz(wann, f, z.get("ende", "23:59"), (belegt or {}).get(k, []), abstand)
        if wann <= jetzt:
            sofort.append(k)
        else:
            spaeter[k] = wann
    return sofort, spaeter


def uhr(ts: float) -> str:
    t = dt.datetime.fromtimestamp(ts, BERLIN)
    heute = dt.datetime.now(BERLIN).date()
    return t.strftime("%H:%M") + ("" if t.date() == heute else " (morgen)" if t.date() == heute + dt.timedelta(days=1)
                                  else t.strftime(" (%d.%m.)"))


def belegt_sammeln(ausgabe, protokoll: list[dict], ohne: str = "") -> dict:
    """{kanal: [Zeitpunkte]} aus geplanten Beitraegen (gepostet.json) und schon geposteten (Protokoll)."""
    import json
    out: dict = {}
    for p in sorted(ausgabe.glob("*/gepostet.json")):
        if p.parent.name == ohne:
            continue
        try:
            st = json.loads(p.read_text())
        except Exception:
            continue
        if st.get("verworfen"):
            continue
        for k, wann in (st.get("geplant") or {}).items():
            if k not in st:
                out.setdefault(k, []).append(wann)
    for e in protokoll:
        if e.get("ereignis") == "gepostet" and e.get("kanal"):
            out.setdefault(e["kanal"], []).append(e["ts"])
    return out
