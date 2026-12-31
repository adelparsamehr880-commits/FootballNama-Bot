import json
import os
import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"
QUEUE_FILE = "publish_queue.json"

def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured in GitHub Secrets.")

    with open(QUEUE_FILE, "r", encoding="utf-8") as file:
        post = json.load(file)

    text = (post.get("text") or "").strip()
    photo_url = (post.get("photo_url") or "").strip()
    if not text:
        raise RuntimeError("The post queue has no text.")

    if photo_url:
        endpoint = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
        payload = {
            "chat_id": CHANNEL,
            "photo": photo_url,
            "caption": text,
            "parse_mode": "HTML",
        }
    else:
        endpoint = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        payload = {
            "chat_id": CHANNEL,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }

    response = requests.post(endpoint, json=payload, timeout=30)
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")

    message_id = result["result"]["message_id"]
    print(f"Published post_id={post.get('post_id', 'unspecified')} message_id={message_id}")

if __name__ == "__main__":
    main()
