from dataclasses import dataclass
import pandas as pd
import yfinance as yf


@dataclass
class MarketSnapshot:
    ticker: str
    latest_close: float
    prev_close: float
    daily_pct: float
    vol_20d_pct: float
    high_20d: float
    low_20d: float


def _extract_close_series(df: pd.DataFrame, ticker: str) -> pd.Series:
    if df.empty:
        raise ValueError(f"No market data returned for {ticker}")
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        if ticker in close.columns:
            series = close[ticker]
        else:
            series = close.iloc[:, 0]
    else:
        series = close
    series = series.dropna().astype(float)
    if len(series) < 2:
        raise ValueError(f"Not enough rows for {ticker}")
    return series


def fetch_snapshot(ticker: str) -> MarketSnapshot:
    symbol = ticker.upper().strip()
    try:
        from src.data import get_price_history
        df = get_price_history(symbol, "3mo")
        close = _extract_close_series(df, symbol)
    except Exception:
        df = yf.download(symbol, period="3mo", interval="1d", auto_adjust=True, progress=False)
        close = _extract_close_series(df, symbol)

    latest_close = float(close.iloc[-1])
    prev_close = float(close.iloc[-2])
    daily_pct = ((latest_close - prev_close) / prev_close) * 100.0

    returns = close.pct_change().dropna()
    vol_20d_pct = float(returns.tail(20).std() * 100.0) if len(returns) >= 20 else float(returns.std() * 100.0)
    window_20 = close.tail(20)

    return MarketSnapshot(
        ticker=symbol,
        latest_close=latest_close,
        prev_close=prev_close,
        daily_pct=daily_pct,
        vol_20d_pct=vol_20d_pct,
        high_20d=float(window_20.max()),
        low_20d=float(window_20.min()),
    )


def should_trigger_alert(
    snap: MarketSnapshot,
    threshold_pct: float,
    last_alert_price: float | None,
) -> bool:
    if abs(snap.daily_pct) < threshold_pct:
        return False
    if last_alert_price is not None and last_alert_price > 0:
        delta_from_last = abs((snap.latest_close - last_alert_price) / last_alert_price) * 100.0
        if delta_from_last < 0.5:
            return False
    return True
