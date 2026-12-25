"""Daily report CLI.

    python src/main.py                     today: print + publish JSON (+ Telegram if configured)
    python src/main.py --date 2026-06-01   regenerate a specific day (archived sources)
    python src/main.py --no-publish        print only, write nothing
    python src/main.py --no-telegram       skip delivery even if configured
    python src/main.py --quiet             don't print the report text (forced in CI)
    python src/main.py --allow-partial     publish even if most outside sources failed

Exit code 2 = today's report was NOT published because most of the outside
sources returned nothing (it looks like a network problem, and publishing a
near-empty report would stop the day's later attempts from trying again).
"""
import argparse
import os
import sys
from datetime import date

# Make sibling modules importable regardless of invocation directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
import report as report_mod
from datefmt import now_ct
from delivery import send_telegram, telegram_configured
from publish import rebuild_index, write_report_json

# Sections that depend on somebody else's server. Sports is left out: no game
# yesterday and none this week is a normal, empty answer.
OUTSIDE_SECTIONS = ("word", "market", "quote", "history")
MIN_OUTSIDE_SECTIONS = 2


def note(level, message):
    """A line for the human reading the run. In GitHub Actions it becomes an
    annotation on the run page (level: 'warning' or 'error'). Never pass
    report text here: that log is public."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::{level}::{message}")
    else:
        print(f"{level.upper()}: {message}", file=sys.stderr)


def main():
    # Windows consoles default to cp1252, which can't print emoji
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Generate the daily report")
    parser.add_argument("--date", help="YYYY-MM-DD (default: today in CT)")
    parser.add_argument("--no-publish", action="store_true", help="don't write JSON/index")
    parser.add_argument("--no-telegram", action="store_true", help="don't send to Telegram")
    parser.add_argument("--quiet", action="store_true",
                        help="don't print the report text (always on in CI)")
    parser.add_argument("--allow-partial", action="store_true",
                        help="publish even when most outside sources returned nothing")
    args = parser.parse_args()

    # Actions logs on a public repo are public: the rendered text can carry
    # private display names, so it must never be printed there.
    quiet = args.quiet or os.environ.get("GITHUB_ACTIONS") == "true"

    today_ct = now_ct().date()
    report_date = date.fromisoformat(args.date) if args.date else today_ct
    live = report_date == today_ct

    # --no-publish promises to write nothing, and that includes state.json.
    rep = report_mod.build(report_date, live=live, persist_state=not args.no_publish)

    # A live run that got almost nothing back is a network problem, not a
    # quiet news day. Publishing it would also satisfy the once-a-day check
    # and stop the later attempts from trying again.
    got = [k for k in OUTSIDE_SECTIONS if rep["sections"].get(k) is not None]
    if live and len(got) < MIN_OUTSIDE_SECTIONS and not args.allow_partial:
        lost = [k for k in OUTSIDE_SECTIONS if k not in got]
        note("error", f"only {len(got)} of {len(OUTSIDE_SECTIONS)} outside sources answered "
                      f"(missing: {', '.join(lost)}); nothing was published. "
                      "Run again, or pass --allow-partial to publish anyway.")
        sys.exit(2)

    private = config.load_private()
    text = report_mod.render_text(rep, config.get_header(private), config.get_name_map(private))

    if quiet:
        print(f"report built for {rep['date']} ({len(text)} chars; text not printed)")
    else:
        print(text)
    warning = report_mod.length_warning(text)
    if warning:
        print(warning, file=sys.stderr)

    empty = [k for k, v in rep["sections"].items() if v is None]
    if empty:
        print(f"(sections omitted: {', '.join(empty)})", file=sys.stderr)
    lost = [k for k in OUTSIDE_SECTIONS if k in empty]
    if live and lost:
        note("warning", f"published without: {', '.join(lost)}")

    if not args.no_publish:
        path = write_report_json(rep)
        rebuild_index()
        print(f"published {os.path.relpath(path, config.ROOT)}", file=sys.stderr)

        os.makedirs(config.MESSAGES_DIR, exist_ok=True)
        msg_path = os.path.join(config.MESSAGES_DIR, "today.txt")
        with open(msg_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")

    if live and not args.no_telegram and telegram_configured():
        ok = send_telegram(text)
        print("telegram: sent" if ok else "telegram: FAILED", file=sys.stderr)


if __name__ == "__main__":
    main()
