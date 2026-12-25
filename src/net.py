"""Shared HTTP access for every section.

One session (connections are reused), a timeout on every request, one quick
retry for transient failures, and a per-host breaker: once a source has
failed a few times in a row the rest of its requests are skipped, so a dead
source costs seconds rather than the morning deadline.
"""
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import USER_AGENT

TIMEOUT = (6, 20)          # seconds: connect, read
MAX_HOST_FAILURES = 3      # consecutive failures before a host is skipped

_session = None
_failures = {}


class HostUnavailable(requests.RequestException):
    """Raised without touching the network once a host keeps failing."""


def _get_session():
    global _session
    if _session is None:
        s = requests.Session()
        s.headers["User-Agent"] = USER_AGENT
        retry = Retry(
            total=2, connect=1, read=0, status=2,
            backoff_factor=0.8,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
            # A source asking us to wait an hour must not stall the run.
            respect_retry_after_header=False,
            raise_on_status=False,
        )
        s.mount("https://", HTTPAdapter(max_retries=retry))
        _session = s
    return _session


def _counts_against_host(exc):
    """Timeouts, connection errors, 429 and 5xx say the host is in trouble.
    Other 4xx answers (a page that doesn't exist) say nothing about it."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status is None or status == 429 or status >= 500


def get(url, params=None, timeout=TIMEOUT):
    """GET with the shared session; raises requests.RequestException on any
    failure, including a non-2xx answer."""
    host = urlsplit(url).hostname or ""
    if _failures.get(host, 0) >= MAX_HOST_FAILURES:
        raise HostUnavailable(f"{host}: skipped after repeated failures")
    try:
        resp = _get_session().get(url, params=params, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as exc:
        if _counts_against_host(exc):
            _failures[host] = _failures.get(host, 0) + 1
        raise
    _failures[host] = 0
    return resp


def get_json(url, params=None, timeout=TIMEOUT):
    return get(url, params=params, timeout=timeout).json()
