import os
from google import genai
from src.market import MarketSnapshot

MODEL_ID = "gemini-2.5-flash"


def _fallback_summary(snap: MarketSnapshot) -> str:
    direction = "rose" if snap.daily_pct >= 0 else "fell"
    regime = "elevated" if abs(snap.daily_pct) > snap.vol_20d_pct else "normal"
    return (
        f"{snap.ticker} {direction} {abs(snap.daily_pct):.2f}% to ${snap.latest_close:.2f} "
        f"(prev ${snap.prev_close:.2f}). Move is {regime} vs 20d daily vol ({snap.vol_20d_pct:.2f}%); "
        f"20d range: ${snap.low_20d:.2f}–${snap.high_20d:.2f}."
    )


def summarize_move(snap: MarketSnapshot, threshold_pct: float) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return _fallback_summary(snap)

    prompt = (
        "Write a concise 2-sentence market alert summary in plain text (no markdown tables or bullets). "
        "State whether the stock rose or fell, compare the move against its 20-day daily volatility and 20-day range, "
        "and mention the triggered threshold without giving financial advice.\n"
        f"Ticker: {snap.ticker}\n"
        f"Latest Close: {snap.latest_close:.2f}\n"
        f"Previous Close: {snap.prev_close:.2f}\n"
        f"Daily Change %: {snap.daily_pct:.2f}%\n"
        f"Threshold %: {threshold_pct:.2f}%\n"
        f"20-Day Daily Volatility %: {snap.vol_20d_pct:.2f}%\n"
        f"20-Day Low / High: {snap.low_20d:.2f} / {snap.high_20d:.2f}"
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=MODEL_ID, contents=prompt)
        text = (response.text or "").strip()
        return text if text else _fallback_summary(snap)
    except Exception:
        return _fallback_summary(snap)
