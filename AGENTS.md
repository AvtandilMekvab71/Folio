# AGENTS.md — Folio

## Architecture
- `notebooks/01_baseline_lstm.ipynb`: Exploratory PyTorch LSTM baseline on historical stock prices (`yfinance`, `StandardScaler`).
- `src/storage.py`: SQLite persistence (`data/folio_agent.db`) for per-chat watchlists, move thresholds, and anti-spam alert state.
- `src/market.py`: Fetches `yfinance` snapshots, safely extracts `Close` series from MultiIndex DataFrames, computes daily % move and 20-day volatility/range, and checks alert triggers.
- `src/summarizer.py`: Generates short plain-text alert summaries via `google-genai` (`gemini-2.5-flash`) when triggered, with a deterministic fallback.
- `src/bot.py`: Async `python-telegram-bot` (`v22.8` with `JobQueue`) bot supporting `/start`, `/watch`, `/unwatch`, `/status`, and `/check`, plus periodic background scans.

## Working Rules
- Keep dependencies lightweight for local CPU/laptop execution.
- Never commit `.env`, `data/`, or `*.db` files.
- Prefer small, targeted edits to `src/` over large rewrites.