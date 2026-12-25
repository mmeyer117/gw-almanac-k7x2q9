"""Publishing: write per-day report JSON and rebuild the site index.

docs/data/reports/YYYY-MM-DD.json   one structured report per day (personas only)
docs/data/index.json                date list + per-day badges for the archive
                                    calendar (a date's badge is the Cardinals
                                    result of the game PLAYED that day, which
                                    arrives in the NEXT morning's report)
"""
import json
import os
import re
from datetime import date, timedelta

from config import DOCS_DATA_DIR, REPORTS_DIR, SITE_NAME, load_personas


def write_report_json(report):
    os.makedirs(REPORTS_DIR, exist_ok=True)
    path = os.path.join(REPORTS_DIR, f"{report['date']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return path


_REPORT_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def report_files():
    """Sorted report filenames (YYYY-MM-DD.json). Anything else that ends up
    in the folder is ignored, here and by every script."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    return sorted(fn for fn in os.listdir(REPORTS_DIR) if _REPORT_FILE.match(fn))


def _badge_from_game(game):
    if not game:
        return None
    if game.get("draw"):
        return "D"
    if game.get("won") is True:
        return "W"
    if game.get("won") is False:
        # Only hockey has an overtime-loss column; a loss on penalties is a loss.
        return "OTL" if game.get("overtime") in ("OT", "SO") else "L"
    return None


def rebuild_index():
    dates = [fn[:-5] for fn in report_files()]

    team_badges = {}
    for d in dates:
        path = os.path.join(REPORTS_DIR, f"{d}.json")
        try:
            with open(path, encoding="utf-8") as f:
                rep = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        stl = (rep.get("sections") or {}).get("stl_sports") or {}
        for team in stl.get("teams", []):
            badge = _badge_from_game(team.get("yesterday"))
            if badge:
                game_day = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
                team_badges.setdefault(team.get("team"), {})[game_day] = badge

    index = {
        "site": SITE_NAME,
        "personas": load_personas(),
        "latest": dates[-1] if dates else None,
        "dates": list(reversed(dates)),
        "team_badges": team_badges,
        # Cardinals-only legacy field for clients still running the old app.js
        "badges": {k: ("L" if v == "OTL" else v)
                   for k, v in team_badges.get("Cardinals", {}).items()},
    }
    path = os.path.join(DOCS_DATA_DIR, "index.json")
    os.makedirs(DOCS_DATA_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return index
