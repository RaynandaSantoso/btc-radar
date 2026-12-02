import os
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd
from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(".env")

PRICES_TABLE = "btc_daily_prices"
EPISODES_TABLE = "btc_episodes"
EPISODE_FIELDS = ["start_date", "end_date", "direction", "movement_pct", "max_score", "flagged_days"]


@lru_cache(maxsize=1)
def get_client() -> Client:
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_KEY in .env")
    return create_client(url, key)


def get_latest_price_date():
    response = (
        get_client().table(PRICES_TABLE)
        .select("date")
        .order("date", desc=True)
        .limit(1)
        .execute()
    )
    return response.data[0]["date"] if response.data else None


def save_prices(df):
    rows = df.to_dict("records")
    if not rows:
        return 0
    get_client().table(PRICES_TABLE).upsert(rows, on_conflict="date").execute()
    return len(rows)


def load_price_history(n_rows=430):
    response = (
        get_client().table(PRICES_TABLE)
        .select("date", "price_usd")
        .order("date", desc=True)
        .limit(n_rows)
        .execute()
    )
    df = pd.DataFrame(response.data)
    df = df.sort_values("date").reset_index(drop=True)
    df["date"] = pd.to_datetime(df["date"], errors="raise")
    df["price_usd"] = pd.to_numeric(df["price_usd"], errors="raise")
    return df


def count_episodes():
    response = get_client().table(EPISODES_TABLE).select("start_date", count="exact").limit(1).execute()
    return response.count or 0


def save_episodes(episodes, reported=False):
    rows = [{field: episode[field] for field in EPISODE_FIELDS} for episode in episodes]
    if not rows:
        return 0
    if reported:
        now = datetime.now(timezone.utc).isoformat()
        rows = [{**row, "reported_at": now} for row in rows]
    get_client().table(EPISODES_TABLE).upsert(rows, on_conflict="start_date").execute()
    return len(rows)


def get_unreported():
    response = (
        get_client().table(EPISODES_TABLE)
        .select(",".join(EPISODE_FIELDS))
        .is_("reported_at", "null")
        .order("start_date")
        .execute()
    )
    return response.data


def mark_reported(start_date, explanation, sources):
    (
        get_client().table(EPISODES_TABLE)
        .update({
            "explanation": explanation,
            "sources": sources,
            "reported_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("start_date", start_date)
        .execute()
    )
