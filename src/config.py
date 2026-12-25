"""Configuration: public personas + optional private overlay.

Privacy model:
- The repo, committed state.json, and all published site JSON contain ONLY
  persona names and the public site name. No real names, no group name.
- Real names and the private chat header come from one place only:
  config/private.local.json (gitignored, local machine only). There is no
  environment variable or CI secret that can supply them.
- If that file is absent, everything still works — output just uses personas.
  That is the normal state in CI: Actions logs are public, so the runner has
  no private config and never prints the rendered text.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERSONAS_PATH = os.path.join(ROOT, "config", "personas.json")
PRIVATE_PATH = os.path.join(ROOT, "config", "private.local.json")
STATE_PATH = os.path.join(ROOT, "state.json")
DOCS_DATA_DIR = os.path.join(ROOT, "docs", "data")
REPORTS_DIR = os.path.join(DOCS_DATA_DIR, "reports")
MONTHS_DIR = os.path.join(DOCS_DATA_DIR, "months")
MESSAGES_DIR = os.path.join(ROOT, "messages")

SITE_NAME = "The Gateway Almanac"
DEFAULT_HEADER = "🗞️ THE GATEWAY ALMANAC"
CHAR_LIMIT = 2500

USER_AGENT = "GatewayAlmanac/2.0 (personal daily digest)"


def load_personas():
    with open(PERSONAS_PATH, encoding="utf-8") as f:
        return json.load(f)["personas"]


def load_private():
    if os.path.exists(PRIVATE_PATH):
        try:
            with open(PRIVATE_PATH, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def get_header(private=None):
    private = load_private() if private is None else private
    return private.get("header", DEFAULT_HEADER)


def get_name_map(private=None):
    """persona -> display name. Identity mapping when no private config."""
    private = load_private() if private is None else private
    personas = load_personas()
    real = private.get("real_names", {})
    return {p: real.get(p, p) for p in personas}
