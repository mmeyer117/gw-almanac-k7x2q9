# Changelog

## v2.11 — 2026-12-25

Speed, upkeep and one correctness fix. On an ordinary day the report reads
exactly as before.

- **Stats and Search ask for 8 files, not 224.** Every report is now also
  published in one file per month (`docs/data/months/YYYY-MM.json`), rebuilt
  from the day files by `rebuild_index()`. Stats and Search load the month
  files, and fall back to single days only where a month file is missing.
  The day view still reads the small day file. Once Stats or Search has
  been opened, the whole archive can be read with no connection. The
  publish job's file check allows the new path.
- **No cache version to bump.** The service worker served the site's own
  files from a numbered cache (`ga-v10`), so a change reached nobody until
  that number was changed by hand. It now asks the network first and keeps
  every answer; the kept copy is used when the network is down, answers
  with an error, or takes longer than three seconds. A change to the site
  reaches readers on their next visit.
- **Doubleheaders.** Only the last game of a doubleheader was reported, and
  the season record in Stats missed the other one. Every finished game is
  now reported (`Yesterday: L 3-4, L 2-10 vs. Brewers`), the calendar shows
  one dot per game, and the three 2026 doubleheaders already in the archive
  have had their first game added (Cardinals: 119 games counted, was 116).
  The earlier game sits under a new key, `yesterday_also`, which is only
  present on such days.
- **Tests.** `tests/` checks the parsers against saved samples, the publish
  step, the rule for when a morning's report may be published, and the
  site's own files: everything the page and the offline shell name exists,
  the page's policy and code name no outside host, and the month files say
  what the day files say. No network, well under a second. They run on
  every pull request and every push of code (`.github/workflows/tests.yml`),
  apart from the daily report, which they can neither stop nor delay.
- Today's report was requested twice on every page load, once by the day
  view and once by the masthead scenery. The two now share one request.
- The scripts that rewrite day files go through one writer, and
  `resync_personas.py` rebuilds the index and month files as well.
- Looked at and left alone: asking ESPN's scoreboard for a range of dates
  in one request. It answers a range with HTTP 400, so it stays one
  request per day.

## v2.10 — 2026-12-24

Privacy follow-ups to the v2.9 review. No change to the report format or
to how the page looks.

- **Fonts are served by the site.** Fraunces, Source Serif 4 and JetBrains
  Mono used to be fetched from Google Fonts, which told Google the address
  of every reader. The same font files now live in `docs/fonts/` (Latin and
  Latin-Extended cuts, with their licence in `OFL.txt`), and the page's
  Content-Security-Policy allows this origin only. A character outside
  those cuts (Greek, Cyrillic, Vietnamese) falls back to the device's own
  serif; no published report contains one.
- **No secrets.** The unused `PRIVATE_CONFIG_JSON` repository secret is
  deleted, and `src/config.py` no longer reads that environment variable:
  the private overlay comes from `config/private.local.json` or not at all.
- Issues and Wiki are turned off on the repository (nothing used them, and
  both are places where a stray comment would be public).
- Service-worker cache `ga-v10`; the Latin font files are part of the
  offline shell.

## v2.9 — 2026-12-24

Fixes and hardening from a full code review. No change to the report format.

### Fixes
- **Word of the Day**: every report since September had silently come from
  the RSS fallback, for two reasons. Merriam-Webster redesigned its per-date
  page (the parser now reads the new layout, keeps the old as a second try,
  and only accepts the page for the date asked for), and that page answers
  GitHub's runners with 403. The second is the site's decision and is not
  worked around: the RSS feed is now the first source, the page is used for
  dates the feed no longer lists (backfill and repair, from a home
  connection), and a failing source is reported on stderr with its status.
- **Arrow keys** no longer change the day while typing in the chat-names
  panel or using the Theme/Motion pickers (typed names were being lost).
- **Spotlight**: regenerating a past day (`main.py --date`) rewound
  `state.json`, and the next live run could then announce a different
  spotlight mid-week. The published archive now decides (a week that
  already names a spotlight keeps it) and `state.json` only moves forward.
  `--no-publish` no longer writes `state.json` either.
