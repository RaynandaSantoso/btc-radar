import os
from datetime import date, timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(".env")

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
SERIES_ID = "CBBTCUSD"
OVERLAP_DAYS = 7


def fetch_prices_from_fred(start_date):
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        raise RuntimeError("Set FRED_API_KEY in .env")
    params = {
        "api_key": api_key,
        "series_id": SERIES_ID,
        "file_type": "json",
        "observation_start": str(start_date),
    }
    response = requests.get(FRED_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()["observations"]


def validate_prices(observations):
    df = pd.DataFrame(observations, columns=["date", "value"])
    df = df.rename(columns={"value": "price_usd"})
    df["price_usd"] = pd.to_numeric(df["price_usd"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="raise")
    df = df.dropna(subset=["price_usd"])
    df = df[df["price_usd"] > 0].copy()
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df


def fetch_new_prices(latest_date):
    start_date = date.fromisoformat(latest_date) - timedelta(days=OVERLAP_DAYS)
    return validate_prices(fetch_prices_from_fred(start_date)), start_date


if __name__ == "__main__":
    import db

    df, start_date = fetch_new_prices(db.get_latest_price_date())
    print(f"upserted {db.save_prices(df)} rows, from: {start_date}")
