"""Jede Minute (deploy/plan.cron): Upbit-Listing-Alarm an Tobias im Redaktions-Bot (Wunsch 29.12.2026)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import yaml

HIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HIER))
from social import telegram, upbit  # noqa: E402

BASIS = Path(os.environ.get("SOCIAL_GEHEIM", "/opt/volumen-social"))
AUSGABE = Path(os.environ.get("SOCIAL_AUSGABE", BASIS / "ausgabe"))


def main() -> int:
    cfg = yaml.safe_load((HIER / "config.yaml").read_text(encoding="utf-8"))
    if not (cfg.get("upbit_listing") or {}).get("aktiv", True):
        return 0
    g = yaml.safe_load((BASIS / "secrets.yaml").read_text()) or {}
    sp = AUSGABE / "upbit_stand.json"
    stand = json.loads(sp.read_text()) if sp.exists() else {}
    nachrichten = upbit.pruefen(stand)
    sp.write_text(json.dumps(stand))
    for n in nachrichten:
        print(n.splitlines()[0])
        telegram.text_senden(g, n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
