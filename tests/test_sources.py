"""Market headline, Quote of the Day, This Day in History."""
import unittest
from datetime import date
from unittest import mock

import requests

from support import FakeResponse, fixture_bytes, fixture_json

from sections import history, market, quote

DAY = date(2026, 6, 10)


class Market(unittest.TestCase):
    def test_top_story_headline_and_two_sentences(self):
        with mock.patch("net.get", return_value=FakeResponse(fixture_bytes("market_feed.xml"))):
            data = market.get_data_live()
        self.assertEqual(data["headline"], "Sample Stocks Close Higher After a Calm Session")
        # markup and entities gone, third sentence left out
        self.assertEqual(data["summary"], "Plus, bond yields ease & oil slips. Traders look ahead to a quiet week.")
        self.assertEqual(data["source"], market.FEEDS[0][0])

    def test_a_dead_feed_hands_over_to_the_next(self):
        answers = [requests.ConnectionError("down"), FakeResponse(fixture_bytes("market_feed.xml"))]
        with mock.patch("net.get", side_effect=answers):
            data = market.get_data_live()
        self.assertEqual(data["source"], market.FEEDS[1][0])

    def test_every_feed_dead_is_none(self):
        with mock.patch("net.get", side_effect=requests.ConnectionError("down")):
            self.assertIsNone(market.get_data_live())

    def test_an_empty_feed_hands_over_too(self):
        empty = FakeResponse(b"<?xml version='1.0'?><rss version='2.0'><channel></channel></rss>")
        with mock.patch("net.get", side_effect=[empty, FakeResponse(fixture_bytes("market_feed.xml"))]):
            self.assertEqual(market.get_data_live()["source"], market.FEEDS[1][0])

    def test_a_summary_that_repeats_the_headline_is_dropped(self):
        entry = mock.Mock(title="Stocks Rise")
        entry.get = {"summary": "stocks rise"}.get
        entry.summary = "stocks rise"
        self.assertEqual(market._entry_to_data(entry, "X")["summary"], "")

    def test_a_long_summary_is_cut(self):
        long = "word " * 80 + "end."
        entry = mock.Mock(title="Headline")
        entry.get = {"summary": long}.get
        entry.summary = long
        summary = market._entry_to_data(entry, "X")["summary"]
        self.assertLessEqual(len(summary), 280)
        self.assertTrue(summary.endswith("..."))

    def test_text(self):
        self.assertEqual(market.format_text({"headline": "Stocks Rise.", "summary": "Bonds too."}),
                         "📰 WHAT'S MOVING THE MARKET\nStocks Rise. Bonds too.")
        self.assertEqual(market.format_text({"headline": "Stocks Rise", "summary": ""}),
                         "📰 WHAT'S MOVING THE MARKET\nStocks Rise.")
        self.assertIsNone(market.format_text(None))


class MarketFromTheArchive(unittest.TestCase):
    """Past dates: a Wayback Machine capture of the feed, same day or the day before."""

    def snapshot(self, stamp, url=None):
        url = url or f"http://web.archive.org/web/{stamp}/{market.WAYBACK_FEED}"
        return {"archived_snapshots": {"closest": {"url": url, "timestamp": stamp}}}

    def get(self, snap):
        with mock.patch("net.get_json", return_value=snap), \
                mock.patch("net.get", return_value=FakeResponse(fixture_bytes("market_feed.xml"))) as get:
            return market.get_data_archived(DAY), get

    def test_same_day_capture_is_used_over_https_and_raw(self):
        data, get = self.get(self.snapshot("20260610130000"))
        self.assertEqual(data["headline"], "Sample Stocks Close Higher After a Calm Session")
        asked = get.call_args[0][0]
        self.assertTrue(asked.startswith("https://web.archive.org/web/20260610130000id_/"))

    def test_the_day_before_is_accepted(self):
        data, _ = self.get(self.snapshot("20260609220000"))
        self.assertIsNotNone(data)

    def test_an_older_capture_is_refused(self):
        data, get = self.get(self.snapshot("20260601120000"))
        self.assertIsNone(data)
        get.assert_not_called()

    def test_a_link_to_anywhere_else_is_refused(self):
        data, get = self.get(self.snapshot("20260610130000", url="http://example.com/feed"))
        self.assertIsNone(data)
        get.assert_not_called()

    def test_no_capture_is_none(self):
        data, _ = self.get({"archived_snapshots": {}})
        self.assertIsNone(data)


