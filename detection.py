import joblib
import pandas as pd

MODEL_PATH = "models/isolation_forest.joblib"
RETURN_DAYS = [1, 3, 7]
ZSCORE_WINDOW = 365
MIN_ROWS = ZSCORE_WINDOW + max(RETURN_DAYS) + 1


def add_features(df):
    if len(df) < MIN_ROWS:
        raise ValueError(f"Need at least {MIN_ROWS} rows, got {len(df)}")

    df = df.copy()
    for days in RETURN_DAYS:
        df[f"return_{days}d"] = (df["price_usd"] / df["price_usd"].shift(days) - 1) * 100

    for days in RETURN_DAYS:
        column = f"return_{days}d"
        past_returns = df[column].shift(1)
        rolling = past_returns.rolling(ZSCORE_WINDOW, min_periods=ZSCORE_WINDOW)
        df[f"{column}_z"] = (df[column] - rolling.mean()) / rolling.std().replace(0, float("nan"))

    return df


def load_model(path=MODEL_PATH):
    bundle = joblib.load(path)
    return bundle["model"], bundle["feature_columns"], bundle["threshold"]


def score(df, model, feature_columns, threshold):
    df = df.dropna(subset=feature_columns).copy()
    df["anomaly_score"] = -model.score_samples(df[feature_columns])
    df["is_anomaly"] = df["anomaly_score"] >= threshold
    return df


def find_episodes(scored):
    scored = scored.reset_index(drop=True)
    flagged = scored.index[scored["is_anomaly"]]
    if flagged.empty:
        return []

    dates = scored.loc[flagged, "date"]
    group_ids = dates.diff().dt.days.ne(1).cumsum()

    episodes = []
    for _, group in dates.groupby(group_ids):
        start_idx, end_idx = group.index[0], group.index[-1]
        base_price = scored["price_usd"].iloc[max(start_idx - 1, 0)]
        movement_pct = (scored["price_usd"].iloc[end_idx] / base_price - 1) * 100
        episodes.append({
            "start_date": scored["date"].iloc[start_idx].strftime("%Y-%m-%d"),
            "end_date": scored["date"].iloc[end_idx].strftime("%Y-%m-%d"),
            "direction": "up" if movement_pct > 0 else "down",
            "movement_pct": round(float(movement_pct), 2),
            "max_score": round(float(scored["anomaly_score"].iloc[start_idx:end_idx + 1].max()), 3),
            "flagged_days": int(end_idx - start_idx + 1),
        })
    return episodes


def detect(prices):
    model, feature_columns, threshold = load_model()
    scored = score(add_features(prices), model, feature_columns, threshold)
    return find_episodes(scored), scored


if __name__ == "__main__":
    import db

    episodes, scored = detect(db.load_price_history())
    print(scored[["date", "price_usd", "anomaly_score", "is_anomaly"]].tail(10))
    print(f"scored {scored['date'].min():%Y-%m-%d} to {scored['date'].max():%Y-%m-%d}")
    for episode in episodes:
        print(episode)
