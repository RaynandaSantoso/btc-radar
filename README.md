# btc-radar
Detects major BTC price anomalies and uses RAG to surface candidate news context.

## Daily flow

`python run_daily.py` runs every step in order:

1. **fetch_data.py** pulls daily prices from FRED ([CBBTCUSD](https://fred.stlouisfed.org/series/CBBTCUSD)).
2. **detection.py** builds 1/3/7-day return z-scores, scores them with the Isolation Forest in `models/isolation_forest.joblib`, and groups flagged days into episodes.
3. **explain.py** searches news for each new episode and asks an LLM for a cited explanation.
4. **notify.py** sends the result to Telegram.

**db.py** holds all Supabase access (`btc_daily_prices` and `btc_episodes`).

`python run_daily.py --dry-run` prints explanations instead of sending them.

## Setup

1. `pip install -r requirements.txt`
2. Create `.env` with `SUPABASE_URL`, `SUPABASE_KEY`, `FRED_API_KEY`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
3. Run `sql/btc_episodes.sql` in the Supabase SQL editor.
4. Train and save the model from `eda.ipynb`.

## Research

- `eda.ipynb`: EDA, Isolation Forest training, threshold calibration against `evaluation/` episodes.
- Planned: supervised classification of price features as major episode vs ordinary.
