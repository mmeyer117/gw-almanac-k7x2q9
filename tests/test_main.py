"""The daily run itself, plus the small pieces every section leans on."""
import contextlib
import io
import os
import tempfile
import unittest
from datetime import date, datetime
from unittest import mock

import support  # noqa: F401  (puts src/ on the path)

import config
import main
import report as report_mod
from datefmt import CT, game_time_label, long_date, time_12h
from sanitize import acceptable, has_link
from sections import song, spotlight, sports_fact

TODAY = date(2026, 6, 10)       # a Wednesday
OUTSIDE = {"word": {"word": "sample", "part_of_speech": "noun", "definition": "A sample.", "url": ""},
           "market": {"headline": "Stocks Rise", "summary": "", "source": "X"},
           "quote": {"text": "Be kind.", "author": ""},
           "history": {"year": 1889, "text": "a line opens."}}


def built(*have):
    """A report in which only the named outside sections came back."""
    sections = {k: (OUTSIDE[k] if k in have else None) for k in OUTSIDE}
    sections.update(sports_fact=None, stl_sports=None, spotlight=None, song=None)
    return {"date": TODAY.isoformat(), "display_date": long_date(TODAY),
            "generated_at": "2026-06-10T11:00:00+00:00", "sections": sections}


class DailyRun(unittest.TestCase):
    def run_main(self, rep, *args, env=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.ExitStack() as stack:
            enter = stack.enter_context
            enter(mock.patch("sys.argv", ["main.py", "--no-telegram", *args]))
            # an ordinary terminal unless the test says otherwise (the test
            # workflow itself runs inside GitHub Actions)
            enter(mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "", **(env or {})}, clear=False))
            enter(mock.patch.object(main, "now_ct", return_value=datetime(2026, 6, 10, 6, tzinfo=CT)))
            enter(mock.patch.object(main.report_mod, "build", return_value=rep))
            # no private names in a test, whatever this machine has
            enter(mock.patch.object(config, "load_private", return_value={}))
            enter(mock.patch.object(config, "MESSAGES_DIR", tmp.name))
            write = enter(mock.patch.object(main, "write_report_json", return_value=os.path.join(config.ROOT, "x.json")))
            index = enter(mock.patch.object(main, "rebuild_index"))
            enter(contextlib.redirect_stdout(out))
            enter(contextlib.redirect_stderr(err))
            try:
                main.main()
            except SystemExit as e:
                code = e.code
        return code, write, index, out.getvalue(), err.getvalue()

    def test_a_normal_morning_publishes(self):
        code, write, index, out, _ = self.run_main(built("word", "market", "quote", "history"))
        self.assertEqual(code, 0)
        write.assert_called_once()
        index.assert_called_once()
        self.assertIn("WORD OF THE DAY", out)

    def test_two_of_four_sources_is_still_enough(self):
        code, write, _, _, _ = self.run_main(built("word", "history"))
        self.assertEqual(code, 0)
        write.assert_called_once()

    def test_one_source_looks_like_an_outage_and_nothing_is_published(self):
        """Exit 2 with no report written, so the morning's later attempts
        still find no report for today and try again."""
        code, write, index, _, _ = self.run_main(built("word"))
        self.assertEqual(code, 2)
        write.assert_not_called()
        index.assert_not_called()

    def test_allow_partial_publishes_anyway(self):
        code, write, _, _, _ = self.run_main(built("word"), "--allow-partial")
        self.assertEqual(code, 0)
        write.assert_called_once()

    def test_no_publish_writes_nothing(self):
        code, write, index, _, _ = self.run_main(built("word", "market", "quote", "history"), "--no-publish")
        self.assertEqual(code, 0)
        write.assert_not_called()
        index.assert_not_called()

    def test_the_report_text_never_reaches_a_public_log(self):
        """Actions logs on a public repository are public."""
        rep = built("word", "market", "quote", "history")
        _, _, _, out, err = self.run_main(rep, env={"GITHUB_ACTIONS": "true"})
        self.assertIn("text not printed", out)
        for leaked in ("WORD OF THE DAY", "Be kind.", "Stocks Rise", "a line opens"):
            self.assertNotIn(leaked, out + err)

    def test_quiet_does_the_same_anywhere(self):
        _, _, _, out, _ = self.run_main(built("word", "market", "quote", "history"), "--quiet",
                                        env={"GITHUB_ACTIONS": ""})
        self.assertNotIn("WORD OF THE DAY", out)


