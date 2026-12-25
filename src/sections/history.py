"""This Day in History — Wikipedia 'On This Day' API.

Editorial filters:
- Skip-list of overused events (per project spec).
- Prefer events at least 30 years old.
- Prefer non-tragedy events when alternatives exist (a morning group-chat
  digest shouldn't default to mass-casualty news; tragedies still appear
  when they're all that's available for a date).
- Pick is seeded by the date so same-day re-runs are stable.
"""
import random
import re

import net
from sanitize import acceptable

ENDPOINT = "https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/events/{month}/{day}"

SKIP_KEYWORDS = [
    "John F. Kennedy",
    "Pearl Harbor",
    "moon landing",
    "Berlin Wall",
    "9/11",
    "September 11, 2001",
    "World Trade Center",
    "Titanic",
    "Hiroshima",
    "Nagasaki",
]

# Word stems carry their endings explicitly: a bare stem between two \b
# anchors ("assassinat") can never match a real word.
TRAGEDY_PATTERN = re.compile(
    r"\b(kill(?:s|ed|ing|er|ers)?|massacres?|massacred|mass shooting|shootings?|"
    r"bombings?|bombed|terrorists?|terrorism|assassinat(?:e|es|ed|ion|ions)|"
    r"execut(?:ed|es|ion|ions)|murder(?:s|ed|er|ers)?|crash(?:es|ed)?|"
    r"dead|deaths?|die[sd]?|dying|perish(?:es|ed)?|genocide|torpedo(?:ed|es)?|"
    r"sank|sunk|drown(?:s|ed|ing)?|casualt(?:y|ies)|fatalit(?:y|ies))\b",
    re.IGNORECASE,
)

# The page behind this feed can be edited by anyone.
MAX_EVENT_CHARS = 500


def _usable(ev):
    return isinstance(ev.get("year"), int) and acceptable(ev.get("text"), MAX_EVENT_CHARS)


def year_label(year):
    """1904 -> '1904'; -44 -> '44 BC'. Mirrored by yearLabel() in docs/js/share.js."""
    if isinstance(year, int) and year < 0:
        return f"{-year} BC"
    return str(year)


def get_data(d):
    """Returns {year, text} or None."""
    url = ENDPOINT.format(month=d.month, day=d.day)
    try:
        events = [ev for ev in net.get_json(url).get("events", []) if _usable(ev)]
        if not events:
            return None

        filtered = [
            ev for ev in events
            if not any(skip.lower() in ev.get("text", "").lower() for skip in SKIP_KEYWORDS)
        ] or events

        older = [ev for ev in filtered if (d.year - ev.get("year", d.year)) >= 30]
        pool = older or filtered

        upbeat = [ev for ev in pool if not TRAGEDY_PATTERN.search(ev.get("text", ""))]
        pool = upbeat or pool

        rng = random.Random(f"{d.isoformat()}-history")
        chosen = rng.choice(pool)
        return {"year": chosen.get("year"), "text": chosen.get("text")}
    except Exception:
        return None


def format_text(data):
    if not data:
        return None
    return f"📜 THIS DAY IN HISTORY\nOn this day in {year_label(data['year'])}, {data['text']}"
