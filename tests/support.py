"""Shared by every test: makes src/ importable, reads the saved samples, and
stands in for the network.

No test talks to the outside world. Each one hands the parser a saved sample
(tests/fixtures/) in place of the live answer. The samples are written for
these tests: they copy the *shape* of what each source sends (tag names,
attributes, JSON keys, checked against the real thing on 2026-12-25) with
made-up content, so nothing here is anybody else's text.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

sys.path.insert(0, os.path.join(ROOT, "src"))

import net  # noqa: E402


def _refuse():
    raise AssertionError("a test tried to use the network: patch net.get / net.get_json")


# Belt and braces: even a test that forgets to patch can't reach a server.
net._get_session = _refuse


def fixture_bytes(name):
    with open(os.path.join(FIXTURES, name), "rb") as f:
        return f.read()


def fixture_text(name):
    return fixture_bytes(name).decode("utf-8")


def fixture_json(name):
    return json.loads(fixture_text(name))


def read(*parts):
    """A file of the repo, as text."""
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class FakeResponse:
    """The few things the code reads off a requests.Response."""

    def __init__(self, body=b"", url="https://example.invalid/", status=200):
        self.content = body if isinstance(body, bytes) else body.encode("utf-8")
        self.url = url
        self.status_code = status

    @property
    def text(self):
        return self.content.decode("utf-8")

    def json(self):
        return json.loads(self.content)
