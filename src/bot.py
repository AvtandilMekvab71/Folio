from datetime import datetime, timezone
import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from src.market import fetch_snapshot, should_trigger_alert
from src.storage import add_watch, init_db, list_watches, remove_watch, update_alert_state
from src.summarizer import chat_with_agent, summarize_move, summarize_watchlist


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "Folio Agent online.\n"
        "Commands:\n"
        "/watch TICKER [PCT] — e.g. /watch ORCL 2.0\n"
        "/unwatch TICKER — e.g. /unwatch ORCL\n"
        "/status — show watched tickers & latest prices\n"
        "/summary — AI digest of your watchlist\n"
        "/check — force a threshold scan right now\n"
        "Or send a plain-text message like: Watch NVDA at 2.5%"
    )


async def watch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not context.args:
        await update.message.reply_text("Usage: /watch TICKER [THRESHOLD_PCT], e.g. /watch NVDA 2.5")
        return

    ticker = context.args[0].upper()
    threshold = 2.0
    if len(context.args) > 1:
        try:
            threshold = float(context.args[1])
        except ValueError:
            await update.message.reply_text("Threshold must be a number, e.g. /watch NVDA 2.5")
            return

    add_watch(update.effective_chat.id, ticker, threshold)
    await update.message.reply_text(f"Watching {ticker} with a ±{abs(threshold):.2f}% move threshold.")


async def unwatch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not context.args:
        await update.message.reply_text("Usage: /unwatch TICKER")
        return

    ticker = context.args[0].upper()
    removed = remove_watch(update.effective_chat.id, ticker)
    msg = f"Removed {ticker} from watchlist." if removed else f"{ticker} was not in your watchlist."
    await update.message.reply_text(msg)


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    rows = list_watches(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("Watchlist is empty. Use /watch ORCL 2.0 to add one.")
        return

    lines = ["Folio Watchlist:"]
    for row in rows:
        try:
            snap = fetch_snapshot(row["ticker"])
            arrow = "⬆️" if snap.daily_pct >= 0 else "⬇️"
            lines.append(
                f"{arrow} {snap.ticker}: ${snap.latest_close:.2f} ({snap.daily_pct:+.2f}%) | Alert: ±{row['threshold_pct']:.1f}%"
            )
        except Exception as exc:
            lines.append(f"⚠️ {row['ticker']}: error fetching data ({exc})")

    await update.message.reply_text("\n".join(lines))


async def summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    rows = list_watches(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("Watchlist is empty. Use /watch ORCL 2.0 first.")
        return

    snapshots = []
    for row in rows:
        try:
            snapshots.append(fetch_snapshot(row["ticker"]))
        except Exception:
            continue

    if not snapshots:
        await update.message.reply_text("Could not fetch market data for your watchlist right now.")
        return

    digest = summarize_watchlist(snapshots)
    await update.message.reply_text(digest)


def _build_chat_tools(chat_id: int):
    def watch_ticker(ticker: str, threshold_pct: float = 2.0) -> str:
        """Add or update a stock ticker in the user's watchlist with a percentage move alert threshold."""
        symbol = ticker.upper().strip()
        add_watch(chat_id, symbol, abs(float(threshold_pct)))
        return f"Now watching {symbol} at ±{abs(float(threshold_pct)):.2f}%."

    def unwatch_ticker(ticker: str) -> str:
        """Remove a stock ticker from the user's watchlist."""
        symbol = ticker.upper().strip()
        removed = remove_watch(chat_id, symbol)
        return f"Removed {symbol}." if removed else f"{symbol} was not in watchlist."

    def get_watchlist() -> str:
        """List currently watched tickers and their alert thresholds."""
        rows = list_watches(chat_id)
        if not rows:
            return "Watchlist is empty."
        return ", ".join(f"{r['ticker']} (±{r['threshold_pct']:.1f}%)" for r in rows)

    def get_stock_quote(ticker: str) -> str:
        """Fetch latest closing price, daily percentage change, 20-day volatility, and 20-day range for a ticker."""
        snap = fetch_snapshot(ticker)
        return (
            f"{snap.ticker}: latest=${snap.latest_close:.2f}, prev=${snap.prev_close:.2f}, "
            f"daily_pct={snap.daily_pct:+.2f}%, vol_20d={snap.vol_20d_pct:.2f}%, "
            f"range_20d=${snap.low_20d:.2f}-${snap.high_20d:.2f}"
        )

    return [watch_ticker, unwatch_ticker, get_watchlist, get_stock_quote]


async def text_agent_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not update.message.text:
        return
    tools = _build_chat_tools(update.effective_chat.id)
    reply = chat_with_agent(update.message.text, tools=tools)
    await update.message.reply_text(reply)


async def _scan_watchlist(context: ContextTypes.DEFAULT_TYPE, target_chat_id: int | None = None) -> int:
    rows = list_watches(target_chat_id)
    triggered_count = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for row in rows:
        chat_id = int(row["chat_id"])
        ticker = str(row["ticker"])
        threshold = float(row["threshold_pct"])
        last_alert_price = row["last_alert_price"]

        try:
            snap = fetch_snapshot(ticker)
        except Exception:
            continue

        if should_trigger_alert(snap, threshold, last_alert_price):
            summary = summarize_move(snap, threshold)
            icon = "📈" if snap.daily_pct >= 0 else "📉"
            text = f"{icon} Folio Alert — {snap.ticker} ({snap.daily_pct:+.2f}%)\n{summary}"
            await context.bot.send_message(chat_id=chat_id, text=text)
            update_alert_state(chat_id, ticker, snap.latest_close, now_iso)
            triggered_count += 1

    return triggered_count


async def check_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    count = await _scan_watchlist(context, target_chat_id=update.effective_chat.id)
    await update.message.reply_text(f"Scan complete. Triggered {count} alert(s).")


async def scheduled_scan_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    await _scan_watchlist(context, target_chat_id=None)


def main() -> None:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN in .env")

    init_db()
    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("watch", watch_cmd))
    app.add_handler(CommandHandler("unwatch", unwatch_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("summary", summary_cmd))
    app.add_handler(CommandHandler("check", check_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_agent_cmd))

    if app.job_queue is not None:
        app.job_queue.run_repeating(scheduled_scan_job, interval=900, first=30)

    app.run_polling()


if __name__ == "__main__":
    main()