class Quote(unittest.TestCase):
    def get(self, answer):
        with mock.patch("net.get_json", return_value=answer) as get_json:
            return quote.get_data(DAY), get_json

    def test_reads_the_days_page(self):
        data, get_json = self.get(fixture_json("wikiquote.json"))
        self.assertEqual(get_json.call_args[1]["params"]["page"], "Wikiquote:Quote of the day/June 10, 2026")
        # comments, links, bold marks, line breaks and entities are all gone
        self.assertEqual(data["text"],
                         "Keep your curiosity close and your certainties at arm's length. Then listen.")
        self.assertEqual(data["author"], "A. N. Author")

    def test_a_missing_page_is_none(self):
        data, _ = self.get({"error": {"code": "missingtitle"}})
        self.assertIsNone(data)

    def wikitext(self, quote_text, author="Somebody"):
        return {"parse": {"wikitext": "{{Wikiquote:Quote of the day/Template\n| quote = %s\n| author = %s\n}}"
                                      % (quote_text, author)}}

    def test_a_quote_carrying_a_link_is_refused(self):
        data, _ = self.get(self.wikitext("Great deals at https://example.com today"))
        self.assertIsNone(data)

    def test_a_wall_of_text_is_refused(self):
        data, _ = self.get(self.wikitext("word " * 400))
        self.assertIsNone(data)

    def test_an_author_carrying_a_link_is_dropped_but_the_quote_stays(self):
        data, _ = self.get(self.wikitext("A fine sentence.", author="see www.example.com"))
        self.assertEqual(data, {"text": "A fine sentence.", "author": ""})

    def test_text_is_cut_to_the_first_sentence_when_long(self):
        long = "A short opening sentence. " + "More words follow here. " * 12
        text = quote.format_text({"text": long.strip(), "author": "Somebody"})
        self.assertEqual(text, '💬 QUOTE OF THE DAY\n"A short opening sentence." — Somebody')

    def test_text_with_one_endless_sentence_is_trimmed(self):
        text = quote.format_text({"text": "word " * 80 + "end", "author": ""})
        body = text.split("\n")[1]
        self.assertLessEqual(len(body), 250)
        self.assertTrue(body.endswith('..."'))

    def test_short_text_is_untouched(self):
        self.assertEqual(quote.format_text({"text": "Be kind.", "author": ""}),
                         '💬 QUOTE OF THE DAY\n"Be kind."')
        self.assertIsNone(quote.format_text(None))


class History(unittest.TestCase):
    def get(self, events, day=DAY):
        with mock.patch("net.get_json", return_value={"events": events}):
            return history.get_data(day)

    def test_prefers_old_calm_events_and_skips_the_unusable(self):
        events = fixture_json("onthisday.json")["events"]
        chosen = self.get(events)
        # left: 1889, 1215 and 44 BC. Out: too recent (2015), on the skip list
        # (moon landing), carries a link (1950), a tragedy (1901), a year that
        # isn't a number, an empty text.
        self.assertIn(chosen["year"], (1889, 1215, -44))
        self.assertEqual(chosen, self.get(events))          # same day, same pick

    def always_picks(self, wanted, events):
        """Whatever the date seeds, the pick is the wanted one."""
        for n in range(1, 29):
            self.assertEqual(self.get(events, date(2026, 6, n))["year"], wanted)

    def test_each_preference_on_its_own(self):
        calm = {"year": 1889, "text": "A sample power line carries electricity between two towns."}
        self.always_picks(1889, [calm, {"year": 1901, "text": "A sample storm kills forty people."}])
        self.always_picks(1889, [calm, {"year": 2015, "text": "A sample bridge opens to traffic."}])
        self.always_picks(1889, [calm, {"year": 1912, "text": "A sample film about the Titanic opens."}])

    def test_a_tragedy_is_used_when_it_is_all_there_is(self):
        only = [{"year": 1901, "text": "A sample storm kills forty people along the coast."}]
        self.assertEqual(self.get(only)["year"], 1901)

    def test_a_recent_event_is_used_when_it_is_all_there_is(self):
        only = [{"year": 2015, "text": "A sample bridge opens to traffic."}]
        self.assertEqual(self.get(only)["year"], 2015)

    def test_a_skip_list_event_is_used_when_it_is_all_there_is(self):
        only = [{"year": 1969, "text": "A sample broadcast replays the moon landing for schools."}]
        self.assertEqual(self.get(only)["year"], 1969)

    def test_nothing_usable_is_none(self):
        self.assertIsNone(self.get([{"year": 1950, "text": "Visit www.example.com for more."}]))
        self.assertIsNone(self.get([]))

    def test_a_failing_source_is_none(self):
        with mock.patch("net.get_json", side_effect=requests.ConnectionError("down")):
            self.assertIsNone(history.get_data(DAY))

    def test_tragedy_words_match_whole_words_only(self):
        hit = history.TRAGEDY_PATTERN.search
        self.assertTrue(hit("The emperor is assassinated in the forum."))
        self.assertTrue(hit("A ferry sank in the strait."))
        self.assertFalse(hit("A skilled painter opens a studio."))       # "killed" inside "skilled"
        self.assertFalse(hit("The diet of the assembly meets."))         # "die" inside "diet"

    def test_text_and_bc_years(self):
        self.assertEqual(history.format_text({"year": 1889, "text": "a line opens."}),
                         "📜 THIS DAY IN HISTORY\nOn this day in 1889, a line opens.")
        self.assertEqual(history.year_label(-44), "44 BC")
        self.assertIsNone(history.format_text(None))


if __name__ == "__main__":
    unittest.main()
