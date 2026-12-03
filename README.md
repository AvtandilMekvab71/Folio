# Folio — Quantitative Market Terminal & AI Alert Agent

**Folio** is a quantitative market analytics dashboard and real-time Telegram alert agent built with Python, Streamlit, Plotly, SQLite, and Gemini AI. Designed for fast visual clarity and bilingual accessibility (English & Georgian), Folio combines multi-asset line analytics, automated regime detection, AI-grounded market briefings, and instant QR-code Telegram onboarding.

---

## Key Features

- **Midnight-Indigo Quantitative Terminal UI:** High-contrast dark interface featuring watchlist sparkline cards, vertical-accent KPI strips (`Latest Close`, `Daily %`, `Period %`, `20d Vol %`, `RSI-14`, `Max Drawdown`), and smooth micro-interactions.
- **Direct-Labeled Interactive Charts:** Clean line-and-area price charts (with an optional Candlestick toggle), toggleable `SMA 20`, `SMA 50`, `Bollinger Bands`, and normalized `SPY` benchmark overlays, plus non-overlapping end-of-line stock ticker badges and a normalized multi-ticker comparison view.
- **Bilingual Dashboard (`EN | ქართული`):** Instant session-backed toggle switching the web interface, chart labels, regime diagnostics, and AI Trend Briefings between English and Georgian (`ქართული`), while keeping the Telegram bot in English.
- **Folio Agent QR Onboarding Modal:** Floating circular brand button in the bottom-right corner that opens a QR-first modal (`https://t.me/<BOT_USERNAME>?start=...`) for instant mobile scanning and live Telegram alert activation.
- **Gemini AI Trend Briefings:** Grounded market summaries synthesized strictly from computed technical metrics (`SMA`, `RSI`, volatility, drawdown) and recent headlines, complete with deterministic rule-based fallbacks.
- **Automated Telegram Bot (`src/bot.py`):** Background polling worker synced via SQLite that monitors watchlist price thresholds, serves on-demand `/summary` reports, and links directly back to focused dashboard tickers.

---

## Tech Stack

- **Frontend & Visualization:** Streamlit, Plotly, Custom CSS (`data-testid` semantic styling)
- **Data & Quantitative Analytics:** `yfinance`, `pandas`, `numpy`
- **AI Synthesis:** Google Gemini API
- **Backend, Storage & Messaging:** SQLite (`data/folio_agent.db`), `python-telegram-bot`, `qrcode`, `Pillow`

---

## Project Structure

```text
Folio/
├── .streamlit/
│   └── config.toml          # Native dark-mode theme configuration
├── assets/                  # Brand logos and static visual assets
├── data/                    # Local SQLite database (gitignored)
├── src/
│   ├── analytics.py         # Technical indicators (SMA, RSI, Volatility, Drawdown, Regime)
│   ├── bot.py               # Telegram alert bot & deep-link handler (English)
│   ├── dashboard.py         # Streamlit terminal UI, charts, EN/KA toggle & QR modal
│   ├── market.py            # Market data fetching, caching & news retrieval
│   ├── storage.py           # SQLite persistence for watchlists, thresholds & chat IDs
│   └── summarizer.py        # Gemini AI briefing generator & rule-based fallback
├── .env                     # Environment variables (not tracked in git)
├── requirements.txt         # Python dependencies
└── README.md                # Project documentation