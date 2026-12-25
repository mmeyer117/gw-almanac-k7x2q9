"""Guards for text that comes from publicly editable sources.

Wikiquote and Wikipedia can be edited by anyone, and whatever they say goes
onto the site and, pasted, into a group chat (where a URL becomes a tappable
link). The site escapes everything, so this is not about markup: it is about
not relaying a vandal's link or wall of text.
"""
import re

_LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|net|org|io|ru|xyz|info|biz|co)/", re.IGNORECASE)


def has_link(text):
    return bool(text) and bool(_LINK.search(text))


def acceptable(text, max_chars):
    """Non-empty, no link, and not absurdly long."""
    return isinstance(text, str) and bool(text.strip()) and len(text) <= max_chars and not has_link(text)
