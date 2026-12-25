"""Weekly Spotlight — one persona per week, Mon-Fri only.

Pick is seeded by the ISO week (stable all week, reproducible for backfill)
and excludes the previous week's persona. state.json stores ONLY the persona
name, so it is safe to commit to a public repo.

The published archive is the record of what the group was told, so it wins:
if any report of the week already names a spotlight, that is the answer, and
last week's published name is the one a new pick avoids. state.json is the
fallback when the archive has nothing to say, and it only ever moves forward
— regenerating a past day (`main.py --date ...`) used to rewind it, and the
next live run then re-picked the current week, sometimes differently.

`pick_for_week` is pure so the backfill can simulate weeks sequentially;
`get_data` wraps it with the archive lookup and state persistence.
"""
import json
import os
import random
from datetime import date, timedelta

from config import REPORTS_DIR, STATE_PATH, load_personas


def _load_state():
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def week_key(d):
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def pick_for_week(wk, previous_persona=None):
    personas = load_personas()
    pool = [p for p in personas if p != previous_persona] or personas
    rng = random.Random(f"{wk}-spotlight")
    return rng.choice(pool)


def published_persona(wk):
    """The spotlight already published for an ISO week ('2026-W51'), or None."""
    year, week = int(wk[:4]), int(wk[6:])
    personas = load_personas()
    for weekday in range(1, 6):  # Mon..Fri
        day = date.fromisocalendar(year, week, weekday)
        path = os.path.join(REPORTS_DIR, f"{day.isoformat()}.json")
        try:
            with open(path, encoding="utf-8") as f:
                spot = (json.load(f).get("sections") or {}).get("spotlight")
        except (OSError, json.JSONDecodeError):
            continue
        if spot and spot.get("persona") in personas:
            return spot["persona"]
    return None


def remember(wk, persona):
    """Record a week's pick in state.json unless it already holds a later
    week. Returns True when the file was written."""
    if _load_state().get("spotlight_week", "") > wk:
        return False
    _save_state({"spotlight_week": wk, "spotlight_persona": persona})
    return True


def get_data(d, state=None, persist=True):
    """Returns {persona, is_new} or None (hidden on weekends).

    `state` lets the backfill inject a simulated week; without it the archive
    is consulted first, then state.json."""
    weekday = d.weekday()  # 0=Mon .. 6=Sun
    if weekday >= 5:
        return None

    simulated = state is not None
    state = _load_state() if state is None else state
    wk = week_key(d)
    state_week = state.get("spotlight_week", "")

    persona = None if simulated else published_persona(wk)
    if not persona and state_week == wk and state.get("spotlight_persona"):
        persona = state["spotlight_persona"]
    if not persona:
        previous = None if simulated else published_persona(week_key(d - timedelta(days=7)))
        if previous is None and state_week < wk:
            previous = state.get("spotlight_persona")
        persona = pick_for_week(wk, previous_persona=previous)

    if state_week < wk or (state_week == wk and state.get("spotlight_persona") != persona):
        state["spotlight_week"] = wk
        state["spotlight_persona"] = persona
        if persist:
            _save_state(state)

    return {"persona": persona, "is_new": weekday == 0}


def format_text(data, name_map=None):
    if not data:
        return None
    name = (name_map or {}).get(data["persona"], data["persona"])
    if data["is_new"]:
        return f"⭐ SPOTLIGHT\nThis week's spotlight: {name}"
    return f"⭐ SPOTLIGHT\nThis week: {name}"
