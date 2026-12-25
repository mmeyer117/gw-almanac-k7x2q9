"""Publishing: day files, month files, the index, and the rule that the
daily workflow may commit those files and nothing else."""
import json
import os
import re
import tempfile
import unittest
from unittest import mock

from support import read

import publish


def report(day, teams=None):
    sections = {"word": {"word": "sample", "definition": "A sample.", "part_of_speech": "noun", "url": ""}}
    sections["stl_sports"] = {"teams": teams} if teams else None
    return {"date": day, "display_date": day, "generated_at": "2026-01-01T00:00:00+00:00", "sections": sections}


def result(won, overtime=None, draw=False):
    return {"opponent": "Cubs", "is_home": True, "team_score": "1", "opp_score": "0",
            "won": won, "draw": draw, "overtime": overtime}


def team(name, yesterday, also=None):
    t = {"team": name, "emoji": "", "yesterday": yesterday, "next": None}
    if also:
        t["yesterday_also"] = also
    return t


class Badges(unittest.TestCase):
    def test_one_code_per_result(self):
        badge = publish._badge_from_game
        self.assertEqual(badge(result(True)), "W")
        self.assertEqual(badge(result(False)), "L")
        self.assertEqual(badge(result(False, overtime="OT")), "OTL")
        self.assertEqual(badge(result(False, overtime="SO")), "OTL")
        self.assertEqual(badge(result(False, overtime="PK")), "L")     # penalties: a plain loss
        self.assertEqual(badge(result(True, overtime="OT")), "W")
        self.assertEqual(badge(result(False, draw=True)), "D")
        self.assertIsNone(badge(None))
        self.assertIsNone(badge({"won": None}))

    def test_games_played_puts_a_doubleheader_in_order(self):
        first, last = result(False), result(True)
        self.assertEqual(publish.games_played(team("Cardinals", last, also=[first])), [first, last])
        self.assertEqual(publish.games_played(team("Cardinals", last)), [last])
        self.assertEqual(publish.games_played(team("Cardinals", None)), [])


class RebuildIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.data = os.path.join(self.root, "docs", "data")
        self.reports = os.path.join(self.data, "reports")
        self.months = os.path.join(self.data, "months")
        for name, value in (("DOCS_DATA_DIR", self.data), ("REPORTS_DIR", self.reports),
                            ("MONTHS_DIR", self.months)):
            patcher = mock.patch.object(publish, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def written(self):
        """Every file under the pretend repo, as the workflow would name it."""
        found = []
        for folder, _, files in os.walk(self.root):
            for fn in files:
                found.append(os.path.relpath(os.path.join(folder, fn), self.root).replace(os.sep, "/"))
        return sorted(found)

    def load(self, *parts):
        with open(os.path.join(self.data, *parts), encoding="utf-8") as f:
            return json.load(f)

    def publish_days(self, *reports):
        for rep in reports:
            publish.write_report_json(rep)
        return publish.rebuild_index()

    def test_index_lists_days_newest_first_and_months_oldest_first(self):
        index = self.publish_days(report("2026-05-31"), report("2026-06-01"), report("2026-06-02"))
        self.assertEqual(index["latest"], "2026-06-02")
        self.assertEqual(index["dates"], ["2026-06-02", "2026-06-01", "2026-05-31"])
        self.assertEqual(index["months"], ["2026-05", "2026-06"])
        self.assertEqual(self.load("index.json"), index)

    def test_a_month_file_holds_that_months_reports_whole(self):
        may, june1, june2 = report("2026-05-31"), report("2026-06-01"), report("2026-06-02")
        self.publish_days(may, june1, june2)
        self.assertEqual(self.load("months", "2026-05.json"), {"2026-05-31": may})
        self.assertEqual(self.load("months", "2026-06.json"), {"2026-06-01": june1, "2026-06-02": june2})

    def test_a_result_is_filed_under_the_day_it_was_played(self):
        index = self.publish_days(report("2026-06-02", [team("Cardinals", result(True)),
                                                        team("Blues", result(False, overtime="OT"))]))
        self.assertEqual(index["team_badges"], {"Cardinals": {"2026-06-01": "W"}, "Blues": {"2026-06-01": "OTL"}})

    def test_a_doubleheader_is_two_results_on_one_day(self):
        index = self.publish_days(
            report("2026-06-02", [team("Cardinals", result(True), also=[result(False)])]))
        self.assertEqual(index["team_badges"]["Cardinals"], {"2026-06-01": "L,W"})
        self.assertEqual(index["badges"], {"2026-06-01": "W"})     # old clients: the last game

    def test_a_month_with_no_reports_left_loses_its_file(self):
        self.publish_days(report("2026-05-31"), report("2026-06-01"))
        os.remove(os.path.join(self.reports, "2026-05-31.json"))
        index = publish.rebuild_index()
        self.assertEqual(index["months"], ["2026-06"])
        self.assertEqual(os.listdir(self.months), ["2026-06.json"])

    def test_stray_files_are_ignored_and_left_alone(self):
        self.publish_days(report("2026-06-01"))
        for folder, name in ((self.reports, "notes.txt"), (self.reports, "2026-06-01.json.bak"),
                             (self.months, "README")):
            with open(os.path.join(folder, name), "w") as f:
                f.write("x")
        index = publish.rebuild_index()
        self.assertEqual(index["dates"], ["2026-06-01"])
        self.assertIn("README", os.listdir(self.months))

    def test_a_day_file_that_cannot_be_read_is_skipped(self):
        self.publish_days(report("2026-06-01"))
        with open(os.path.join(self.reports, "2026-06-02.json"), "w") as f:
            f.write("{ not json")
        index = publish.rebuild_index()
        # still listed (the site can ask for it and show its own error) ...
        self.assertEqual(index["dates"], ["2026-06-02", "2026-06-01"])
        # ... but not copied into the month file
        self.assertEqual(list(self.load("months", "2026-06.json")), ["2026-06-01"])

    def test_no_reports_at_all(self):
        index = publish.rebuild_index()
        self.assertEqual((index["latest"], index["dates"], index["months"]), (None, [], []))

    def test_same_bytes_on_every_machine(self):
        self.publish_days(report("2026-06-01"))
        for parts in (("reports", "2026-06-01.json"), ("months", "2026-06.json"), ("index.json",)):
            with open(os.path.join(self.data, *parts), "rb") as f:
                raw = f.read()
            self.assertNotIn(b"\r", raw, parts)
            self.assertTrue(raw.endswith(b"\n"), parts)
        with open(os.path.join(self.months, "2026-06.json"), "rb") as f:
            self.assertEqual(f.read().count(b"\n"), 1)      # one compact line

    def test_running_twice_changes_nothing(self):
        self.publish_days(report("2026-05-31"), report("2026-06-01"))

        def snapshot():
            out = {}
            for path in self.written():
                with open(os.path.join(self.root, path), "rb") as f:
                    out[path] = f.read()
            return out

        before = snapshot()
        publish.rebuild_index()
        self.assertEqual(snapshot(), before)

    def test_the_workflow_allows_exactly_what_is_written_here(self):
        """The publish job refuses to commit a file its pattern doesn't
        name, and the morning's report with it. So the pattern has to cover
        every file this module writes, and little else."""
        workflow = read(".github", "workflows", "daily.yml")
        found = re.search(r"grep -vE '([^']+)'", workflow)
        self.assertIsNotNone(found, "the file check in daily.yml has moved")
        allowed = re.compile(found.group(1))

        self.publish_days(report("2026-05-31"), report("2026-06-01"), report("2026-06-02"))
        for path in self.written() + ["state.json"]:
            self.assertRegex(path, allowed)

        for path in ("docs/index.html", "docs/sw.js", "docs/js/app.js", "src/main.py",
                     ".github/workflows/daily.yml", "docs/data/reports/2026-06-01.json.bak",
                     "docs/data/reports/latest.json", "docs/data/months/2026-06.js",
                     "docs/data/months/../../index.html", "docs/data/extra.json",
                     "x/docs/data/index.json", "state.json.bak"):
            self.assertNotRegex(path, allowed)


if __name__ == "__main__":
    unittest.main()