class RenderText(unittest.TestCase):
    def test_empty_sections_are_left_out_and_names_are_applied_last(self):
        rep = built("word", "quote")
        rep["sections"]["song"] = {"persona": "Persona"}
        text = report_mod.render_text(rep, "HEADER", {"Persona": "Display Name"})
        self.assertEqual(text.split("\n\n"), [
            "HEADER\nWednesday, June 10, 2026",
            "📖 WORD OF THE DAY\nSAMPLE (noun) — A sample.",
            '💬 QUOTE OF THE DAY\n"Be kind."',
            "🎵 SONG OF THE DAY\nDisplay Name",
        ])
        # the report itself still holds the persona
        self.assertEqual(rep["sections"]["song"], {"persona": "Persona"})

    def test_length_warning(self):
        self.assertIsNone(report_mod.length_warning("x" * config.CHAR_LIMIT))
        self.assertIn("WARNING", report_mod.length_warning("x" * (config.CHAR_LIMIT + 1)))


class Picks(unittest.TestCase):
    def test_the_song_pick_is_a_persona_and_the_same_all_day(self):
        pick = song.get_data(TODAY)
        self.assertIn(pick["persona"], config.load_personas())
        self.assertEqual(pick, song.get_data(TODAY))

    def test_the_spotlight_never_repeats_last_weeks(self):
        personas = config.load_personas()
        previous = None
        for week in range(1, 53):
            pick = spotlight.pick_for_week(f"2026-W{week:02d}", previous_persona=previous)
            self.assertIn(pick, personas)
            self.assertNotEqual(pick, previous)
            previous = pick

    def test_the_spotlight_rests_at_the_weekend(self):
        state = {"spotlight_week": spotlight.week_key(TODAY), "spotlight_persona": config.load_personas()[0]}
        self.assertIsNone(spotlight.get_data(date(2026, 6, 13), state=dict(state), persist=False))
        monday = spotlight.get_data(date(2026, 6, 8), state=dict(state), persist=False)
        friday = spotlight.get_data(date(2026, 6, 12), state=dict(state), persist=False)
        self.assertEqual((monday["is_new"], friday["is_new"]), (True, False))
        self.assertEqual(monday["persona"], friday["persona"])

    def test_week_key(self):
        self.assertEqual(spotlight.week_key(date(2026, 12, 28)), "2026-W53")
        self.assertEqual(spotlight.week_key(date(2027, 1, 3)), "2026-W53")
        self.assertEqual(spotlight.week_key(date(2027, 1, 4)), "2027-W01")

    def test_consecutive_days_never_share_a_sports_fact(self):
        day = date(2026, 1, 1)
        previous = None
        for _ in range(400):
            fact = sports_fact.get_data(day)
            self.assertTrue(fact["text"] and fact["sport"])
            self.assertNotEqual(fact, previous)
            previous = fact
            day = date.fromordinal(day.toordinal() + 1)


class SmallPieces(unittest.TestCase):
    def test_links_are_spotted(self):
        for text in ("see https://example.com", "http://x.y", "www.example.com", "go to example.com/page"):
            self.assertTrue(has_link(text), text)
        for text in ("A plain sentence.", "Mr. Jones, e.g., wrote 3.5 pages.", "", None):
            self.assertFalse(has_link(text), text)

    def test_acceptable_text(self):
        self.assertTrue(acceptable("A plain sentence.", 100))
        self.assertFalse(acceptable("x" * 101, 100))
        self.assertFalse(acceptable("   ", 100))
        self.assertFalse(acceptable(None, 100))
        self.assertFalse(acceptable("see www.example.com", 100))

    def test_dates_and_times_read_the_same_on_every_system(self):
        self.assertEqual(long_date(date(2026, 6, 1)), "Monday, June 1, 2026")
        self.assertEqual(time_12h(datetime(2026, 6, 1, 0, 5)), "12:05 AM")
        self.assertEqual(time_12h(datetime(2026, 6, 1, 12, 0)), "12:00 PM")
        self.assertEqual(time_12h(datetime(2026, 6, 1, 19, 15)), "7:15 PM")

    def test_game_time_labels(self):
        at = datetime(2026, 6, 10, 19, 15, tzinfo=CT)
        self.assertEqual(game_time_label(at, date(2026, 6, 10)), "Today 7:15 PM CT")
        self.assertEqual(game_time_label(at, date(2026, 6, 9)), "Tomorrow 7:15 PM CT")
        self.assertEqual(game_time_label(at, date(2026, 6, 5)), "Wed 6/10, 7:15 PM CT")
        self.assertEqual(game_time_label(at, date(2026, 6, 5), time_tbd=True), "Wed 6/10, time TBD")
        self.assertEqual(game_time_label(at, date(2026, 6, 10), time_tbd=True), "Today, time TBD")


if __name__ == "__main__":
    unittest.main()
