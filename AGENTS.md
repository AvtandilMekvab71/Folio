# AGENTS.md — Folio

## Architecture
- `notebooks/01_baseline_lstm.ipynb`: exploratory CPU PyTorch LSTM stock-price baseline.
- `src/storage.py`: existing SQLite persistence (`data/folio_agent.db`) for per-chat watchlists, thresholds, and anti-spam state. Schema keys: `chat_id`, `ticker`, `threshold_pct`.
- `src/data.py`: watchlist helpers delegated to storage, chat resolution, temporary default symbols, adjusted OHLCV history with a 900-second SQLite cache, news normalization, and cache statistics. Connections created here use timeout=10.0 and WAL; storage remains unchanged.
- `src/analytics.py`: deterministic SMA/Bollinger/RSI, returns, annualized volatility, drawdowns, normalized comparison, correlation, and descriptive trend regimes.
- `src/dashboard.py`: light Streamlit dashboard with Plotly charts, watchlist/threshold controls, bot/sync status, news, optional Gemini briefing, CSV export, and all Streamlit caching. Start from the repository root with `streamlit run src/dashboard.py`.
- `src/market.py`: snapshots sourced from shared cached history, with the original yfinance fallback, daily volatility, and unchanged trigger rules/public interfaces.
- `src/summarizer.py`: plain-text Gemini (`gemini-3.5-flash-lite`) alerts/digests with deterministic fallbacks, trend/headline context, and local dashboard links.
- `src/bot.py`: async python-telegram-bot v22.8 with JobQueue, `/watch`, `/unwatch`, `/status`, `/summary`, `/check`, natural-language tool requests, and background scans.

## Telegram and dashboard sync
Both processes use the same database from the repository working directory. `DASHBOARD_CHAT_ID` selects the chat, otherwise the first watchlist row is used, otherwise 0. Empty watchlists display non-persisted defaults. Add/remove/threshold changes delegate to storage helpers and are visible on the next bot scan. A comparison-only SPY is never persisted. Bot volatility remains daily; dashboard volatility is annualized. Deep links select only watched symbols. After code updates, ask the user to restart the running bot manually; never terminate or restart it yourself.

## Working rules
- Keep dependencies lightweight for local CPU/laptop execution; install with `.venv/Scripts/python.exe -m pip install -r requirements.txt`.
- Never commit `.env`, `data/`, or `*.db` files. Do not inspect secrets.
- Prefer small, targeted edits to `src/` over large rewrites.
- Keep `data.py`, `analytics.py`, `market.py`, and `summarizer.py` independent of Streamlit. UI caching belongs only in `dashboard.py`.
- Preserve bot-facing public names, signatures, and return shapes; messages use plain text, with URL-encoded ticker query parameters.
- Verify database-dependent changes with a temporary database, without touching live bot data. Stop only a Streamlit process created for verification.
