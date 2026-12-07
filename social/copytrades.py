"""S33 Copy Trading „Closed today“ (Wunsch Tobias 03.12.2026).

Tobias schickt dem Redaktions-Bot Screenshots geschlossener Trades aus seinem Bitunix-Copy-Portfolio
„AltcoinTrading“. Claude liest je Bild Coin, Richtung, Hebel und Ergebnis aus; der Bot bestaetigt sofort
(„Erkannt: …“, falsch -> /copy weg N). Taeglich (plan.sh 17:30) wird daraus ein Reel mit den Gewinner-Trades
des Tages (Entscheidung Tobias 03.12.: nur Gewinner), danach Abspann mit Portfolio-Name, Code und Telegram.

Regeln (Entscheidung Tobias 03.12.2026):
  - jeder Beitrag „#ad · Bitunix partner“, Hinweis „Not available in the US & Canada“
  - NIE auf TikTok (Branded-Content-Verbot fuer Finanzprodukte/Krypto) -> Datei `kein_tiktok` im Ordner
  - Zahlen nur aus dem Screenshot; Tobias sieht die Vorschau vor dem Posten
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 1080, 1920
FUSS = "#ad · Bitunix partner · Not financial advice."
KEIN_TIKTOK = "kein_tiktok"

PROMPT = (
    "You read a screenshot from the Bitunix exchange app (copy trading / futures). It shows ONE closed trade or a "
    "share card of a closed position. Return ONLY a JSON object: {\"ok\": true|false, \"coin\": ticker without USDT, "
    "\"richtung\": \"long\"|\"short\", \"hebel\": number or null, \"pnl_pct\": number (ROI in percent, negative for a "
    "loss) or null, \"pnl_usdt\": number or null, \"grund\": short reason if ok is false}. ok=false if this is not a "
    "closed trade or the numbers are not readable. Never guess numbers.")


# ---------------------------------------------------------------- Einstellungen

def einstellungen(cfg: dict) -> dict:
    c = dict(cfg.get("copytrades") or {})
    c.setdefault("portfolio", "AltcoinTrading")
    c.setdefault("code", "AltcoinCopyWhales")
    c.setdefault("telegram", "t.me/altcoin_trading")
    c.setdefault("rabatt", "20% off futures fees, 10% off spot")
    c["link"] = c.get("link") or f"https://www.bitunix.com/register?vipCode={c['code']}"
    return c


def ist_werbung(ordner: Path) -> bool:
    """Affiliate-Beitrag? Dann nie TikTok. Marker-Datei oder Bitunix-Code/#ad im Text."""
    if (ordner / KEIN_TIKTOK).exists():
        return True
    try:
        t = (ordner / "post_telegram.txt").read_text(encoding="utf-8")
    except OSError:
        return False
    return "vipCode=" in t or "#ad" in t


# ---------------------------------------------------------------- Erkennen und speichern

def erkennen(bild: bytes, cfg: dict, api_key: str, post=None) -> dict:
    from . import claude
    kw = {"post": post} if post else {}
    art = "image/png" if bild[:4] == b"\x89PNG" else "image/jpeg"
    inhalt = [{"type": "image", "source": {"type": "base64", "media_type": art,
                                           "data": base64.b64encode(bild).decode()}},
              {"type": "text", "text": "Read this trade."}]
    d = claude.json_antwort(PROMPT, inhalt, cfg, api_key, max_tokens=500, **kw)
    if not d.get("ok") or not d.get("coin") or d.get("pnl_pct") is None:
        return {"ok": False, "grund": d.get("grund") or "kein geschlossener Trade erkannt"}
    r = str(d.get("richtung") or "").lower()
    return {"ok": True, "coin": str(d["coin"]).upper().replace("USDT", "").strip("$ /"),
            "richtung": r if r in ("long", "short") else "long",
            "hebel": d.get("hebel"), "pnl_pct": round(float(d["pnl_pct"]), 2),
            "pnl_usdt": None if d.get("pnl_usdt") is None else round(float(d["pnl_usdt"]), 2)}


def _tag(jetzt: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(jetzt or time.time()))


def _liste_p(ausgabe: Path, tag: str) -> Path:
    return ausgabe / "copytrades" / f"{tag}.json"


def laden(ausgabe: Path, tag: str) -> list[dict]:
    try:
        return json.loads(_liste_p(ausgabe, tag).read_text())
    except Exception:
        return []


