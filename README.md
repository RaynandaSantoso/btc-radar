# btc-radar
Detects major BTC price anomalies and uses RAG to surface candidate news context.


https://github.com/user-attachments/assets/0d3cec0c-b81b-438e-9bca-6af84205f24e

## How it works

```mermaid
flowchart LR
    A[FRED daily BTC price] --> B[(Supabase)]
    B --> C["Isolation Forest<br/>score ≥ 0.57"]
    C -->|new episode| D["News search + LLM<br/>cited explanation"]
    D --> E[Telegram alert]
```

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

## Model and evaluation

**Data:** daily BTC close from FRED ([CBBTCUSD](https://fred.stlouisfed.org/series/CBBTCUSD)) from 2015-01-19, with one missing day (2020-09-04) filled by linear interpolation.

**Features:** 1-, 3- and 7-day returns, each converted to a z-score against the previous 365 days, so a move is judged relative to recent volatility rather than in absolute percent.

**Model:** an unsupervised Isolation Forest (200 trees). Consecutive flagged days are grouped into one episode.

| Split | Period | Days | Used for |
|---|---|---|---|
| Train | Feb 2015 – Dec 2022 | 2,867 | Fitting the Isolation Forest |
| Validation | Jan 2023 – Dec 2024 | 731 | Choosing the threshold against 12 hand-labelled major moves |
| Test | Jan 2025 – Oct 2026 | 666 | Checking alerts on data not used for any choice |

### Choosing the threshold

The 12 validation moves were picked by hand from the 2023–2024 price chart (rallies and crashes of roughly 10–35%), saved in `evaluation/validation_selected_episodes.csv`. Candidate thresholds came from the percentiles of the validation anomaly scores:

| Threshold | Validation percentile | Labelled moves caught | Flagged days |
|---|---|---|---|
| 0.65 | ~99th | 6 / 12 | 10 |
| 0.60 | ~97th | 9 / 12 | 24 |
| **0.57** | **~95th** | **12 / 12** | **38** |

0.57 is the lowest threshold that catches every labelled move while flagging about 5% of days.

### Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/results-dark.png">
  <img alt="BTC price 2023 to 2026 with flagged days marked in orange and hand-labelled validation moves shaded in blue" src="assets/results-light.png">
</picture>

- **Validation (2023–2024):** caught **12 of 12** labelled moves. 23 alert episodes in total: 18 fall inside a labelled move and 5 fall outside one (2023-02-15, 2024-01-12, 2024-03-16, 2024-03-19 to 20, 2024-04-13).
- **Test (2025 – Oct 2026):** **15 alert episodes** (31 flagged days). Each was reviewed by hand against the price chart, and all 15 were judged moves worth an alert (`evaluation/test_episodes.csv`).

Full analysis is in `eda.ipynb`. Planned next: a supervised classifier trained on labelled episodes.
