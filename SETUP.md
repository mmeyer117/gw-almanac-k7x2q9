# Setup — from this machine to a live site

Everything below is one-time. Total ~15 minutes.

## 0. Privacy preflight (already done, know about it)

- `config/private.local.json` is **gitignored** — it holds the real-name
  mapping and your private chat header. Never commit it.
- Git history was rebuilt before first push so no commit contains private
  names. A `local-history` branch (if present) preserves the original
  development history **locally** — never push that branch.
- Verify any time (substitute the private words you care about):
  `git grep -I -iE "<groupname>|<realname>" $(git rev-list --all) -- .`
  — should print nothing.

## 1. GitHub login + repo

```powershell
gh auth login                  # browser flow, pick HTTPS
cd <your local project folder>
gh repo create gw-almanac-k7x2q9 --public --source . --push
```

Pick your own repo name (DECISIONS.md #3 discusses obscurity). Push only
`main`.

## 2. GitHub Pages

Repo → Settings → Pages → "Deploy from a branch" → branch `main`,
folder `/docs` → Save. The site appears at
`https://<username>.github.io/<repo>/` within a couple of minutes.

## 3. Secrets: none needed

The workflow needs no secrets. It only ever knows persona names, and it runs
with `--quiet` so the report text never lands in the (public) Actions log.
Real display names are applied in the reader's own browser by the site's
"chat names" panel.

## 4. Telegram (optional, currently off)

`src/delivery.py` can send the text to a Telegram bot, but the workflow does
not use it. To turn it on you would add `TELEGRAM_BOT_TOKEN` and
`TELEGRAM_CHAT_ID` as repository secrets, pass them to the "Generate
today's report" step as environment variables, and drop `--no-telegram` —
while **keeping `--quiet`**, so the text is never printed to the public
log. A message sent from the workflow carries persona names: the private
config is read from `config/private.local.json` only, so a send with real
display names has to run from the maintainer's machine.

## 5. First run

Repo → Actions → "Daily report" → **Run workflow** (manual runs bypass the
time gate). Confirm: a new commit lands with
`docs/data/reports/<today>.json`, and the site shows today.

A manual run publishes only if today has no report yet. To regenerate a
day that is already published, tick **force** in the Run workflow box (or
pass `-f force=true` to `gh workflow run`).

To test the workflow without changing the site, tick **dry_run**: both jobs
run in full (install, generate, hand-over, checks, commit) and the commit
is simply not pushed. Do this after any change to the workflow, the
requirements, or a merged Dependabot update.

From then on it publishes early morning daily: four cron attempts an hour
apart (5:20-8:20 AM CT summer / 4:20-7:20 winter), whichever fires first
wins, and the guard dedupes to exactly one publish per day. GitHub cron
drift is tolerated until noon CT. Hard requirement: report ready by
8:45 AM CT.

GitHub's own cron has been arriving hours late, so in practice the deadline
is met by an outside scheduler calling `workflow_dispatch`. Because those
calls are deduped like the crons, the scheduler can safely call two or
three times a morning (say 6:00, 6:40, 7:20): the first one publishes, the
rest do nothing, and one failed call no longer costs the day.

If most of the outside sources fail at once the run stops without
publishing (it shows red and GitHub emails you); the next attempt tries
again. A run that publishes with a section missing shows a warning on its
summary page.

## 6. Local development

```powershell
venv\Scripts\python src\main.py --no-publish      # preview today without writing
venv\Scripts\python src\main.py                   # full local run (writes JSON + messages\today.txt)
venv\Scripts\python scripts\backfill.py 2026-05-12 2026-06-10
python -m http.server 4173 --directory docs       # local site preview
venv\Scripts\python -m unittest discover -s tests  # the tests: run before pushing
```

`messages\today.txt` (real names) is gitignored; copy from there if you ran
locally, or use the site's Copy for chat button.

A change to the site (anything in `docs/` but the data) needs nothing beyond
the commit: readers get the new files on their next visit, and there is no
cache number to bump. A file that is added or renamed should be listed in
`SHELL` in `docs/sw.js` so that it is kept for offline use; the tests check
that list against what the page loads.

`pip install -r requirements.txt` installs the exact locked versions and
checks every file's hash. To change or update a package, edit
`requirements.in` and rebuild the lock (`pip install pip-tools` once):

```powershell
pip-compile --generate-hashes --output-file=requirements.txt requirements.in
```

## 7. Adding or replacing images

Put source art in `assets/brand/` and run
`venv\Scripts\python scripts\make_brand_assets.py`. It strips every embedded
metadata block (EXIF, XMP, content credentials) from the sources before
anything is committed, and the icons it writes carry no metadata at all.
Never commit an image that hasn't been through it. It needs Pillow
(`pip install -r requirements-dev.txt`) and only accepts JPEG sources: any
other file in `assets/brand/` stops it.