def speichern(ausgabe: Path, bild: bytes, trade: dict, jetzt: float | None = None) -> str:
    """Screenshot + erkannter Trade in die Tagesliste. Rueckgabe: Antwort an Tobias."""
    tag = _tag(jetzt)
    liste = laden(ausgabe, tag)
    ordner = ausgabe / "copytrades" / tag
    ordner.mkdir(parents=True, exist_ok=True)
    nr = len(liste) + 1
    datei = ordner / f"{nr}.png"
    Image.open(__import__("io").BytesIO(bild)).convert("RGB").save(datei)
    liste.append(dict(trade, datei=str(datei), nr=nr))
    _liste_p(ausgabe, tag).write_text(json.dumps(liste))
    gewinner = [t for t in liste if t["pnl_pct"] > 0]
    zeile = f"Nr. {nr}: {beschreibung(trade)}"
    if trade["pnl_pct"] <= 0:
        return (f"📉 Erkannt, {zeile}\nVerlust-Trade: kommt nicht ins Reel (nur Gewinner). "
                f"Heute im Reel: {len(gewinner)} Trades.")
    return (f"✅ Erkannt, {zeile}\nKommt ins Reel „Closed today“ um 17:30 ({len(gewinner)} Gewinner heute).\n"
            f"Falsch gelesen? /copy weg {nr} · Liste: /copy · Sofort bauen: /copy jetzt")


def entfernen(ausgabe: Path, nr: int, jetzt: float | None = None) -> str:
    tag = _tag(jetzt)
    liste = laden(ausgabe, tag)
    neu = [t for t in liste if t.get("nr") != nr]
    if len(neu) == len(liste):
        return f"Nr. {nr} gibt es heute nicht.\n" + uebersicht(ausgabe, jetzt)
    _liste_p(ausgabe, tag).write_text(json.dumps(neu))
    return f"🗑 Nr. {nr} entfernt.\n" + uebersicht(ausgabe, jetzt)


def uebersicht(ausgabe: Path, jetzt: float | None = None) -> str:
    liste = laden(ausgabe, _tag(jetzt))
    if not liste:
        return ("Heute noch keine Copy-Trades. Schick mir einfach Screenshots geschlossener Trades aus Bitunix, "
                "dann baue ich um 17:30 das Reel „Closed today“.")
    return "Copy-Trades heute:\n" + "\n".join(
        f"{'✅' if t['pnl_pct'] > 0 else '📉'} {t['nr']}. {beschreibung(t)}" for t in liste)


def beschreibung(t: dict) -> str:
    h = f" {t['hebel']:g}x" if isinstance(t.get("hebel"), (int, float)) else ""
    u = f" ({t['pnl_usdt']:+.2f} USDT)" if t.get("pnl_usdt") is not None else ""
    return f"${t['coin']} {t['richtung'].upper()}{h}: {t['pnl_pct']:+.2f}%{u}"


# ---------------------------------------------------------------- Bilder und Texte

def _basis(etikett: str, titel: str, saat: int = 0):
    from . import design
    th = design.THEMEN["nacht"]
    img = design.hintergrund(th, W, H, saat=saat)
    design.marke(img, th, 70, 70, 64)
    d = ImageDraw.Draw(img)
    design.etikett(d, th, 70, 190, etikett, farbe=th.akzent)
    y = design.ueberschrift(d, th, 70, 260, titel, W - 140, groesse=84, max_zeilen=2)
    return img, th, y


