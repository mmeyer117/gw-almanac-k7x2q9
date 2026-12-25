"""St. Louis sports: reading ESPN's game records, and what the report says."""
import unittest
from datetime import date, datetime
from unittest import mock

import support  # noqa: F401  (puts src/ on the path)
from espn import CUBS, REDS, STL, game

from datefmt import CT
from sections import stl_sports as s

REPORT_DAY = date(2026, 6, 10)       # a Wednesday; "yesterday" is June 9
# 7:15 PM CT on June 9 is 00:15 UTC on June 10
LAST_NIGHT = "2026-06-10T00:15Z"
TONIGHT = "2026-06-11T00:15Z"


def parse(ev):
    return s._parse_event(ev, STL["id"])


def at_dawn(day=REPORT_DAY):
    """Pretend the report is being built at 6 AM on `day`."""
    return mock.patch.object(s, "now_ct", return_value=datetime(day.year, day.month, day.day, 6, tzinfo=CT))


class ParseEvent(unittest.TestCase):
    def test_home_win_in_schedule_shape(self):
        p = parse(game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home"))
        self.assertTrue(p["completed"])
        self.assertTrue(p["is_home"])
        self.assertEqual((p["team_score"], p["opp_score"]), ("5", "3"))
        self.assertIs(p["won"], True)
        self.assertFalse(p["draw"])
        self.assertIsNone(p["overtime"])
        self.assertEqual(p["opponent"], "Cubs")
        self.assertEqual(p["venue"], "Sample Park")

    def test_road_loss_in_scoreboard_shape(self):
        p = parse(game("2", LAST_NIGHT, CUBS, STL, score=(4, 2), winner="home", shape="scoreboard"))
        self.assertFalse(p["is_home"])
        self.assertEqual((p["team_score"], p["opp_score"]), ("2", "4"))
        self.assertIs(p["won"], False)

    def test_both_shapes_of_one_game_parse_the_same(self):
        a = parse(game("3", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home"))
        b = parse(game("3", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home", shape="scoreboard"))
        self.assertEqual(a, b)

    def test_overtime_and_shootout_losses_are_marked(self):
        ot = parse(game("4", LAST_NIGHT, STL, CUBS, score=(2, 3), winner="away", detail="Final/OT"))
        so = parse(game("5", LAST_NIGHT, STL, CUBS, score=(2, 3), winner="away", detail="Final/SO"))
        self.assertEqual((ot["won"], ot["overtime"]), (False, "OT"))
        self.assertEqual((so["won"], so["overtime"]), (False, "SO"))

    def test_level_with_no_winner_is_a_draw(self):
        p = parse(game("6", LAST_NIGHT, STL, CUBS, score=(1, 1), winner=None, state="full_time", detail="FT"))
        self.assertTrue(p["draw"])
        self.assertIs(p["won"], False)

    def test_level_with_a_flagged_winner_was_decided_on_penalties(self):
        p = parse(game("7", LAST_NIGHT, STL, CUBS, score=(1, 1), winner="home", state="full_time", detail="FT"))
        self.assertFalse(p["draw"])
        self.assertIs(p["won"], True)
        self.assertEqual(p["overtime"], "PK")

    def test_a_game_not_yet_played_has_no_result(self):
        p = parse(game("8", TONIGHT, STL, CUBS, state="scheduled"))
        self.assertFalse(p["completed"])
        self.assertIsNone(p["won"])
        self.assertIsNone(p["team_score"])

    def test_postponed_and_canceled_games_are_dropped(self):
        self.assertIsNone(parse(game("9", TONIGHT, STL, CUBS, state="postponed")))
        self.assertIsNone(parse(game("10", TONIGHT, STL, CUBS, state="canceled")))

    def test_preseason_is_dropped_in_both_shapes(self):
        self.assertIsNone(parse(game("11", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home", stage=1)))
        self.assertIsNone(parse(game("12", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home",
                                     stage=1, shape="scoreboard")))

    def test_postseason_is_kept(self):
        self.assertIsNotNone(parse(game("13", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home",
                                        stage=3, shape="scoreboard")))

    def test_a_placeholder_time_is_flagged(self):
        self.assertTrue(parse(game("14", TONIGHT, STL, CUBS, state="scheduled", time_valid=False))["time_tbd"])
        self.assertTrue(parse(game("15", TONIGHT, STL, CUBS, state="scheduled", detail="TBD"))["time_tbd"])
        self.assertFalse(parse(game("16", TONIGHT, STL, CUBS, state="scheduled"))["time_tbd"])

    def test_broken_records_are_dropped_not_fatal(self):
        self.assertIsNone(parse({"id": "x", "date": "not a date", "competitions": [{}]}))
        self.assertIsNone(parse({"id": "y", "date": LAST_NIGHT, "competitions": [{"competitors": []}]}))
        self.assertIsNone(parse({"id": "z", "date": LAST_NIGHT}))


class TeamData(unittest.TestCase):
    def team(self, events, day=REPORT_DAY):
        with at_dawn(day):
            return s._team_data("Cardinals", day, events)

    def test_yesterdays_result_and_tonights_game(self):
        t = self.team([
            game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home"),
            game("2", TONIGHT, STL, CUBS, state="scheduled"),
        ])
        self.assertEqual(t["team"], "Cardinals")
        self.assertEqual((t["yesterday"]["team_score"], t["yesterday"]["opp_score"]), ("5", "3"))
        self.assertIs(t["yesterday"]["won"], True)
        self.assertEqual(t["next"]["label"], "Today 7:15 PM CT")
        self.assertNotIn("yesterday_also", t)   # only there for a doubleheader

    def test_a_doubleheader_reports_both_games_in_order(self):
        t = self.team([
            # given out of order on purpose
            game("2", "2026-06-10T00:15Z", STL, CUBS, score=(5, 3), winner="home"),   # 7:15 PM
            game("1", "2026-06-09T18:15Z", STL, CUBS, score=(2, 4), winner="away"),   # 1:15 PM
        ])
        self.assertEqual(len(t["yesterday_also"]), 1)
        self.assertIs(t["yesterday_also"][0]["won"], False)     # the afternoon loss
        self.assertIs(t["yesterday"]["won"], True)              # the night win, as on any day

    def test_a_game_two_days_ago_is_not_yesterday(self):
        self.assertIsNone(self.team([game("1", "2026-06-09T00:15Z", STL, CUBS, score=(5, 3), winner="home")]))

    def test_next_game_beyond_a_week_is_left_out(self):
        far = game("1", "2026-06-19T00:15Z", STL, CUBS, state="scheduled")     # June 18, 8 days out
        near = game("2", "2026-06-18T00:15Z", STL, CUBS, state="scheduled")    # June 17, 7 days out
        self.assertIsNone(self.team([far]))
        self.assertEqual(self.team([near])["next"]["label"], "Wed 6/17, 7:15 PM CT")

    def test_the_first_upcoming_game_is_next(self):
        t = self.team([
            game("2", "2026-06-12T00:15Z", STL, REDS, state="scheduled"),
            game("1", TONIGHT, STL, CUBS, state="scheduled"),
        ])
        self.assertEqual(t["next"]["opponent"], "Cubs")

    def test_todays_finished_game_is_not_next_on_a_live_run(self):
        # e.g. a second run later in the day: the afternoon game is over
        done_today = game("1", "2026-06-10T18:15Z", STL, CUBS, score=(5, 3), winner="home")
        tomorrow = game("2", "2026-06-12T00:15Z", STL, REDS, state="scheduled")
        self.assertEqual(self.team([done_today, tomorrow])["next"]["opponent"], "Reds")

    def test_a_backdated_report_still_sees_that_days_game_as_upcoming(self):
        done_since = game("1", "2026-06-10T18:15Z", STL, CUBS, score=(5, 3), winner="home")
        with at_dawn(date(2026, 7, 1)):      # built three weeks later
            t = s._team_data("Cardinals", REPORT_DAY, [done_since])
        self.assertEqual(t["next"]["label"], "Today 1:15 PM CT")
        self.assertIsNone(t["yesterday"])

    def test_an_unconfirmed_time_is_not_shown_as_real(self):
        t = self.team([game("1", TONIGHT, STL, CUBS, state="scheduled", time_valid=False)])
        self.assertEqual(t["next"]["label"], "Today, time TBD")


class GetData(unittest.TestCase):
    def test_teams_out_of_season_are_skipped(self):
        events = {"Cardinals": [game("1", "2026-12-25T00:15Z", STL, CUBS, score=(5, 3), winner="home")]}
        day = date(2026, 12, 25)             # December: no baseball
        with at_dawn(day):
            self.assertIsNone(s.get_data(day, events_override=events))

    def test_a_team_with_nothing_to_say_is_left_out(self):
        events = {name: [] for name in s.TEAMS}
        events["Cardinals"] = [game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home")]
        with at_dawn(), mock.patch.object(s, "fetch_team_events", return_value=[]):
            data = s.get_data(REPORT_DAY, events_override=events)
        self.assertEqual([t["team"] for t in data["teams"]], ["Cardinals"])


class FetchTeamEvents(unittest.TestCase):
    def test_one_game_seen_three_times_is_kept_once(self):
        """Two season schedules and the scoreboard can all list the same game.
        The scoreboard's copy, asked for last, is the one kept."""
        sched = game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home")
        board = game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home", shape="scoreboard")
        other = game("2", LAST_NIGHT, CUBS, REDS, score=(1, 0), winner="home", shape="scoreboard")

        def fake_get(url, params=None):
            if "scoreboard" in url:
                return {"events": [board, other]}
            return {"events": [sched]}

        with mock.patch.object(s, "_get", side_effect=fake_get):
            events = s.fetch_team_events("Cardinals", seasons=[2026, 2027], scoreboard_dates=[date(2026, 6, 9)])
        self.assertEqual(events, [board])    # one game, and not the other teams' game

    def test_a_failing_request_is_skipped_not_fatal(self):
        sched = game("1", LAST_NIGHT, STL, CUBS, score=(5, 3), winner="home")

        def fake_get(url, params=None):
            if "scoreboard" in url or params.get("season") == "2027":
                raise OSError("down")
            return {"events": [sched]}

        with mock.patch.object(s, "_get", side_effect=fake_get):
            events = s.fetch_team_events("Cardinals", seasons=[2026, 2027], scoreboard_dates=[date(2026, 6, 9)])
        self.assertEqual(events, [sched])

    def test_the_window_is_yesterday_through_a_week_ahead(self):
        days = s.window_dates(REPORT_DAY)
        self.assertEqual((days[0], days[-1], len(days)), (date(2026, 6, 9), date(2026, 6, 17), 9))


class FormatText(unittest.TestCase):
    def line(self, team):
        return s.format_text({"teams": [team]}).split("\n")[1]

    def base(self, **over):
        y = {"opponent": "Cubs", "is_home": True, "team_score": "5", "opp_score": "3",
             "won": True, "draw": False, "overtime": None}
        y.update(over)
        return y

    def test_result_and_next(self):
        team = {"team": "Cardinals", "emoji": "⚾", "yesterday": self.base(),
                "next": {"opponent": "Reds", "is_home": False, "label": "Today 6:45 PM CT"}}
        self.assertEqual(self.line(team),
                         "⚾ Cardinals: Yesterday: W 5-3 vs. Cubs | Next: Today 6:45 PM CT @ Reds")

    def test_overtime_loss_and_draw(self):
        ot = {"team": "Blues", "emoji": "🏒", "next": None,
              "yesterday": self.base(team_score="2", opp_score="3", won=False, overtime="OT", is_home=False)}
        draw = {"team": "City SC", "emoji": "⚽", "next": None,
                "yesterday": self.base(team_score="1", opp_score="1", won=False, draw=True)}
        self.assertEqual(self.line(ot), "🏒 Blues: Yesterday: L 2-3 (OT) @ Cubs")
        self.assertEqual(self.line(draw), "⚽ City SC: Yesterday: D 1-1 vs. Cubs")

    def test_doubleheader_against_one_opponent_names_it_once(self):
        team = {"team": "Cardinals", "emoji": "⚾", "next": None,
                "yesterday_also": [self.base(team_score="2", opp_score="4", won=False)],
                "yesterday": self.base()}
        self.assertEqual(self.line(team), "⚾ Cardinals: Yesterday: L 2-4, W 5-3 vs. Cubs")

    def test_two_games_against_different_opponents_are_each_spelled_out(self):
        team = {"team": "Cardinals", "emoji": "⚾", "next": None,
                "yesterday_also": [self.base(team_score="2", opp_score="4", won=False, opponent="Reds")],
                "yesterday": self.base()}
        self.assertEqual(self.line(team), "⚾ Cardinals: Yesterday: L 2-4 vs. Reds, W 5-3 vs. Cubs")

    def test_next_game_only(self):
        team = {"team": "Cardinals", "emoji": "⚾", "yesterday": None,
                "next": {"opponent": "Reds", "is_home": True, "label": "Tomorrow 1:15 PM CT"}}
        self.assertEqual(self.line(team), "⚾ Cardinals: Next: Tomorrow 1:15 PM CT vs. Reds")

    def test_nothing_to_say(self):
        self.assertIsNone(s.format_text(None))
        self.assertIsNone(s.format_text({"teams": []}))


if __name__ == "__main__":
    unittest.main()
