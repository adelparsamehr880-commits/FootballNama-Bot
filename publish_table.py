import os
import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"

TEXT = """🏆 <b>جام پیشکسوتان منگشت</b>
⚽ <b>جدول رده‌بندی دو گروه پس از هفته نخست</b>

<b>گروه اول</b>
۱. کیهان آینده | ۱ بازی | ۳ امتیاز | تفاضل ۳+
۲. فولاد مسجدسلیمان | ۱ بازی | ۳ امتیاز | تفاضل ۲+
۳. اتحاد کورد | ۱ بازی | ۳ امتیاز | تفاضل ۱+
۴. شاهین باغملک | ۰ بازی | ۰ امتیاز
۵. سنگنان رامهرمز | ۱ بازی | ۰ امتیاز | تفاضل ۱-
۶. صیدون جنوبی | ۱ بازی | ۰ امتیاز | تفاضل ۲-
۷. اتحاد میداوود | ۱ بازی | ۰ امتیاز | تفاضل ۳-

<b>گروه دوم</b>
۱. هما میداوود | ۱ بازی | ۳ امتیاز | تفاضل ۲+
۲. آذان آینده | ۱ بازی | ۳ امتیاز | تفاضل ۱+
۳. استقلال قلعه‌تل | ۱ بازی | ۳ امتیاز | تفاضل ۱+
۴. اتحاد نوین باغملک | ۰ بازی | ۰ امتیاز
۵. شاهد قلعه‌تل | ۱ بازی | ۰ امتیاز | تفاضل ۱-
۶. هیأت فوتبال صیدون | ۱ بازی | ۰ امتیاز | تفاضل ۱-
۷. پرسپولیس باغملک | ۱ بازی | ۰ امتیاز | تفاضل ۲-

🌧️ <b>اطلاعیه:</b> دیدارهای چهارشنبه، پنجشنبه و جمعه به دلیل بارندگی شدید لغو شده‌اند. زمان جدید مسابقات متعاقباً اعلام می‌شود.

📢 اخبار، نتایج و جدول مسابقات در فوتبال‌نما:
https://t.me/FootballNamaNews

<i>فوتبال‌نما | نبض فوتبال منطقه</i>"""

def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")
    response = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHANNEL, "text": TEXT, "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")
    print("پیام با موفقیت در کانال منتشر شد.")
    print(data["result"].get("message_id"))

if __name__ == "__main__":
    main()
