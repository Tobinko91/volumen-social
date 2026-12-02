"""S32 „Pattern School“ (Wunsch Tobias 02.12.2026): taegliche Videoreihe, je Folge eine Chartformation.

Ablauf (ca. 25 s, 9:16, Stimme + Wort-Untertitel):
  1. Haken: Schema der Formation mit Pfeil hoch UND runter – „UP or DOWN?“
  2. So erkennt man sie: Beschriftungen erscheinen nacheinander
  3. Lehrbuch: nur noch der Pfeil in Lehrbuch-Richtung, ein Satz warum
  4. Unser Unterschied: echte Trefferquote aus dem Jahres-Test des Bots neben dem Zufall (nur wenn die Bot-Daten sie
     enthalten; sonst „a pattern is a probability, never a promise“)
  5. Vorschau auf morgen + einheitlicher Schluss „Follow us for more. Like and comment: …“

Inhalte: inhalte/musterschule.yaml (30 Folgen). Statistik: /opt/volumen-bot/web/muster_des_tages.json →
`statistik_alle[BOT_KEY]` (Wunsch an den Bot), sonst `statistik` des Tagesmusters oder aus `lehrbuch_falsch[]`.
Regeln: Schema immer als „Schema“ beschriftet, Zahlen nur aus Bot-Daten, keine Kauf-/Verkaufsaufforderung.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

W, H = 1080, 1920
BOX = (110, 540, 990, 1120)          # Zeichenflaeche des Schemas (links, oben, rechts, unten)
INHALT = Path(__file__).resolve().parent.parent / "inhalte" / "musterschule.yaml"


# ---------------------------------------------------------------- Daten

def reihe(pfad: Path = INHALT) -> list[dict]:
    return yaml.safe_load(pfad.read_text(encoding="utf-8"))["folgen"]


def naechste(folgen: list[dict], erledigt: list[str]) -> tuple[int, dict] | None:
    """(Tag 1..N, Folge) der ersten noch nicht gezeigten Formation; None = Reihe fertig."""
    for i, f in enumerate(folgen):
        if f["key"] not in erledigt:
            return i + 1, f
    return None


def statistik(web_dir: str | Path, bot_key: str | None) -> dict | None:
    """Jahres-Test des Bots fuer diese Formation (n, treffer_pct, zufall_pct, vorsprung_pp) oder None."""
    if not bot_key:
        return None
    try:
        d = json.loads((Path(web_dir) / "muster_des_tages.json").read_text(encoding="utf-8"))
    except Exception:
        return None
    k = bot_key.upper()
    kandidaten = [(d.get("statistik_alle") or {}).get(k), (d.get("statistik_alle") or {}).get(k.lower())]
    if str(d.get("muster", "")).upper() == k:
        kandidaten.append(d.get("statistik"))
    kandidaten += [e.get("statistik") for e in d.get("lehrbuch_falsch") or [] if str(e.get("muster", "")).upper() == k]
    for s in kandidaten:
        if s and s.get("n") and s.get("treffer_pct") is not None and s.get("zufall_pct") is not None:
            return s
    return None


# ---------------------------------------------------------------- Texte

def urteil(s: dict) -> str:
    vor = float(s.get("vorsprung_pp", float(s["treffer_pct"]) - float(s["zufall_pct"])))
    if vor >= 2:
        return "A small, but real edge."
    if vor <= -2:
        return "Worse than random. The textbook is wrong here."
    return "No real edge on small caps."


def texte(f: dict, tag: int, gesamt: int, s: dict | None, morgen: dict | None) -> dict:
    name, r = f["name"], f["richtung"]
    zeilen = [f"The {name}. Up or down after this pattern?",
              f["erkennen"],
              f"The textbook says: {f['lehrbuch']} {f['warum']}"]
    if s:
        t, z = float(s["treffer_pct"]), float(s["zufall_pct"])
        geht = "fell" if r == "down" else "rose"
        zeilen.append(f"We tested {int(s['n']):,} cases on small caps: price {geht} {t:.1f}% of the time. "
                      f"With no pattern: {z:.1f}%. {urteil(s)}")
    else:
        zeilen.append("But remember: a pattern is a probability, never a promise.")
    frage = f"did you know the {name}?"
    vorschau = f"Tomorrow: the {morgen['name']}. " if morgen else "That was the last one of the series. "
    from .reel import schluss_text
    zeilen.append(vorschau + schluss_text({"schluss_frage": frage}))

    pfeil = {"up": "📈", "down": "📉"}.get(r, "↕️")
    x = (f"Pattern School · Day {tag}/{gesamt}: {name} {pfeil}\n{f['erkennen']}\nTextbook: {f['lehrbuch']}\n")
    if s:
        x += (f"Our test, {int(s['n']):,} cases: {float(s['treffer_pct']):.1f}% vs {float(s['zufall_pct']):.1f}% "
              f"without a pattern.\n")
    x += (f"Tomorrow: {morgen['name']}\n" if morgen else "") + "Not financial advice."
    if len(x) > 280:   # X-Grenze: Erkennungssatz zuerst opfern
        x = x.replace(f"{f['erkennen']}\n", "")
    return {"zeilen": zeilen, "x": x[:280], "frage": frage}


# ---------------------------------------------------------------- Zeichnen

def _xy(p) -> tuple[float, float]:
    x0, y0, x1, y1 = BOX
    return x0 + (x1 - x0) * float(p[0]) / 100, y1 - (y1 - y0) * float(p[1]) / 100


def _kerzen_x(n: int) -> list[float]:
    return [6 + i * (64 / max(1, n - 1)) for i in range(n)]


def _pfeil(d: ImageDraw.ImageDraw, a, b, farbe, breite=12):
    import math
    (ax, ay), (bx, by) = _xy(a), _xy(b)
    d.line([(ax, ay), (bx, by)], fill=farbe, width=breite)
    w = math.atan2(by - ay, bx - ax)
    s = 46
    spitze = [(bx + math.cos(w) * 10, by + math.sin(w) * 10),
              (bx - math.cos(w - 0.45) * s, by - math.sin(w - 0.45) * s),
              (bx - math.cos(w + 0.45) * s, by - math.sin(w + 0.45) * s)]
    d.polygon(spitze, fill=farbe)


def _gestrichelt(d, a, b, farbe, breite=4, stueck=22):
    (ax, ay), (bx, by) = _xy(a), _xy(b)
    lang = max(1.0, ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
    n = int(lang // stueck)
    for i in range(0, n, 2):
        t0, t1 = i / n, min(1.0, (i + 1) / n)
        d.line([(ax + (bx - ax) * t0, ay + (by - ay) * t0), (ax + (bx - ax) * t1, ay + (by - ay) * t1)],
               fill=farbe, width=breite)


def _endpunkt(f: dict) -> list[float]:
    if f.get("linie"):
        return f["linie"][-1]
    xs = _kerzen_x(len(f["kerzen"]))
    return [xs[-1], f["kerzen"][-1][3]]


def bild(f: dict, titel: str, unter: str, marken_n: int | None = None, pfeile: str = "beide",
         karte_zeilen: list | None = None, kopf: str = "") -> Image.Image:
    """pfeile: 'beide' (Haken), 'lehrbuch' (nur Lehrbuch-Richtung) oder ''; marken_n: wie viele Beschriftungen."""
    from . import design
    from .design import font, rgb
    th = design.THEMEN["nacht"]
    img = design.hintergrund(th, W, H, saat=sum(map(ord, f["key"])) % 4)
    design.marke(img, th, 70, 70, 64)
    d = ImageDraw.Draw(img)
    if kopf:
        design.etikett(d, th, 70, 190, kopf, farbe=th.akzent)
    ft = font("Bold", 84 if len(titel) <= 18 else 66)
    d.text(((W - d.textlength(titel, font=ft)) / 2, 300), titel, font=ft, fill=th.text)
    if unter:
        fu = font("SemiBold", 42)
        d.text(((W - d.textlength(unter, font=fu)) / 2, 420), unter, font=fu, fill=th.neben)

    linie_f, plus, minus = rgb(th.linie), rgb(th.plus), rgb(th.minus)
    fl = font("SemiBold", 34)
    for h_ in f.get("hilf") or []:
        a, b, txt = h_[0], h_[1], h_[2]
        _gestrichelt(d, a, b, rgb(th.akzent2))
        if txt:   # Beschriftung am linken Anfang, darueber (o) oder darunter (u, Standard)
            ax, ay = _xy(a)
            d.text((ax, ay - 46 if len(h_) > 3 and h_[3] == "o" else ay + 10), txt, font=fl, fill=th.akzent2)
    if f.get("linie"):
        d.line([_xy(p) for p in f["linie"]], fill=rgb(th.text), width=10, joint="curve")
    else:
        ks = f["kerzen"]
        xs = _kerzen_x(len(ks))
        breite = (BOX[2] - BOX[0]) * 0.055
        mark = int(f.get("markiert", 1))
        for i, (x, (o, h, l, c)) in enumerate(zip(xs, ks)):
            farbe = plus if c >= o else minus
            px, _ = _xy([x, 0])
            d.line([(px, _xy([x, h])[1]), (px, _xy([x, l])[1])], fill=farbe, width=8)
            oben, unten = _xy([x, max(o, c)])[1], _xy([x, min(o, c)])[1]
            d.rectangle([px - breite / 2, oben, px + breite / 2, max(unten, oben + 6)], fill=farbe)
        if mark:
            x_a, x_b = xs[-mark], xs[-1]
            lo = min(k[2] for k in ks[-mark:]) - 4
            hi = max(k[1] for k in ks[-mark:]) + 4
            (ax, ay), (bx, by) = _xy([x_a, hi]), _xy([x_b, lo])
            d.rounded_rectangle([ax - breite, ay, bx + breite, by], radius=18, outline=rgb(th.akzent2), width=6)

    ende = _endpunkt(f)
    if pfeile == "beide":
        hoch = f.get("pfeil_hoch") or [ende[0] + 22, min(97, ende[1] + 30)]
        runter = f.get("pfeil_runter") or [ende[0] + 22, max(3, ende[1] - 30)]
        _pfeil(d, ende, hoch, plus)
        _pfeil(d, ende, runter, minus)
    elif pfeile == "lehrbuch":
        if f["richtung"] == "beide":
            _pfeil(d, ende, f["pfeil_hoch"], plus)
            _pfeil(d, ende, f["pfeil_runter"], minus)
        else:
            _pfeil(d, ende, f["pfeil"], plus if f["richtung"] == "up" else minus)

    fm = font("Bold", 38)
    for m in (f.get("marken") or [])[: (len(f.get("marken") or []) if marken_n is None else marken_n)]:
        x, y, txt = m[0], m[1], m[2]
        if not f.get("linie"):              # Kerzen: Beschriftung an der Formation
            x = _kerzen_x(len(f["kerzen"]))[-1]
        px, py = _xy([x, y])
        unten = len(m) > 3 and m[3] == "u"
        tw = d.textlength(txt, font=fm)
        tx = min(max(BOX[0] - 40, px - tw / 2), W - 60 - tw)
        d.text((tx, py + 22 if unten else py - 66), txt, font=fm, fill=th.akzent)

    fs = font("Medium", 30)
    d.text((BOX[0], BOX[3] + 40), "Schema", font=fs, fill=th.neben)

    if karte_zeilen:
        design.karte(img, th, (70, 1210, W - 70, 1210 + 80 + 78 * len(karte_zeilen)))
        d = ImageDraw.Draw(img)
        y = 1245
        for txt, farbe, gr in karte_zeilen:
            fz = font("Bold", gr)
            d.text(((W - d.textlength(txt, font=fz)) / 2, y), txt, font=fz, fill=farbe)
            y += 78
    design.fuss(img, th, "Not financial advice.")
    return img


def szenen(f: dict, tag: int, gesamt: int, s: dict | None, morgen: dict | None, ordner: Path,
           cfg: dict) -> tuple[list, dict]:
    from . import design
    from .reel import schluss_szene
    th = design.THEMEN["nacht"]
    ordner.mkdir(parents=True, exist_ok=True)
    tx = texte(f, tag, gesamt, s, morgen)
    kopf = f"PATTERN SCHOOL · DAY {tag}/{gesamt}"
    name, r = f["name"], f["richtung"]

    def sp(img, n):
        p = ordner / f"{n}.png"
        img.convert("RGB").save(p)
        return p

    n_m = len(f.get("marken") or [])
    richtung_txt = {"up": "Textbook: UP", "down": "Textbook: DOWN"}.get(r, "Textbook: trend decides")
    farbe = {"up": th.plus, "down": th.minus}.get(r, th.akzent)
    folgen = [
        [(sp(bild(f, name, "UP or DOWN?", marken_n=0, kopf=kopf), "haken"), 1.0)],
        [(sp(bild(f, name, "How to spot it", marken_n=k, pfeile="", kopf=kopf), f"erkennen_{k}"), 0.9)
         for k in range(0, n_m + 1)] if n_m else
        [(sp(bild(f, name, "How to spot it", pfeile="", kopf=kopf), "erkennen"), 1.0)],
        [(sp(bild(f, richtung_txt, name, pfeile="lehrbuch", kopf=kopf), "lehrbuch"), 1.0)],
    ]
    if s:
        t, z = float(s["treffer_pct"]), float(s["zufall_pct"])
        vor = float(s.get("vorsprung_pp", t - z))
        geht = "fell" if r == "down" else "rose"
        folgen.append([(sp(bild(f, "Our real data", f"{int(s['n']):,} cases · small caps · 1 year", pfeile="lehrbuch",
                                kopf=kopf, karte_zeilen=[
                                    (f"Price {geht} after it: {t:.1f}%", th.text, 54),
                                    (f"Without any pattern: {z:.1f}%", th.akzent2, 50),
                                    (f"{vor:+.1f} pts".replace("-", "−"),
                                     th.akzent if vor >= 2 else (th.minus if vor <= -2 else th.neben), 64)]),
                           "daten"), 1.0)])
    else:
        folgen.append([(sp(bild(f, "Probability", "never a promise", pfeile="lehrbuch", kopf=kopf, karte_zeilen=[
            (richtung_txt, farbe, 60), ("No pattern works every time.", th.text, 44)]), "vorsicht"), 1.0)])
    morgen_bild = (sp(bild(morgen, "Tomorrow", morgen["name"], marken_n=0, pfeile="beide", kopf=kopf), "morgen")
                   if morgen else None)
    schluss = schluss_szene(ordner, {"schluss_frage": tx["frage"]}, cfg)
    folgen.append(([(morgen_bild, 2.0)] if morgen_bild else []) + [(schluss, 1.0)])
    return folgen, tx


def video(folgen: list, tx: dict, ordner: Path, cfg: dict, geheim: dict, sprechen=None, schneiden=None):
    from . import stimme
    from . import video as _video
    sprechen = sprechen or stimme.sprechen
    schneiden = schneiden or _video.bauen
    toene, dauern, quelle = sprechen(tx["zeilen"], ordner / "ton", cfg, stimme.schluessel(cfg, geheim))
    dauern = [max(du, sum(sek for _, sek in f) + 0.2) for du, f in zip(dauern, folgen)]
    schneiden(folgen, toene, dauern, ordner / "video.mp4", cfg, texte=tx["zeilen"], untertitel_y=1590)
    return ordner / "video.mp4", quelle
