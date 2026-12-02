# btc-radar
Detects major BTC price anomalies and uses RAG to surface candidate news context.


https://github.com/user-attachments/assets/0d3cec0c-b81b-438e-9bca-6af84205f24e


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

## Scheduling

`run_daily.py` is meant to run once a day. It only sends a Telegram message when a new episode is detected or a step fails.

### macOS (launchd)

1. Copy the template and replace `/path/to/btc-radar` and `YOUR_USER` with your own paths:
   ```bash
   cp deploy/com.btcradar.daily.plist.example ~/Library/LaunchAgents/com.btcradar.daily.plist
   ```
2. Load it:
   ```bash
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.btcradar.daily.plist
   ```
3. Trigger a test run and check the log:
   ```bash
   launchctl kickstart gui/$(id -u)/com.btcradar.daily
   tail -20 ~/Library/Logs/btc-radar.log
   ```

It runs daily at 12:00. If the Mac is asleep, it runs on wake; if it is shut down, that day is skipped and the next run catches up. To stop it:

```bash
launchctl bootout gui/$(id -u)/com.btcradar.daily
```

If the log shows `Operation not permitted`, the project folder is protected by macOS privacy settings (for example inside `~/Documents`). Grant Full Disk Access to the venv's Python or move the project elsewhere.

### Other options

To run without a machine that stays on, a scheduled GitHub Actions workflow is an option. It would need the `.env` values stored as repository secrets and the model file committed.

## Research

- `eda.ipynb`: EDA, Isolation Forest training, threshold calibration against `evaluation/` episodes.
- Planned: supervised classification of price features as major episode vs ordinary.