- **Sports**: a knockout game level after extra time is a win or loss on
  penalties ("W 1-1 (PK)"), not a draw; postponed and canceled games are no
  longer announced as the next game.
- **History**: the tragedy filter's word stems never matched ("assassinated",
  "executed", "kills", "died" all got through); BC years read "44 BC"
  instead of "-44".
- **Quotes**: `{{w|Name}}` links keep their words; footnotes, leftover HTML
  tags and entities are cleaned.
- **Site**: a slow answer for one view can no longer overwrite the view the
  reader has moved on to; the archive no longer breaks with zero reports;
  Stats "fair share" follows the roster size.
- `backfill.py` skips days that already have a report unless `--overwrite`
  (it used to replace live-captured sections), and scripts ignore stray
  files in the reports folder.

### Reliability (the 8:45 AM deadline)
- Every outside request goes through `src/net.py`: a timeout, one retry, and
  a per-host breaker. Feeds were previously fetched by feedparser with no
  timeout at all, so one stalled feed could hang the run.
- A live run that gets fewer than two of the four outside sources back
  stops **without publishing** (exit code 2), so the day's later attempts
  try again instead of being blocked by a near-empty report. Missing
  sections show as a warning on the run page.
- `workflow_dispatch` is deduped like the crons; regenerating a published
  day needs `force`. An outside scheduler can therefore call more than once
  a morning. A `dry_run` input runs both jobs in full and pushes nothing.
  Jobs have time limits.

### Security
- Workflow split in two: the job that runs third-party packages has a
  read-only token; the job that can write runs none of them and commits
  only plain JSON at the expected report paths.
- Dependencies locked to exact versions with file hashes and installed as
  wheels only; actions pinned to commits; Dependabot config added.
- Content-Security-Policy on the page (own scripts only). `esc()` now also
  covers single quotes and is applied to every value from a data file; the
  word link may only point at merriam-webster.com.
- Quote and history text from publicly editable pages is dropped if it
  contains a link or is implausibly long.
- Service worker no longer caches error responses; saved reports live in
  their own cache and survive version bumps. Service worker -> ga-v9.
- Wayback fetches go straight to https and only to web.archive.org.
- A Telegram failure no longer prints the request URL (which holds the bot
  token).
- `make_brand_assets.py` walks the whole JPEG (metadata between scans, and
  anything appended after the picture, is removed), refuses damaged files,
  and stops if the folder holds a non-JPEG it cannot clean.
- `.gitignore` covers `.env*`, `*.local.json` and local tool settings.

## v2.8 — 2026-12-19

- **Year-round masthead themes** (replaces the December-only dressing in
  `docs/js/seasonal.js`). The calendar picks one, using the same calendar
  as the sister dashboard: Christmas (Dec 1–26), New Year (Dec 31–Jan 1),
  Valentine's (Feb 11–14), St. Patrick's (Mar 14–17), Fourth of July
  (Jul 1–4), Halloween (Oct 18–31), Thanksgiving (the week before through
  the day after), otherwise the season. Each has something drifting inside
  the dark masthead only (snow, hearts, clover, petals, fireflies,
  fireworks, leaves, bats); holidays also get a trim under it (bulbs or
  bunting) and a one-line greeting on the day.
- **Any-time themes** by choice: Deep space, Rainy city, Fireside, Under
  the sea.
- **Game day**: when today's report shows a St. Louis team playing today,
  pennants in that team's colors hang under the masthead (holiday trim
  takes precedence). The morning after a win, one short burst of
  team-colored fireworks on the first visit.
- **Theme and Motion pickers** at the bottom of every page (Follow the
  calendar / any theme / Plain; Off / Calm / Normal / Lively), remembered
  per device. `?theme=<name>` previews a theme. Reduced-motion devices
  get a still picture.
- Fix: snow vanished after any resize (canvas state reset). Service
  worker -> ga-v8.

## v2.7 — 2026-12-19

- **New logo and favicon.** Header shows the logo (recolored for the dark
  masthead) at the left of the split-flap date; favicon and home-screen
  icons use the arch-and-note mark. Built by
  `scripts/make_brand_assets.py` from `assets/brand/`.
