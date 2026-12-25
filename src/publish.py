"""Publishing: write per-day report JSON and rebuild the site index.

docs/data/reports/YYYY-MM-DD.json   one structured report per day (personas only)
docs/data/months/YYYY-MM.json       the same reports again, one file per month
                                    ({date: report}), so Stats and Search ask
                                    for a handful of files, not one per day
docs/data/index.json                date list, month list + per-day result
                                    badges for the archive calendar (a date's
                                    badge is the result of the game PLAYED
                                    that day, which arrives in the NEXT
                                    morning's report)

Everything but the day files is rebuilt from them by rebuild_index(), so any
script that edits a day file and then calls it leaves the three in step.
The daily workflow commits only these paths; tests/test_publish.py checks
that what is written here is what the workflow allows.
"""
import json
import os
import re
from datetime import date, timedelta

from config import DOCS_DATA_DIR, MONTHS_DIR, REPORTS_DIR, SITE_NAME, load_personas


def _write_json(path, obj, compact=False):
    """Same bytes on every machine: UTF-8, LF line ends, a final newline."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return path


def write_report_json(report):
    return _write_json(os.path.join(REPORTS_DIR, f"{report['date']}.json"), report)


_REPORT_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
_MONTH_FILE = re.compile(r"^\d{4}-\d{2}\.json$")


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


def games_played(team):
    """A team entry's finished games from the day before, in the order they
    were played. Nearly always one; a doubleheader has its first game in
    "yesterday_also" and its last in "yesterday"."""
    games = list(team.get("yesterday_also") or [])
    if team.get("yesterday"):
        games.append(team["yesterday"])
    return games


def _write_months(by_month):
    """One file per month, and no file for a month that has no reports left."""
    os.makedirs(MONTHS_DIR, exist_ok=True)
    for month, reports in by_month.items():
        _write_json(os.path.join(MONTHS_DIR, f"{month}.json"), reports, compact=True)
    for fn in os.listdir(MONTHS_DIR):
        if _MONTH_FILE.match(fn) and fn[:-5] not in by_month:
            os.remove(os.path.join(MONTHS_DIR, fn))


def rebuild_index():
    dates = [fn[:-5] for fn in report_files()]

    team_badges = {}
    by_month = {}
    for d in dates:
        path = os.path.join(REPORTS_DIR, f"{d}.json")
        try:
            with open(path, encoding="utf-8") as f:
                rep = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue   # the site asks for this day on its own
        by_month.setdefault(d[:7], {})[d] = rep
        stl = (rep.get("sections") or {}).get("stl_sports") or {}
        for team in stl.get("teams", []):
            # A doubleheader is two results on one day: "L,W", in play order.
            badges = [b for b in map(_badge_from_game, games_played(team)) if b]
            if badges:
                game_day = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
                team_badges.setdefault(team.get("team"), {})[game_day] = ",".join(badges)

    _write_months(by_month)

    index = {
        "site": SITE_NAME,
        "personas": load_personas(),
        "latest": dates[-1] if dates else None,
        "dates": list(reversed(dates)),
        "months": sorted(by_month),
        "team_badges": team_badges,
        # Cardinals-only legacy field for clients still running the old app.js:
        # one result a day (a doubleheader's last game), no overtime column.
        "badges": {k: ("L" if v.split(",")[-1] == "OTL" else v.split(",")[-1])
                   for k, v in team_badges.get("Cardinals", {}).items()},
    }
    _write_json(os.path.join(DOCS_DATA_DIR, "index.json"), index)
    return index
