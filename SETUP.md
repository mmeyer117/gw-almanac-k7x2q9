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
not use it. To turn it on you would add `TELEGRAM_BOT_TOKEN`,
`TELEGRAM_CHAT_ID` and the private config as repository secrets, pass them
to the "Generate today's report" step as environment variables, and drop
`--no-telegram` — while **keeping `--quiet`**, so the real-name text is sent
but never printed to the public log.

## 5. First run

Repo → Actions → "Daily report" → **Run workflow** (manual runs bypass the
time gate). Confirm: a new commit lands with
`docs/data/reports/<today>.json`, and the site shows today.

From then on it publishes early morning daily: four cron attempts an hour
apart (5:20-8:20 AM CT summer / 4:20-7:20 winter), whichever fires first
wins, and the guard dedupes to exactly one publish per day. GitHub cron
drift is tolerated until noon CT. Hard requirement: report ready by
8:45 AM CT — the redundancy exists to make a miss require four
independent cron failures.

## 6. Local development

```powershell
venv\Scripts\python src\main.py --no-publish      # preview today without writing
venv\Scripts\python src\main.py                   # full local run (writes JSON + messages\today.txt)
venv\Scripts\python scripts\backfill.py 2026-05-12 2026-06-10
python -m http.server 4173 --directory docs       # local site preview
```

`messages\today.txt` (real names) is gitignored; copy from there if you ran
locally, or use the site's Copy for chat button.

## 7. Adding or replacing images

Put source art in `assets/brand/` and run
`venv\Scripts\python scripts\make_brand_assets.py`. It strips every embedded
metadata block (EXIF, XMP, content credentials) from the sources before
anything is committed, and the icons it writes carry no metadata at all.
Never commit an image that hasn't been through it.
