# Folio

**PyTorch LSTM Equity Price Forecaster**

Folio is a Python and PyTorch time-series forecasting project for modeling and evaluating next-day equity closing prices with an LSTM neural network.

> **Disclaimer:** Educational and software engineering project only—not financial advice or a live trading strategy.

## Structure

* `notebooks/01_baseline_lstm.ipynb` — End-to-end tutorial baseline and plots
* `src/data.py` — Data fetching, scaling, and sequence creation
* `src/model.py` — PyTorch LSTM architecture
* `src/train.py` — Training loop and RMSE evaluation

# Folio

Stock research notebook (`notebooks/01_baseline_lstm.ipynb`) paired with **Folio Agent**, a lightweight Telegram watchlist and price-alert bot backed by SQLite, `yfinance`, and Gemini.

## Setup & Run
1. Create and activate `.venv`, then install dependencies:
   ```bash
   pip install "python-telegram-bot[job-queue]" google-genai python-dotenv yfinance pandas numpy matplotlib scikit-learn torch