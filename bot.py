import os
import requests
import sys

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"

def main():
    if not TOKEN:
        sys.exit("خطا: توکن تنظیم نشده است")

    url = f"https://api.telegram.org/bot{TOKEN}/getMe"
    response = requests.get(url, timeout=20)
    data = response.json()

    if not data.get("ok"):
        sys.exit("خطا در اتصال به تلگرام")

    bot_name = data["result"]["username"]
    print(f"اتصال موفق: @{bot_name}")

    message = "آزمایش اتصال ربات فوتبال‌نما با موفقیت انجام شد."

    send_url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    result = requests.post(
        send_url,
        json={"chat_id": CHANNEL, "text": message},
        timeout=20
    )

    result.raise_for_status()

    if not result.json().get("ok"):
        sys.exit("ارسال پیام ناموفق بود")

    print("پیام آزمایشی در کانال منتشر شد")

if __name__ == "__main__":
    main()
