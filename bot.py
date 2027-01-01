import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import feedparser
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"
STATE_FILE = "seen_articles.json"
HISTORY_FILE = "posted_history.json"
MAX_POSTS_PER_RUN = 3
MAX_AGE_HOURS = 72
HISTORY_WINDOW = 30
MAX_FOREIGN_SHARE = 0.10

# جست‌وجوهای خبری فارسی برای پوشش فوتبال ایران
IRAN_QUERIES = [
    "فوتبال ایران لیگ برتر نتایج مسابقات",
    "نقل و انتقالات فوتبال ایران لیگ برتر",
    "حواشی فوتبال ایران باشگاه های لیگ برتر",
    "لژیونرهای ایرانی گل پاس گل",
    "خلاصه بازی لژیونرهای ایرانی فوتبال",
    "استقلال پرسپولیس سپاهان تراکتور لیگ برتر فوتبال",
    "فولاد گل گهر چادرملو ملوان لیگ برتر فوتبال ایران",
    "شش تیم بالای جدول لیگ برتر فوتبال ایران",
]

def google_news_url(query):
    q = quote(query + " when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=fa&gl=IR&ceid=IR:fa"

FEEDS = [(f"Google News | {q}", google_news_url(q)) for q in IRAN_QUERIES] + [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("The Guardian", "https://www.theguardian.com/football/rss"),
]

IRAN_TERMS = [
    "ایران", "ایرانی", "لیگ برتر", "جام حذفی", "استقلال", "پرسپولیس",
    "سپاهان", "تراکتور", "فولاد", "ملوان", "گل گهر", "چادرملو",
    "خیبر", "شمس آذر", "آلومینیوم", "ذوب آهن", "نساجی", "مس رفسنجان",
    "هوادار", "استقلال خوزستان", "پیکان", "فجر سپاسی", "لژیونر",
    "مهدی طارمی", "سردار آزمون", "علیرضا جهانبخش", "اللهیار صیادمنش",
    "سامان قدوس", "محمد محبی", "امیرحسین حسین زاده", "قایدی", "آزمون",
    "طارمی", "جهانبخش", "قدوس", "صیادمنش", "قهرمانی ایران",
]
FOREIGN_TERMS = [
    "premier league", "champions league", "la liga", "serie a", "bundesliga",
    "ligue 1", "fa cup", "real madrid", "barcelona", "manchester city",
    "manchester united", "liverpool", "arsenal", "chelsea", "bayern",
    "psg", "juventus", "inter milan",
]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "FootballNamaBot/2.0 (Iran football news)"})


def translate_to_persian(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    if not text:
        return ""
    try:
        response = SESSION.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": "fa", "dt": "t", "q": text[:3500]},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        translated = "".join(part[0] for part in data[0] if part and part[0])
        return translated.strip() or text
    except Exception as exc:
        print(f"ترجمه در دسترس نبود: {exc}")
        return text


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def classify_article(article):
    text = (article.get("title", "") + " " + article.get("summary", "")).lower()
    iran_hits = sum(1 for term in IRAN_TERMS if term.lower() in text)
    foreign_hits = sum(1 for term in FOREIGN_TERMS if term in text)
    if iran_hits:
        return "iran"
    return "foreign"


def parse_date(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime.fromtimestamp(time.mktime(parsed), timezone.utc)
    return datetime.now(timezone.utc)


def collect_articles():
    articles = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    for source, url in FEEDS:
        try:
            response = SESSION.get(url, timeout=20)
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            if getattr(feed, "bozo", False):
                print(f"هشدار در خواندن خوراک {source}: {feed.get('bozo_exception')}")
            for entry in feed.entries:
                link = entry.get("link", "").strip()
                title = entry.get("title", "").strip()
                if not link or not title:
                    continue
                published = parse_date(entry)
                if published < cutoff:
                    continue
                identity = entry.get("id") or entry.get("guid") or link
                summary = entry.get("summary", "") or entry.get("description", "")
                article = {
                    "id": str(identity), "source": source, "title": title,
                    "summary": summary, "link": link, "published": published,
                }
                article["category"] = "iran" if source.startswith("Google News") else classify_article(article)
                # خوراک‌های Google News با جست‌وجوی هدفمند فوتبال ایران ساخته شده‌اند؛
                # صورت نوشتاری نام تیم‌ها و بازیکنان در تیترها متفاوت است، پس خبرها را
                # صرفاً به‌دلیل نبود یک کلیدواژه ثابت حذف نمی‌کنیم.
                articles.append(article)
        except Exception as exc:
            print(f"خطا در دریافت {source}: {exc}")
    articles.sort(key=lambda item: item["published"], reverse=True)
    return articles


def send_message(text):
    response = SESSION.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHANNEL, "text": text, "parse_mode": "HTML",
              "disable_web_page_preview": False},
        timeout=25,
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return result


def make_post(article):
    title = html.escape(translate_to_persian(article["title"]))
    summary = html.escape(translate_to_persian(article["summary"])[:700].strip())
    source = html.escape(article["source"])
    link = html.escape(article["link"], quote=True)
    category_label = "فوتبال ایران" if article["category"] == "iran" else "فوتبال جهان"
    message = f"🇮🇷 <b>{category_label}</b>\n⚽ <b>{title}</b>\n\n"
    if summary:
        message += f"{summary}\n\n"
    message += f"منبع: {source}\n"
    message += f'🔗 <a href="{link}">متن کامل خبر</a>\n\n'
    message += "<i>فوتبال‌نما | اولویت با فوتبال ایران</i>"
    return message


def main():
    if not TOKEN:
        sys.exit("خطا: رمز ربات در تنظیمات مخزن تعریف نشده است.")
    seen = set(load_json(STATE_FILE, []))
    history = load_json(HISTORY_FILE, [])
    history = history[-HISTORY_WINDOW:]
    articles = collect_articles()
    fresh = [a for a in articles if a["id"] not in seen]
    iran_news = [a for a in fresh if a["category"] == "iran"]
    foreign_news = [a for a in fresh if a["category"] == "foreign"]

    selected = iran_news[:MAX_POSTS_PER_RUN]
    remaining = MAX_POSTS_PER_RUN - len(selected)

    # سهم خبر خارجی در پنجره ۳۰ پست اخیر حداکثر ۱۰٪ نگه داشته می‌شود.
    foreign_count = sum(1 for item in history if item == "foreign")
    total_after = len(history)
    while remaining > 0 and foreign_news:
        projected_foreign = foreign_count + 1
        projected_total = total_after + 1
        if projected_foreign / projected_total <= MAX_FOREIGN_SHARE:
            selected.append(foreign_news.pop(0))
            foreign_count += 1
            total_after += 1
            remaining -= 1
        else:
            break

    if not selected:
        print("خبر تازه و واجد شرایطی برای انتشار پیدا نشد.")
        return

    posted = 0
    for article in selected:
        send_message(make_post(article))
        seen.add(article["id"])
        history.append(article["category"])
        history = history[-HISTORY_WINDOW:]
        posted += 1
        print(f"منتشر شد [{article['category']}]: {article['title']}")
        time.sleep(2)

    save_json(STATE_FILE, sorted(seen)[-3000:])
    save_json(HISTORY_FILE, history)
    print(f"تعداد خبرهای منتشرشده: {posted}")


if __name__ == "__main__":
    main()
