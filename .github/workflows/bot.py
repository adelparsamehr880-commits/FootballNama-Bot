import os
import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"

def send_message(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    response = requests.post(url, json={
        "chat_id": CHANNEL,
        "text": text,
        "parse_mode": "HTML"
    })
    print(response.text)

def main():
    if not TOKEN:
        print("توکن ربات تنظیم نشده است")
        return

    print("FootballNama Bot is running")

if __name__ == "__main__":
    main()
