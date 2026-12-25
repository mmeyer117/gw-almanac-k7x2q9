"""Word of the Day — Merriam-Webster.

First source: the WOTD RSS feed (the 10 most recent entries). It is the feed
the publisher offers to programs, and the only source that answers GitHub's
runners: the per-date page returns 403 there (seen 2026-12-24), so every
report since Sept 2026 has in fact come from the feed. That refusal is the
site's call and is not worked around.

Second source, for dates the feed no longer lists (backfill, repair): the
per-date archive page, which answers a home connection for any date:
    https://www.merriam-webster.com/word-of-the-day/YYYY-MM-DD
It redirects to .../word-of-the-day/<word>-YYYY-MM-DD. The page was
redesigned in Sept 2026; the parser reads the current layout first and the
old one second.

When a source fails, get_data() says why on stderr (never silently).
"""
import re
import sys

import feedparser
from bs4 import BeautifulSoup

import net

MW_FEED = "https://www.merriam-webster.com/wotd/feed/rss2"
MW_ARCHIVE = "https://www.merriam-webster.com/word-of-the-day/{date}"
MW_PREFIX = "https://www.merriam-webster.com/"

POS_WORDS = (
    "noun", "verb", "adjective", "adverb", "preposition",
    "pronoun", "conjunction", "interjection",
)


def _part_of_speech(soup):
    # Current layout: <div data-test="wotd-word-entry"> ... <span>noun</span>
    entry = soup.find(attrs={"data-test": "wotd-word-entry"}) or \
        soup.find(class_=re.compile(r"wotd-word-entry"))
    if entry:
        for span in entry.find_all("span"):
            candidate = span.get_text(strip=True).lower()
            if candidate in POS_WORDS:
                return candidate
    # Layout before Sept 2026
    old = soup.find("span", class_=re.compile(r"main-attr"))
    if old:
        candidate = old.get_text(strip=True).lower()
        if candidate in POS_WORDS:
            return candidate
    return ""


def _text(el):
    """An element's text with its own spacing (no separators forced between
    inline tags, which would put a space before commas and inside quotes)."""
    return re.sub(r"\s+", " ", el.get_text()).strip()


def _definition(soup):
    # Current layout: <h2>What it Means</h2> followed by the body, whose first
    # paragraph is the definition (the next one, starting "//", is the example).
    heading = soup.find(
        lambda tag: tag.name in ("h2", "h3") and
        re.fullmatch(r"what it means", tag.get_text(" ", strip=True), re.IGNORECASE))
    if heading:
        body = heading.find_next_sibling()
        for p in (body.find_all("p") if body else []):
            text = _text(p)
            if text and not text.startswith("//"):
                return text
    # Layout before Sept 2026
    container = soup.find("div", class_=re.compile(r"wod-definition-container"))
    if container:
        p = container.find("p")
        if p:
            return _text(p)
    return ""


def _from_archive_page(d):
    resp = net.get(MW_ARCHIVE.format(date=d.isoformat()))
    # An unknown date can redirect to some other day's word: only accept the
    # page that is actually for this date.
    url = resp.url
    if not url.startswith(MW_PREFIX) or not url.rstrip("/").endswith(d.isoformat()):
        return None
    soup = BeautifulSoup(resp.text, "html.parser")

    # <title>Word of the Day: Cordial | Merriam-Webster</title>
    title = soup.find("title")
    m = re.match(r"Word of the Day:\s*(.+?)\s*\|", title.get_text(strip=True)) if title else None
    if not m:
        return None
    word = m.group(1)

    definition = _definition(soup)
    if not definition:
        return None

    return {"word": word, "part_of_speech": _part_of_speech(soup),
            "definition": definition, "url": url}


def _from_rss(d):
    feed = feedparser.parse(net.get(MW_FEED).content)
    datestr = d.isoformat()
    for entry in feed.entries:
        # Entry links look like .../word-of-the-day/foible-2026-06-10
        link = entry.get("link", "")
        if not link.endswith(datestr):
            continue
        word = entry.title.strip()
        soup = BeautifulSoup(entry.description, "html.parser")
        text = soup.get_text(" ", strip=True)

        pos = ""
        pos_match = re.search(r"\b(%s)\b" % "|".join(POS_WORDS), text, re.IGNORECASE)
        if pos_match:
            pos = pos_match.group(1).lower()

        # Definition: the sentence(s) after the part-of-speech token, before the example ("//")
        body = text.split("//")[0]
        if pos_match:
            body = body[pos_match.end():]
        sentences = re.split(r"(?<=[.!?])\s+", body.strip())
        definition = sentences[0].strip() if sentences and sentences[0].strip() else ""
        if not definition:
            continue
        return {"word": word, "part_of_speech": pos, "definition": definition,
                "url": link if link.startswith(MW_PREFIX) else ""}
    return None


def _why(e):
    """'HTTPError 403' / 'ConnectTimeout' — enough to tell a block from an outage."""
    status = getattr(getattr(e, "response", None), "status_code", None)
    return f"{type(e).__name__} {status}" if status else type(e).__name__


def get_data(d):
    """Returns {word, part_of_speech, definition, url} or None."""
    try:
        data = _from_rss(d)
        if data:
            return data
        # not an error: the feed only lists the last 10 days
    except Exception as e:
        print(f"word: RSS failed ({_why(e)}); trying the per-date page", file=sys.stderr)
    try:
        data = _from_archive_page(d)
        if not data:
            print("word: the per-date page gave nothing usable", file=sys.stderr)
        return data
    except Exception as e:
        print(f"word: per-date page failed ({_why(e)})", file=sys.stderr)
        return None


def format_text(data):
    if not data:
        return None
    word = data["word"].upper()
    pos = f" ({data['part_of_speech']})" if data.get("part_of_speech") else ""
    return f"📖 WORD OF THE DAY\n{word}{pos} — {data['definition']}"
