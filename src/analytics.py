"""Deterministic descriptive analytics, independent of UI and network access."""
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class TrendResult:
    regime: str
    summary: str
    factors: list[str]


def compute_indicators(df) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    ind = df.copy()
    close = ind["Close"].astype(float)
    for window in (20, 50):
        ind[f"SMA_{window}"] = close.rolling(window, min_periods=1).mean()
    std = close.rolling(20, min_periods=1).std(ddof=0)
    ind["BB_Mid"] = ind["SMA_20"]
    ind["BB_Upper"] = ind["BB_Mid"] + 2 * std
    ind["BB_Lower"] = ind["BB_Mid"] - 2 * std
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    ind["RSI_14"] = (100 - 100 / (1 + gain / loss)).mask(loss == 0, 100).mask((gain == 0) & (loss == 0), 50)
    ind["Daily_Ret"] = close.pct_change(fill_method=None)
    ind["Cum_Ret_Pct"] = (close / close.iloc[0] - 1) * 100
    ind["Vol_20_Ann_Pct"] = ind["Daily_Ret"].rolling(20, min_periods=20).std() * np.sqrt(252) * 100
    ind["Drawdown_Pct"] = ((close / close.cummax() - 1) * 100).clip(upper=0)
    return ind


def max_drawdown_pct(ind) -> float:
    return float(ind["Drawdown_Pct"].min()) if not ind.empty else float("nan")


def build_normalized_comparison(dfs_by_ticker: dict[str, pd.DataFrame], benchmark: str | None = "SPY") -> pd.DataFrame:
    series = {ticker: df["Close"] for ticker, df in dfs_by_ticker.items() if not df.empty}
    if not series:
        return pd.DataFrame()
    frame = pd.concat(series, axis=1).sort_index().ffill()
    if benchmark in frame.columns:
        frame = frame[[benchmark] + [c for c in frame.columns if c != benchmark]]
    for column in frame:
        first = frame[column].first_valid_index()
        if first is not None:
            frame[column] = frame[column] / frame.loc[first, column] * 100
    return frame


def compute_correlation_matrix(dfs_by_ticker) -> pd.DataFrame:
    series = {t: df["Close"].pct_change(fill_method=None) for t, df in dfs_by_ticker.items() if not df.empty}
    return pd.concat(series, axis=1).corr(method="pearson", min_periods=2) if len(series) >= 2 else pd.DataFrame()


def classify_trend(ind) -> TrendResult:
    range_regime = "Mean-Reverting / Range"
    if len(ind) < 20:
        return TrendResult(range_regime, "Insufficient data for a trend classification.", ["Insufficient data: fewer than 20 rows."])
    row = ind.iloc[-1]
    close, sma20, sma50 = row["Close"], row["SMA_20"], row["SMA_50"]
    vol, rsi = row["Vol_20_Ann_Pct"], row["RSI_14"]
    if vol >= 40 and (close > row["BB_Upper"] or close < row["BB_Lower"]):
        regime = "High-Volatility Breakout"
    elif close > sma20 > sma50:
        regime = "Bullish Trend"
    elif close < sma20 < sma50:
        regime = "Bearish Trend"
    else:
        regime = range_regime
    zone = "below 30" if rsi < 30 else "above 70" if rsi > 70 else "30–70" if pd.notna(rsi) else "unavailable"
    factors = [f"Close is {'above' if close > sma20 else 'below' if close < sma20 else 'at'} SMA20 and "
               f"{'above' if close > sma50 else 'below' if close < sma50 else 'at'} SMA50.",
               f"RSI-14 zone: {zone}.",
               f"20-day annualized volatility: {vol:.2f}% ({'high' if vol >= 40 else 'lower'} level)."
               if pd.notna(vol) else "20-day annualized volatility unavailable: fewer than 20 returns."]
    return TrendResult(regime, f"{regime}. " + " ".join(factors), factors)
