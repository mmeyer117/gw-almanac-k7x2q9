# The Gateway Almanac

A small, fully deterministic daily almanac: a Python pipeline pulls verified
facts from public sources every morning, publishes a structured JSON snapshot
to a static site, and delivers a plain-text digest to a private chat.

No AI generates facts at runtime. Every section is API- or archive-backed:

| Section | Source |
|---|---|
| 📖 Word of the Day | Merriam-Webster RSS feed (per-date archive page for older dates) |
| 🏆 Sports Fact | Curated local JSON (135 reviewed entries, sport-tagged) |
| 🦁 St. Louis Sports | ESPN public JSON APIs — in-season teams only, never fabricated details |
| 📰 Market headline | WSJ/CNBC/MarketWatch RSS chain (Wayback Machine for backfill) |
| 💬 Quote of the Day | Wikiquote per-date QOTD pages via MediaWiki API |
| 📜 This Day in History | Wikipedia "On This Day" API |
| ⭐ Spotlight / 🎵 Song | Deterministic weekly/daily picks from a persona roster |

## Layout

```
src/                 pipeline (one module per section + report/publish/delivery)
                     net.py: every outside request (timeout, retry, per-host breaker)
scripts/             backfill.py (historical days), repair_missing.py
config/              personas.json (public) · private.local.json (gitignored)
docs/                the static site — GitHub Pages serves this directory
docs/data/reports/   one JSON per day (personas only, no private names)
docs/data/months/    the same reports, one file per month (what Stats and Search load)
docs/fonts/          the three typefaces, served by the site (licence: OFL.txt)
tests/               the tests: no network, saved samples in tests/fixtures/
.github/workflows/   daily.yml — early-morning Central, DST-safe, commits the day's data
                     tests.yml — runs tests/ on pull requests and pushes of code
requirements.in      what the pipeline imports
requirements.txt     the same, locked to exact versions with file hashes
state.json           weekly spotlight persistence (persona name only)
```

## Run locally

```powershell
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python src\main.py              # today: print + publish JSON
venv\Scripts\python src\main.py --date 2026-05-20   # regenerate a past day
venv\Scripts\python scripts\backfill.py 2026-05-12 2026-06-10   # fills missing days only
python -m http.server 4173 --directory docs  # then open http://localhost:4173
venv\Scripts\python -m unittest discover -s tests   # the tests (a second, no network)
```

On macOS/Linux swap `venv\Scripts\` for `venv/bin/`.

## Privacy model

The repo, the committed state, and all published JSON contain **persona names
only**. Real display names and the private chat header live exclusively in
`config/private.local.json` (gitignored) on the maintainer's machine. The
workflow is given no private config and never prints report text, because
Actions logs on a public repo are public. The repository holds no secrets,
and there is no way to hand real names to a runner. Images are stripped of
embedded metadata before they are committed.

A visit asks one host for files: the site's own. Scripts, styles, fonts and
data are all served from it, so no other company is told that someone
opened the page.

What the site does and does not do about search engines: the page itself
carries `noindex` and sends no referrer. That is all. `docs/robots.txt` has
no effect while the site lives under a repository path (crawlers only read
a robots file at the root of a host), the JSON under `docs/data/` cannot
carry `noindex`, and this repository is public. Treat everything in the
repo as public and findable; the privacy comes from it holding persona
names only.

## Security model

- The daily workflow is two jobs. *generate* runs the Python packages and
  reads the outside sources with a read-only token. *publish* holds the
  write token, runs none of that code, and commits only if what it was
  handed is plain JSON at the expected report paths.
- Python packages are locked to exact versions with file hashes
  (`requirements.txt`, built from `requirements.in`); actions are pinned to
  commits. Dependabot proposes updates monthly.
- The page may load files from its own origin and nowhere else: scripts,
  styles, fonts, images and data (Content-Security-Policy in
  `docs/index.html`). Every value from a data file is escaped.
- Text from publicly editable sources (Wikiquote, Wikipedia) is dropped if
  it contains a link or is implausibly long.

The site's **📋 Copy for chat** button produces the message-formatted text for
any day; the optional "chat names" panel substitutes real display names from
that browser's localStorage only — never transmitted or committed.

See [SETUP.md](SETUP.md) for deployment, [DECISIONS.md](DECISIONS.md) for
architecture decisions and open questions, [CHANGELOG.md](CHANGELOG.md) for
the change history.

## Cost

$0. GitHub Actions free tier (~2 min/day), GitHub Pages, public APIs.
