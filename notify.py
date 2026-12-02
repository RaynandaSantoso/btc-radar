import os
import re

import requests
from dotenv import load_dotenv

load_dotenv(".env")

TELEGRAM_LIMIT = 4096


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env")
    for start in range(0, len(text), TELEGRAM_LIMIT):
        try:
            response = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text[start:start + TELEGRAM_LIMIT], "disable_web_page_preview": True},
                timeout=30,
            )
        except requests.RequestException:
            raise RuntimeError("Telegram request failed; check the network connection") from None
        if not response.ok:
            try:
                reason = response.json().get("description", "")
            except ValueError:
                reason = ""
            raise RuntimeError(f"Telegram send failed with status {response.status_code}: {reason}")


def strip_markdown(text):
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return text


def format_episode(episode, answer):
    answer = strip_markdown(answer)
    arrow = "📈" if episode["direction"] == "up" else "📉"
    dates = episode["start_date"]
    if episode["end_date"] != episode["start_date"]:
        dates = f"{episode['start_date']} → {episode['end_date']}"
    return (
        f"{arrow} BTC anomaly {dates}\n"
        f"Move: {episode['movement_pct']:+.2f}% over {episode['flagged_days']} flagged day(s)\n"
        f"Max score: {episode['max_score']}\n\n"
        f"{answer}"
    )


def notify_episode(episode, answer):
    send_telegram(format_episode(episode, answer))


def notify_failure(step, error, send=True):
    message = f"⚠️ btc-radar failed at {step}: {type(error).__name__}: {error}"
    print(message)
    if not send:
        return
    try:
        send_telegram(message)
    except Exception as send_error:
        print(f"Could not send failure alert: {send_error!r}")
