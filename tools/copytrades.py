"""S33 (Wunsch Tobias 03.12.2026): taeglich 17:30 Reel „Closed today“ aus den Copy-Trade-Screenshots des Tages.

Screenshots schickt Tobias an den Redaktions-Bot (tools/freigabe.py liest sie aus). Nur Gewinner-Trades, immer als
Vorschlag mit Freigabe (Werbung, nie automatisch), nie auf TikTok. --immer: auch wenn heute schon gebaut (/copy jetzt).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import yaml

HIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HIER))
from social import copytrades, reel, telegram  # noqa: E402

BASIS = Path(os.environ.get("SOCIAL_GEHEIM", "/opt/volumen-social"))
AUSGABE = Path(os.environ.get("SOCIAL_AUSGABE", BASIS / "ausgabe"))


def main() -> int:
    cfg = yaml.safe_load((HIER / "config.yaml").read_text(encoding="utf-8"))
    if not (cfg.get("copytrades") or {}).get("aktiv", True):
        return 0
    g = yaml.safe_load((BASIS / "secrets.yaml").read_text()) or {}
    sp = AUSGABE / "copytrades_stand.json"
    stand = json.loads(sp.read_text()) if sp.exists() else {}
    heute = time.strftime("%Y-%m-%d")
    if stand.get("datum") == heute and "--immer" not in sys.argv:
        print("Copy-Trades: heute schon gebaut")
        return 0
    ordner = copytrades.beitrag(AUSGABE, cfg)
    if not ordner:
        print("Copy-Trades: heute keine Gewinner-Trades")
        if "--immer" in sys.argv and "--senden" in sys.argv:
            telegram.text_senden(g, "🐋 Heute noch keine Gewinner-Trades. Schick mir Screenshots aus Bitunix.")
        return 0
    sp.write_text(json.dumps({"datum": heute}))
    try:
        ton = reel.bauen(ordner, cfg, g)
    except Exception as e:
        ton = f"Reel nicht gebaut ({str(e)[:150]}), nur Bild"
    print("Copy-Trades:", ordner.name, ton)
    if "--senden" in sys.argv:
        telegram.vorschlag_senden(g, ordner, "🐋 Copy Trading „Closed today“ (nur Gewinner, #ad). Nicht für TikTok, "
                                             f"der Knopf ist dafür gesperrt.\n🎙 Ton: {ton}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
