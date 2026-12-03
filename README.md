# Folio

Folio combines a local quantitative stock dashboard, a Telegram watchlist and alert bot, and an exploratory CPU PyTorch notebook. Analytics are descriptive and educational, not investment advice.

## Setup and run

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run src/dashboard.py
```

Open http://localhost:8501. The dashboard uses a light layout with ticker analytics and watchlist comparison tabs, adjusted OHLCV candles, moving averages, Bollinger bands, RSI, annualized volatility, drawdowns, normalized performance, daily-return correlations, news, and CSV export.

Run the Telegram bot separately:

```powershell
python -m src.bot
```

The bot supports `/watch TICKER [PCT]`, `/unwatch`, `/status`, `/summary`, `/check`, and plain-text tool requests. **Restart the existing bot manually after updating this code.** Installation and verification do not restart or stop it.

## Configuration and shared state

The dashboard loads the root `.env` using python-dotenv; the bot loads its environment when started. Configure `TELEGRAM_BOT_TOKEN` for the bot and optionally `GEMINI_API_KEY` for generated summaries. Both use `gemini-3.5-flash-lite`; absent keys, API errors, and empty AI responses fall back to descriptive rules. Briefings use computed metrics and supplied headlines only.

Optionally set `DASHBOARD_CHAT_ID` to an integer in your environment or `.env`. Otherwise the dashboard selects the first chat in `watchlist` by insertion order, or chat `0` if none exists. Telegram and the dashboard share `data/folio_agent.db`, including the existing `chat_id`, `ticker`, `threshold_pct` schema. Dashboard add, remove, and threshold changes use storage's helpers and are visible to the bot on its next scan. Empty watchlists display SPY, NVDA, ORCL, GOOGL, and AMD as temporary defaults; they are never persisted automatically. Adding SPY as a comparison benchmark also does not persist it.

Keep the working directory at the repository root, matching storage's relative database path. The dashboard creates the `price_history` cache table on first use. Its SQLite connections use a ten-second timeout and WAL; storage's existing helper implementation is unchanged. Prices have a 900-second disk freshness window and a coverage check for the selected timeframe. Network errors return stale prices with a warning, or an empty result. Streamlit's additional 900-second cache exists only in `dashboard.py`. Refresh clears that UI cache; fresh disk prices remain reusable until expiry.

Threshold alerts and `/summary` include local dashboard links such as `http://localhost:8501/?ticker=NVDA` (up to five ticker links per digest). A link preselects a ticker only when it belongs to the displayed watchlist. `localhost` refers to the device opening the link; open these links on the dashboard host. Process status reports only whether `pythonw.exe` is present, not whether Telegram polling is healthy.

## Modules

- `src/data.py`: shared watchlist access, ticker validation, daily adjusted price cache, normalized news, cache statistics.
- `src/analytics.py`: SMA20/50, Bollinger bands (population standard deviation), Wilder exponentially smoothed RSI, returns, annualized 20-return volatility, drawdowns, trend classification, comparisons, and correlations. Comparison series are joined by date and forward-filled, then rebased at each series' first valid close. Correlations use observed daily returns without forward-filling prices.
- `src/dashboard.py`: Streamlit controls, UI-only caching, Plotly charts, news, optional AI briefing, export, and bot/sync status.
- `src/storage.py`: existing per-chat watchlist and anti-spam state persistence.
- `src/market.py`: cached snapshots with the original yfinance fallback and unchanged alert rules. Bot volatility remains daily, preserving existing behavior; dashboard volatility is annualized.
- `src/summarizer.py`: plain-text alert/digest generation, rule-based fallback, descriptive trend/headline context, and dashboard links.
- `src/bot.py`: async Telegram commands and periodic scans.
- `notebooks/01_baseline_lstm.ipynb`: exploratory PyTorch LSTM baseline. Notebook dependencies (torch, scikit-learn, matplotlib) are optional and separate from the lightweight dashboard/bot requirements.

No `.env`, `data/`, or database files belong in version control.
