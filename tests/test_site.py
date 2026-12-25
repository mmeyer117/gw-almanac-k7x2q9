"""The site's own files and the published data, checked as they sit in docs/.

Nothing here runs the site. These are the mistakes that are easy to make
while editing it and invisible until a phone is offline or a page is blank:
a file renamed but still listed, an outside address slipped in, a month file
out of step with the day files.
"""
import json
import os
import re
import unittest

from support import DOCS, read

import config
from publish import report_files

SECTIONS = {"word", "sports_fact", "stl_sports", "market", "quote", "history", "spotlight", "song"}


def exists(*parts):
    return os.path.isfile(os.path.join(DOCS, *parts))


def site_code():
    """(path, text) of the site's own pages, scripts and styles (not the
    vendored chart library, not the data)."""
    for folder, _, files in os.walk(DOCS):
        rel = os.path.relpath(folder, DOCS).replace(os.sep, "/")
        if rel.split("/")[0] in ("data", "vendor", "fonts", "icons"):
            continue
        for fn in files:
            if fn.endswith((".html", ".js", ".css", ".webmanifest")):
                yield (fn if rel == "." else rel + "/" + fn), read("docs", *rel.split("/"), fn)


class OfflineShell(unittest.TestCase):
    def test_every_file_the_service_worker_fetches_at_install_exists(self):
        """One missing file makes the install fail, and the site then has no
        offline copy at all."""
        listed = re.search(r"var SHELL = \[(.*?)\];", read("docs", "sw.js"), re.DOTALL)
        self.assertIsNotNone(listed)
        entries = re.findall(r'^\s*"([^"]+)",?\s*$', listed.group(1), re.MULTILINE)
        self.assertGreater(len(entries), 10)
        for entry in entries:
            path = "index.html" if entry == "./" else entry
            self.assertTrue(exists(*path.split("/")), f"sw.js lists {entry}, which is not in docs/")

    def test_the_shell_covers_what_the_page_loads(self):
        shell = read("docs", "sw.js")
        page = read("docs", "index.html")
        for ref in re.findall(r'<(?:script src|link rel="stylesheet" href)="([^"]+)"', page):
            self.assertIn(f'"{ref}"', shell, f"index.html loads {ref}, which sw.js does not keep for offline")


class Page(unittest.TestCase):
    def test_every_local_file_the_page_names_exists(self):
        page = read("docs", "index.html")
        refs = re.findall(r'(?:href|src)="([^"#][^"]*)"', page)
        self.assertGreater(len(refs), 8)
        for ref in refs:
            self.assertTrue(exists(*ref.split("/")), f"index.html names {ref}, which is not in docs/")

    def test_every_font_file_the_stylesheet_names_exists(self):
        urls = re.findall(r"url\(([^)]+)\)", read("docs", "css", "fonts.css"))
        self.assertGreater(len(urls), 4)
        for url in urls:
            path = os.path.normpath(os.path.join(DOCS, "css", url.strip("'\"")))
            self.assertTrue(os.path.isfile(path), f"fonts.css names {url}, which is missing")

    def test_manifest_icons_exist(self):
        manifest = json.loads(read("docs", "manifest.webmanifest"))
        for icon in manifest.get("icons", []):
            self.assertTrue(exists(*icon["src"].split("/")), icon["src"])


class OwnOriginOnly(unittest.TestCase):
    """A visit asks one host for files: this site's own."""

    def test_the_content_security_policy_names_no_other_host(self):
        policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', read("docs", "index.html"))
        self.assertIsNotNone(policy)
        allowed = {"'self'", "'none'", "'unsafe-inline'", "data:"}
        for directive in policy.group(1).split(";"):
            name, *sources = directive.split()
            self.assertTrue(sources, name)
            for source in sources:
                self.assertIn(source, allowed, f"{name} allows {source}")
        for name in ("default-src", "script-src", "connect-src", "font-src"):
            self.assertRegex(policy.group(1), rf"{name} 'self'(;|$)")

    def test_the_sites_code_names_no_outside_address_but_the_dictionary(self):
        known = {"www.merriam-webster.com",     # the one link a report may carry
                 "www.w3.org"}                  # the SVG namespace, a name and not a request
        for path, text in site_code():
            for host in re.findall(r"https?://([A-Za-z0-9.-]+)", text):
                self.assertIn(host, known, f"{path} names {host}")
            self.assertNotRegex(text, r"""(?:src|href)=["']//""", path)


class PublishedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.personas = set(config.load_personas())
        cls.reports = {}
        for fn in report_files():
            with open(os.path.join(config.REPORTS_DIR, fn), encoding="utf-8") as f:
                cls.reports[fn[:-5]] = json.load(f)
        with open(os.path.join(config.DOCS_DATA_DIR, "index.json"), encoding="utf-8") as f:
            cls.index = json.load(f)

    def test_every_day_file_is_the_report_for_its_own_date(self):
        self.assertTrue(self.reports)
        for day, rep in self.reports.items():
            self.assertEqual(rep["date"], day)
            self.assertEqual(set(rep["sections"]), SECTIONS, day)

    def test_people_appear_only_as_personas(self):
        for day, rep in self.reports.items():
            for key in ("spotlight", "song"):
                section = rep["sections"][key]
                if section is not None:
                    self.assertIn(section["persona"], self.personas, f"{day} {key}")
        self.assertEqual(set(self.index["personas"]), self.personas)

    def test_the_index_lists_exactly_the_days_published(self):
        days = sorted(self.reports)
        self.assertEqual(self.index["dates"], days[::-1])
        self.assertEqual(self.index["latest"], days[-1])
        self.assertEqual(self.index["months"], sorted({d[:7] for d in days}))

    def test_month_files_repeat_the_day_files_exactly(self):
        """Stats and Search read the month files; the day view reads the day
        files. They have to say the same thing."""
        on_disk = sorted(fn[:-5] for fn in os.listdir(config.MONTHS_DIR) if fn.endswith(".json"))
        self.assertEqual(on_disk, self.index["months"])
        for month in on_disk:
            with open(os.path.join(config.MONTHS_DIR, f"{month}.json"), encoding="utf-8") as f:
                bundle = json.load(f)
            expected = {d: rep for d, rep in self.reports.items() if d[:7] == month}
            self.assertEqual(bundle, expected, month)

    def test_result_badges_use_known_codes(self):
        for team, days in self.index["team_badges"].items():
            for day, codes in days.items():
                self.assertRegex(day, r"^\d{4}-\d{2}-\d{2}$")
                for code in codes.split(","):
                    self.assertIn(code, ("W", "L", "OTL", "D"), f"{team} {day}")


if __name__ == "__main__":
    unittest.main()
