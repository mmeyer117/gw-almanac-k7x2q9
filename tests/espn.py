"""Builds ESPN-shaped game records for the sports tests.

ESPN sends the same game in two shapes, and the parser has to read both:

  schedule    (teams/<id>/schedule)  score is {"value": 5.0, "displayValue": "5"},
              the season stage is ev["seasonType"]["type"]
  scoreboard  (<league>/scoreboard)  score is "5", the season stage is
              ev["season"]["type"]

In both, the game's state is at competitions[0].status, and a finished game
flags its winner on each competitor.
"""

STL = {"id": "24", "shortDisplayName": "Cardinals", "displayName": "St. Louis Cardinals"}
CUBS = {"id": "16", "shortDisplayName": "Cubs", "displayName": "Chicago Cubs"}
REDS = {"id": "17", "shortDisplayName": "Reds", "displayName": "Cincinnati Reds"}

_STATES = {
    # name, description, completed
    "final": ("STATUS_FINAL", "Final", True),
    "full_time": ("STATUS_FULL_TIME", "Full Time", True),
    "scheduled": ("STATUS_SCHEDULED", "Scheduled", False),
    "in_progress": ("STATUS_IN_PROGRESS", "In Progress", False),
    "postponed": ("STATUS_POSTPONED", "Postponed", False),
    "canceled": ("STATUS_CANCELED", "Canceled", False),
}


def game(event_id, when, home, away, score=None, winner=None, state="final",
         detail=None, shape="schedule", stage=2, time_valid=True, venue="Sample Park"):
    """One game. `when` is ESPN's UTC stamp ('2026-06-10T00:15Z'), `score` is
    (home, away), `winner` is 'home', 'away' or None (level, or not played)."""
    name, description, completed = _STATES[state]
    detail = detail or description
    status = {"type": {"name": name, "state": "post" if completed else "pre",
                       "completed": completed, "description": description,
                       "detail": detail, "shortDetail": detail}}

    def competitor(team, side, points):
        c = {"id": team["id"], "homeAway": side, "team": dict(team)}
        if completed:
            c["winner"] = winner == side
        if points is not None:
            c["score"] = ({"value": float(points), "displayValue": str(points)}
                          if shape == "schedule" else str(points))
        return c

    home_pts, away_pts = score if score else (None, None)
    competition = {
        "id": event_id, "date": when, "timeValid": time_valid,
        "venue": {"fullName": venue},
        "competitors": [competitor(home, "home", home_pts), competitor(away, "away", away_pts)],
        "status": status,
    }
    ev = {"id": event_id, "date": when, "competitions": [competition]}
    if shape == "schedule":
        ev["timeValid"] = time_valid
        ev["seasonType"] = {"id": str(stage), "type": stage,
                            "name": {1: "Preseason", 2: "Regular Season", 3: "Postseason"}[stage]}
        ev["season"] = {"year": 2026, "displayName": "2026"}
    else:
        ev["season"] = {"year": 2026, "type": stage,
                        "slug": {1: "preseason", 2: "regular-season", 3: "post-season"}[stage]}
        ev["status"] = status
    return ev