def karte(t: dict, nr: int, gesamt: int, c: dict) -> Image.Image:
    from . import design
    from .design import font
    img, th, y = _basis(f"CLOSED TODAY · {nr}/{gesamt}", f"${t['coin']} {t['richtung'].upper()}", saat=nr)
    design.karte(img, th, (70, y + 50, W - 70, y + 330))
    d = ImageDraw.Draw(img)
    d.text((120, y + 80), f"{t['pnl_pct']:+.2f}%".replace("-", "−"), font=font("Bold", 150), fill=th.plus)
    rest = " · ".join(x for x in (f"{t['hebel']:g}x" if isinstance(t.get("hebel"), (int, float)) else "",
                                  f"{t['pnl_usdt']:+.2f} USDT" if t.get("pnl_usdt") is not None else "") if x)
    if rest:
        d.text((120, y + 255), rest, font=font("SemiBold", 44), fill=th.neben)
    try:   # Beweis: der echte Screenshot darunter
        sc = Image.open(t["datei"]).convert("RGB")
        hoehe = H - 170 - (y + 380)
        s = min((W - 160) / sc.width, hoehe / sc.height)
        sc = sc.resize((int(sc.width * s), int(sc.height * s)))
        img.paste(sc, ((W - sc.width) // 2, y + 380))
    except Exception:
        pass
    design.fuss(img, th, FUSS)
    return img


def abspann(c: dict) -> Image.Image:
    from . import design
    from .design import font
    img, th, y = _basis("COPY US ON BITUNIX", c["portfolio"], saat=9)
    d = ImageDraw.Draw(img)
    for i, txt in enumerate(("Open Bitunix → Copy Trading", f"Search: {c['portfolio']}", "Tap Copy, set your amount")):
        d.text((90, y + 70 + i * 80), f"{i + 1}. {txt}", font=font("SemiBold", 48), fill=th.text)
    design.karte(img, th, (70, y + 340, W - 70, y + 580))
    d = ImageDraw.Draw(img)
    d.text((110, y + 370), f"Code: {c['rabatt']}", font=font("SemiBold", 36), fill=th.neben)
    d.text((110, y + 440), c["code"], font=font("Bold", 78), fill=th.akzent)
    d.text((90, y + 640), f"All trades: {c['telegram']}", font=font("SemiBold", 46), fill=th.text)
    d.text((90, y + 740), "Trader with a track record?", font=font("Bold", 50), fill=th.akzent2)
    d.text((90, y + 805), "We're looking for callers. DM us.", font=font("SemiBold", 44), fill=th.text)
    d.text((90, y + 900), "Not available in the US & Canada.", font=font("Medium", 32), fill=th.neben)
    design.fuss(img, th, FUSS)
    return img


def texte(gewinner: list[dict], c: dict) -> dict:
    zeilen = [f"Closed today in our copy portfolio: {len(gewinner)} winning "
              f"{'trade' if len(gewinner) == 1 else 'trades'}."]
    for t in gewinner:
        zeilen.append(f"{t['coin']} {t['richtung']}: plus {abs(t['pnl_pct']):.1f} percent.")
    zeilen.append(f"Copy us on Bitunix: search {c['portfolio']}. Sign up with our code for lower fees. Every trade "
                  "is in our Telegram. Trader with a track record? We're looking for callers.")
    liste = "\n".join(f"✅ ${t['coin']} {t['richtung'].upper()}: {t['pnl_pct']:+.2f}%" for t in gewinner)
    x = (f"Closed today in our copy portfolio 🐋\n{liste}\nCopy: {c['portfolio']} on Bitunix\n"
         f"Lower fees: {c['link']}\n#ad · Not in US/CA · Not financial advice.")
    if len(x) > 280:
        x = (f"Closed today: {len(gewinner)} winning trades 🐋\nCopy: {c['portfolio']} on Bitunix\n"
             f"Lower fees: {c['link']}\n#ad · Not in US/CA · Not financial advice.")
    tg = (f"🐋 <b>Closed today in our copy portfolio</b>\n\n{liste}\n\n"
          f"Copy us on Bitunix: Copy Trading → search <b>{c['portfolio']}</b>\n"
          f"Code <b>{c['code']}</b>: {c['rabatt']}\nSign up: {c['link']}\nAll trades: {c['telegram']}\n\n"
          "Trader with a track record? We're looking for callers – DM us.\n\n"
          "<i>#ad · Bitunix partner · Not available in the US & Canada · Not financial advice.</i>")
    return {"zeilen": zeilen, "x": x, "telegram": tg}


def beitrag(ausgabe: Path, cfg: dict, jetzt: float | None = None) -> Path | None:
    """Ordner mit Bildern, reel.json, Texten und Marker kein_tiktok; None ohne Gewinner-Trades."""
    c = einstellungen(cfg)
    tag = _tag(jetzt)
    gewinner = [t for t in laden(ausgabe, tag) if t["pnl_pct"] > 0]
    if not gewinner:
        return None
    gewinner = sorted(gewinner, key=lambda t: -t["pnl_pct"])[:8]
    ordner = ausgabe / f"{time.strftime('%Y%m%d-%H%M', time.localtime(jetzt or time.time()))}_copytrades"
    ordner.mkdir(parents=True, exist_ok=True)
    tx = texte(gewinner, c)
    bilder = []
    for i, t in enumerate(gewinner, 1):
        p = ordner / f"trade_{i}.png"
        karte(t, i, len(gewinner), c).convert("RGB").save(p)
        bilder.append(p.name)
    abspann(c).convert("RGB").save(ordner / "abspann.png")
    (ordner / "post.png").write_bytes((ordner / bilder[0]).read_bytes())
    szenen = [{"bild": bilder[0], "text": tx["zeilen"][0] + " " + tx["zeilen"][1]}]
    szenen += [{"bild": b, "text": z} for b, z in zip(bilder[1:], tx["zeilen"][2:-1])]
    szenen.append({"bild": "abspann.png", "text": tx["zeilen"][-1]})
    (ordner / "reel.json").write_text(json.dumps({"thema": "nacht", "ruhig": True, "szenen": szenen,
                                                  "schluss_frage": "would you copy these trades?"}))
    (ordner / "post_x.txt").write_text(tx["x"], encoding="utf-8")
    (ordner / "post_telegram.txt").write_text(tx["telegram"], encoding="utf-8")
    (ordner / KEIN_TIKTOK).write_text("Affiliate-Werbung: TikTok verbietet Branded Content fuer Finanzprodukte\n")
    return ordner