- **Holiday dressing** (`docs/js/seasonal.js`, `docs/css/seasonal.css`):
  Dec 1 through Jan 1 by the reader's clock, snow falls inside the dark
  masthead, a strand of retro bulbs hangs under it, and one line counts
  down to Christmas, then the new year. Respects reduced-motion; an
  on/off switch at the bottom of every page is remembered per device;
  `?holiday=1` previews it out of season. Outside the window it does
  nothing.
- **Privacy hardening after a full review**:
  - Images: the build script now strips every embedded metadata block
    (EXIF, XMP, content credentials) from source art before it can be
    committed; generated icons carry none.
  - CI: the workflow no longer receives any private config and runs with
    `--quiet`, so report text is never written to the public Actions log
    (`main.py` also forces quiet whenever it detects it is running in CI).
  - Site sends no referrer to outside services or links.
  - Docs trimmed so they describe the persona roster only as arbitrary
    code names.
- Service worker -> ga-v6.

## v2.6 — 2026-11-17

- **Playoff games**: ESPN team schedules omit the postseason (City SC's
  first-round series vs. LAFC was invisible). The league scoreboard is now
  checked for yesterday through the 7-day window on every run; rebuild/
  backfill scan the scoreboard across their whole date range.
- **Preseason/spring training excluded** from reports and records (the
  scoreboard scan had surfaced four September Blues exhibitions).
- **Unconfirmed kickoff times** (ESPN `timeValid: false`, e.g. an
  if-necessary Game 3) display as "time TBD" instead of a placeholder time.

## v2.5 — 2026-11-16

- **Next game only within 7 days** (all teams): offseason teams stay hidden
  instead of advertising games months away.
- **Fix: Cardinals results vanished after Aug 4.** ESPN's default schedule
  jumps to the next season early; seasons are now requested explicitly
  (this year + next). New `scripts/rebuild_sports.py` recomputed the sports
  section in all reports — Cardinals archive now covers the full season
  through Sept 27.
- **Blues (and City SC) results on the site**: per-team results cards on
  Stats (hockey record as W-L-OTL, soccer W-L-D), one calendar dot per
  team that played. OT/shootout results tagged "(OT)"/"(SO)" in the day
  view and chat text. `index.json` gains `team_badges`; legacy `badges`
  kept for cached clients. Service worker -> ga-v3.

## v2.4 — 2026-06-12

- Schedule hardened around the user's hard deadline (report ready by
  8:45 AM CT): four cron attempts an hour apart (10:20-13:20 UTC =
  5:20-8:20 AM CT summer / 4:20-7:20 winter), guard window widened to
  4:00-11:59 CT, dedupe unchanged (first attempt to land publishes,
  the rest no-op).

## v2.3 — 2026-06-12

- **Fix: morning run never fired.** GitHub's top-of-hour cron slots are
  congested (the 13:00 UTC schedule was dropped entirely on 06-12, and a
  06-11 cron arrived 3.5 h late only for the strict hour==08 guard to
  skip it). Crons moved to 12:50/13:50 UTC (~7:50 AM CT), the guard now
  accepts a 7:45–11:59 CT window, and a dedupe check (today's report file
  already committed?) guarantees at most one publish per day. Runner also
  rebases before pushing to avoid race failures.

## v2.2 — 2026-06-11

- Persona roster updated; reports/state/index resynced.
- Schedule moved **9:00 → 8:00 AM Central** (crons now 13:00/14:00 UTC,
  guard hour 08) so the report is ready before anyone wants to share it.

## v2.1 — 2026-06-10 (decision round)

- **Persona roster replaced.** All 30 published reports and state.json
  resynced via new `scripts/resync_personas.py` (pure-local, no API calls).
- **📋 Copy for chat** button on every day view (`docs/js/share.js`):
  rebuilds the exact iMessage-formatted text from the day's JSON in the
  browser. Optional "⚙ chat names" panel maps personas to real display
  names via localStorage only — nothing private is transmitted, stored
  server-side, or committed. Verified byte-equivalent with the Python
  renderer. Telegram remains optional/dormant.
- `index.json` now carries the persona roster for the settings panel;
  service worker bumped to ga-v2.
- DECISIONS.md Part 2 updated: persona/site-name/hosting/Telegram/facts/
  char-limit decisions logged, Cloudflare Pages trade-offs recorded.

