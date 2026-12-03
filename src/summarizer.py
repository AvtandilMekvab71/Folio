import os
from typing import Callable
from google import genai
from google.genai import types
from src.market import MarketSnapshot

MODEL_ID = MODEL_ID = "gemini-3.5-flash-lite"


def _get_client() -> genai.Client | None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _fallback_summary(snap: MarketSnapshot) -> str:
    direction = "rose" if snap.daily_pct >= 0 else "fell"
    regime = "elevated" if abs(snap.daily_pct) > snap.vol_20d_pct else "normal"
    return (
        f"{snap.ticker} {direction} {abs(snap.daily_pct):.2f}% to ${snap.latest_close:.2f} "
        f"(prev ${snap.prev_close:.2f}). Move is {regime} vs 20d daily vol ({snap.vol_20d_pct:.2f}%); "
        f"20d range: ${snap.low_20d:.2f}–${snap.high_20d:.2f}."
    )


def summarize_move(snap: MarketSnapshot, threshold_pct: float) -> str:
    client = _get_client()
    if client is None:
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
        response = client.models.generate_content(model=MODEL_ID, contents=prompt)
        text = (response.text or "").strip()
        return text if text else _fallback_summary(snap)
    except Exception:
        return _fallback_summary(snap)


def summarize_watchlist(snapshots: list[MarketSnapshot]) -> str:
    if not snapshots:
        return "No market snapshots available to summarize."

    fallback_lines = [
        f"{s.ticker}: ${s.latest_close:.2f} ({s.daily_pct:+.2f}%), 20d vol {s.vol_20d_pct:.2f}%, range ${s.low_20d:.2f}–${s.high_20d:.2f}"
        for s in snapshots
    ]
    fallback_text = "Watchlist Digest:\n" + "\n".join(fallback_lines)

    client = _get_client()
    if client is None:
        return fallback_text

    data_block = "\n".join(fallback_lines)
    prompt = (
        "Summarize this stock watchlist in 3-4 short plain-text sentences (no markdown tables or bullets). "
        "Highlight biggest gainer/loser, note any ticker with daily move exceeding its 20-day daily volatility, "
        "and give no financial advice.\n"
        f"{data_block}"
    )

    try:
        response = client.models.generate_content(model=MODEL_ID, contents=prompt)
        text = (response.text or "").strip()
        return text if text else fallback_text
    except Exception:
        return fallback_text


def chat_with_agent(user_message: str, tools: list[Callable]) -> str:
    client = _get_client()
    if client is None:
        return "GEMINI_API_KEY is not set; use /watch, /unwatch, /status, /summary, or /check."

    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are Folio Agent, a concise portfolio assistant. Use your tools to inspect "
                    "prices or manage the user's watchlist when requested. Reply in short plain text "
                    "without giving financial advice."
                ),
                tools=tools,
            ),
        )
        text = (response.text or "").strip()
        return text if text else "Done."
    except Exception as exc:
        return f"Agent error: {exc}"