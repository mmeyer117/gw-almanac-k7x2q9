"""Backfill historical reports with REAL data (no synthesis).

    python scripts/backfill.py 2026-05-12 2026-06-10
    python scripts/backfill.py 2026-05-12 2026-06-10 --overwrite

Per date:
- Word        -> Merriam-Webster per-date archive page
- Quote       -> Wikiquote per-date QOTD subpage (MediaWiki API)
- History     -> Wikipedia OnThisDay (month/day)
- STL sports  -> ESPN schedules fetched ONCE and reused for every date
- Market      -> Wayback Machine snapshot of the WSJ Markets feed for that
                 exact day (or the day before); omitted when no capture exists
- Fact/Song   -> deterministic from local data (seeded by date)
- Spotlight   -> a week that already has a published spotlight keeps it;
                 other weeks are picked in order, each avoiding the week before

Days that already have a report are SKIPPED unless --overwrite is given: a
report published on its own morning holds that morning's live market
headline, which an archived snapshot can only approximate or lose.

state.json is only moved forward, never back to an older week.
"""
import argparse
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import report as report_mod
from config import REPORTS_DIR
from publish import rebuild_index, write_report_json
from sections import spotlight, stl_sports
from sections.spotlight import pick_for_week, published_persona, week_key


def daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Backfill reports for a date range")
    parser.add_argument("start", nargs="?", help="YYYY-MM-DD (default: 29 days ago)")
    parser.add_argument("end", nargs="?", help="YYYY-MM-DD (default: today)")
    parser.add_argument("--overwrite", action="store_true",
                        help="regenerate days that already have a report")
    args = parser.parse_args()

    both = args.start and args.end
    start = date.fromisoformat(args.start) if both else date.today() - timedelta(days=29)
    end = date.fromisoformat(args.end) if both else date.today()

    def exists(d):
        return os.path.exists(os.path.join(REPORTS_DIR, f"{d.isoformat()}.json"))

    todo = [d for d in daterange(start, end) if args.overwrite or not exists(d)]
    skipped = (end - start).days + 1 - len(todo)
    print(f"Backfilling {start} .. {end}: {len(todo)} day(s) to write"
          + (f", {skipped} already published (use --overwrite to redo them)" if skipped else ""))
    if not todo:
        return

    print("Prefetching ESPN schedules (one set of calls for the whole window)...")
    espn_events = {}
    for team in stl_sports.TEAMS:
        try:
            scan = [start + timedelta(days=i - 1)
                    for i in range((end - start).days + stl_sports.NEXT_GAME_WINDOW_DAYS + 2)]
            espn_events[team] = stl_sports.fetch_team_events(
                team, seasons=range(start.year, end.year + 2), scoreboard_dates=scan)
            print(f"  {team}: {len(espn_events[team])} events")
        except Exception as e:
            print(f"  {team}: FAILED ({e})")
            espn_events[team] = []

    # Spotlight, week by week in order. What was already published stands;
    # a new pick avoids the week before it.
    week_picks = {}
    prev = published_persona(week_key(start - timedelta(days=7)))
    for d in daterange(start, end):
        wk = week_key(d)
        if wk not in week_picks:
            week_picks[wk] = published_persona(wk) or pick_for_week(wk, previous_persona=prev)
            prev = week_picks[wk]

    summary = []
    for d in todo:
        wk = week_key(d)
        state = {"spotlight_week": wk, "spotlight_persona": week_picks[wk]}
        rep = report_mod.build(d, live=False, espn_events=espn_events,
                               state=state, persist_state=False)
        write_report_json(rep)

        present = [k for k, v in rep["sections"].items() if v]
        missing = [k for k, v in rep["sections"].items() if not v]
        summary.append((d.isoformat(), present, missing))
        print(f"{d}  ok: {len(present)}/8  missing: {', '.join(missing) or '-'}")
        time.sleep(0.6)  # be polite to MW / Wikiquote / Wayback

    index = rebuild_index()
    print(f"\nindex.json: {len(index['dates'])} dates, latest {index['latest']}, "
          f"{len(index['badges'])} badge days")

    last_wk = week_key(end)
    if spotlight.remember(last_wk, week_picks[last_wk]):
        print(f"state.json -> {last_wk}: {week_picks[last_wk]}")
    else:
        print("state.json left alone (it already holds a later week)")

    gaps = [(d, m) for d, _, m in summary if m]
    if gaps:
        print("\nDays with omitted sections (expected for weekends/snapshot gaps):")
        for d, m in gaps:
            print(f"  {d}: {', '.join(m)}")


if __name__ == "__main__":
    main()