## v2 — 2026-06-10 (this session)

Full build-out from the v1 scaffold: pipeline fixes, privacy model, 30-day
backfill, static site, and GitHub automation.

### Pipeline fixes (all verified against live APIs)
- **ESPN MLB endpoint**: `sports/mlb/...` returns HTTP 400 → corrected to
  `sports/baseball/mlb/...` (NHL likewise `sports/hockey/nhl`).
- **City SC team id**: v1's `17012` returns HTTP 500 → correct id is `21812`
  (verified via the MLS team directory endpoint).
- **Game status**: lives at `competitions[0].status`, not `event.status`
  (v1 found 0 completed games because of this).
- **Scores**: schedule endpoint returns objects (`{value, displayValue}`),
  not strings; both shapes now handled, plus the `winner` flag and soccer
  draws (`D 1-1`).
- **Soccer fixtures**: team schedule endpoint returns past results only;
  upcoming games need a second call with `?fixture=true`.
- **Wikiquote parser**: v1's main-page tilde scraping found nothing
  (confirmed broken). Replaced with the per-date subpage
  (`Wikiquote:Quote of the day/June 10, 2026`) via the MediaWiki API —
  structured `|quote=`/`|author=` wikitext params, works for any date.
- **Word of the Day**: primary source is now the per-date archive page
  (`merriam-webster.com/word-of-the-day/YYYY-MM-DD`, works for today and
  past dates); RSS is the fallback.
- **Windows fixes**: `strftime %-d/%-I` (POSIX-only) replaced with a
  cross-platform formatter; stdout reconfigured to UTF-8 (cp1252 consoles
  crash on emoji).
- **Backdated "next game"**: a since-completed game on/after a backdated
  report date is still that morning's "next game" (was showing a game
  weeks later).
- **Spotlight**: v1 built a seeded RNG but accidentally used the global
  `random.choice` — rewritten with a pure, week-seeded pick that excludes
  the previous week's persona.

### New
- **Privacy model**: repo/state/published JSON carry persona names only;
  real names + private header come from gitignored `config/private.local.json`
  or the `PRIVATE_CONFIG_JSON` Actions secret (see DECISIONS.md #5).
- **Structured output**: every run writes `docs/data/reports/YYYY-MM-DD.json`
  and rebuilds `docs/data/index.json` (dates + Cardinals W/L badges).
- **Sports facts dataset**: 5 placeholders → 135 sport-tagged entries
  (37 date-keyed + 98 general, rotation can't repeat on consecutive days).
  Skip-listed facts removed (incl. v1's Don Larsen placeholder).
- **Backfill**: `scripts/backfill.py` regenerates any date range from real
  historical sources (MW archive, Wikiquote per-date pages, ESPN season
  schedules, Wayback Machine market snapshots). 2026-05-12 → 2026-06-10
  generated; `scripts/repair_missing.py` retries rate-limited gaps.
- **Telegram delivery**: `src/delivery.py`, used automatically when
  `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` are set.
- **Static site** under `docs/` (vanilla, no build step): Today view with
  split-flap date board and swipe day navigation, Archive calendar with
  Cardinals W/L dots + full-text search + `#/day/...` permalinks (legacy
  `?date=` redirects), Stats view (Chart.js vendored: song tally, spotlight
  wheel, era histogram, sport mix; word wall, quote roster, results strip),
  reading-streak chip, PWA manifest + icons + minimal service worker,
  `robots.txt` + `noindex`.
- **GitHub Actions** `daily.yml`: dual cron (14:00/15:00 UTC) with a
  9-AM-Central guard (DST-safe), publishes data, commits, sends Telegram.

### Changed
- `pytz` and `python-dateutil` dropped; stdlib `zoneinfo` (+`tzdata`) instead.
- Song/history picks are now date-seeded rather than OS-random so a re-run
  of the same day can never announce different results (see DECISIONS.md #6).
- History section softly de-prioritizes mass-casualty events when
  alternatives exist for the date (see DECISIONS.md #9).
- Home games render as `vs. Opponent` (was bare opponent name).

## v1 — Session 1 (prior)
Initial scaffold: section modules, offline-testable sections, placeholder
facts. Live-API sections coded but untested (several breakages listed above).
