"""Word of the Day: the RSS feed first, the per-date page second."""
import contextlib
import io
import unittest
from datetime import date
from unittest import mock

import requests

from support import FakeResponse, fixture_bytes

from sections import word

DAY = date(2026, 6, 10)
PAGE_URL = "https://www.merriam-webster.com/word-of-the-day/lantern-2026-06-10"


def feed():
    return FakeResponse(fixture_bytes("mw_feed.xml"), url=word.MW_FEED)


def page(name="mw_page_new.html", url=PAGE_URL):
    return FakeResponse(fixture_bytes(name), url=url)


class FromFeed(unittest.TestCase):
    def test_reads_the_entry_for_the_date(self):
        with mock.patch("net.get", return_value=feed()):
            data = word._from_rss(DAY)
        self.assertEqual(data["word"], "lantern")
        self.assertEqual(data["part_of_speech"], "noun")
        self.assertEqual(data["definition"],
                         "A lantern is a light that can be carried, with a case that shields it from wind.")
        self.assertEqual(data["url"], PAGE_URL)

    def test_picks_by_date_not_by_position(self):
        with mock.patch("net.get", return_value=feed()):
            data = word._from_rss(date(2026, 6, 9))
        self.assertEqual((data["word"], data["part_of_speech"]), ("meander", "verb"))
        self.assertEqual(data["definition"], "To meander is to follow a winding course.")

    def test_a_date_the_feed_no_longer_lists_is_none(self):
        with mock.patch("net.get", return_value=feed()):
            self.assertIsNone(word._from_rss(date(2026, 5, 1)))


class FromPage(unittest.TestCase):
    def test_current_layout(self):
        with mock.patch("net.get", return_value=page()):
            data = word._from_archive_page(DAY)
        self.assertEqual(data["word"], "Lantern")
        self.assertEqual(data["part_of_speech"], "noun")
        # the whole first paragraph, with the spacing it has on the page
        self.assertEqual(
            data["definition"],
            "A lantern is a light that can be carried, with a case that shields it from wind. "
            "The word also names the room at the top of a lighthouse, where the lamp is kept.")
        self.assertEqual(data["url"], PAGE_URL)

    def test_layout_before_september_2026(self):
        with mock.patch("net.get", return_value=page("mw_page_old.html")):
            data = word._from_archive_page(DAY)
        self.assertEqual(data["part_of_speech"], "noun")
        self.assertEqual(data["definition"],
                         "A lantern is a light that can be carried, with a case that shields it from wind.")

    def test_a_page_for_another_day_is_refused(self):
        # an unknown date can redirect to some other day's word
        other = "https://www.merriam-webster.com/word-of-the-day/lantern-2026-06-08"
        with mock.patch("net.get", return_value=page(url=other)):
            self.assertIsNone(word._from_archive_page(DAY))

    def test_a_page_on_another_site_is_refused(self):
        elsewhere = "https://example.com/word-of-the-day/lantern-2026-06-10"
        with mock.patch("net.get", return_value=page(url=elsewhere)):
            self.assertIsNone(word._from_archive_page(DAY))

    def test_a_page_with_no_definition_is_none(self):
        bare = "<html><head><title>Word of the Day: Lantern | Merriam-Webster</title></head><body></body></html>"
        with mock.patch("net.get", return_value=FakeResponse(bare, url=PAGE_URL)):
            self.assertIsNone(word._from_archive_page(DAY))


class GetData(unittest.TestCase):
    def run_quietly(self, d):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            return word.get_data(d), err.getvalue()

    def test_the_feed_answers_and_the_page_is_never_asked(self):
        with mock.patch("net.get", return_value=feed()) as get:
            data, _ = self.run_quietly(DAY)
        self.assertEqual(data["word"], "lantern")
        self.assertEqual(get.call_count, 1)

    def test_an_older_date_falls_through_to_the_page(self):
        older = date(2026, 5, 1)
        url = "https://www.merriam-webster.com/word-of-the-day/lantern-2026-05-01"
        with mock.patch("net.get", side_effect=[feed(), page(url=url)]):
            data, _ = self.run_quietly(older)
        self.assertEqual(data["word"], "Lantern")

    def test_a_failing_feed_falls_through_and_says_so(self):
        with mock.patch("net.get", side_effect=[requests.ConnectionError("down"), page()]):
            data, said = self.run_quietly(DAY)
        self.assertEqual(data["word"], "Lantern")
        self.assertIn("RSS failed", said)

    def test_both_sources_failing_is_none_and_says_why(self):
        refused = requests.HTTPError("403", response=FakeResponse(status=403))
        with mock.patch("net.get", side_effect=[requests.ConnectionError("down"), refused]):
            data, said = self.run_quietly(DAY)
        self.assertIsNone(data)
        self.assertIn("403", said)


class FormatText(unittest.TestCase):
    def test_with_and_without_part_of_speech(self):
        self.assertEqual(
            word.format_text({"word": "lantern", "part_of_speech": "noun", "definition": "A light."}),
            "📖 WORD OF THE DAY\nLANTERN (noun) — A light.")
        self.assertEqual(
            word.format_text({"word": "lantern", "part_of_speech": "", "definition": "A light."}),
            "📖 WORD OF THE DAY\nLANTERN — A light.")
        self.assertIsNone(word.format_text(None))


if __name__ == "__main__":
    unittest.main()
