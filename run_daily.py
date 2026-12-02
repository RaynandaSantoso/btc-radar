import argparse
from datetime import timedelta

import db
from detection import detect
from explain import explain_episode
from fetch_data import fetch_new_prices
from notify import format_episode, notify_episode, notify_failure

RECENT_DAYS = 7


def seed_if_first_run(episodes, last_scored_date):
    if db.count_episodes() > 0:
        return
    cutoff = (last_scored_date - timedelta(days=RECENT_DAYS)).isoformat()
    old = [episode for episode in episodes if episode["end_date"] < cutoff]
    db.save_episodes(old, reported=True)
    print(f"first run: marked {len(old)} older episode(s) as already reported")


def report(episode, dry_run):
    result = explain_episode(episode)
    if dry_run:
        print(format_episode(episode, result["answer"]))
        return
    notify_episode(episode, result["answer"])
    db.mark_reported(episode["start_date"], result["answer"], result["sources"])


def main(dry_run=False):
    step = "fetch"
    try:
        prices, start_date = fetch_new_prices(db.get_latest_price_date())
        print(f"fetched {db.save_prices(prices)} rows from {start_date}")

        step = "detect"
        episodes, scored = detect(db.load_price_history())
        last_scored_date = scored["date"].max().date()
        print(f"scored up to {last_scored_date}, {len(episodes)} episode(s) in window")

        step = "save episodes"
        seed_if_first_run(episodes, last_scored_date)
        db.save_episodes(episodes)
        pending = db.get_unreported()
        print(f"{len(pending)} episode(s) to report")
    except Exception as error:
        notify_failure(step, error, send=not dry_run)
        raise

    failures = 0
    for episode in pending:
        try:
            report(episode, dry_run)
            action = "explained (dry run, not sent)" if dry_run else "reported"
            print(f"{action} {episode['start_date']} -> {episode['end_date']}")
        except Exception as error:
            failures += 1
            notify_failure(f"report {episode['start_date']}", error, send=not dry_run)
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    raise SystemExit(1 if main(dry_run=args.dry_run) else 0)
