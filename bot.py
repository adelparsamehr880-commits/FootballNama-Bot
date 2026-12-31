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
MAX_POSTS_PER_RUN = 3
MAX_AGE_HOURS = 36

FEEDS = [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("The Guardian", "https://www.theguardian.com/football/rss"),
]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "FootballNamaBot/1.0 (news aggregator)"})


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


def load_seen():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return set(data if isinstance(data, list) else [])
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(seen)[-2000:], file, ensure_ascii=False, indent=2)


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
                articles.append({
                    "id": str(identity),
                    "source": source,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "published": published,
                })
        except Exception as exc:
            print(f"خطا در دریافت {source}: {exc}")

    articles.sort(key=lambda item: item["published"], reverse=True)
    return articles


def send_message(text):
    response = SESSION.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={
            "chat_id": CHANNEL,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        },
        timeout=25,
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return result


def make_post(article):
    title = html.escape(translate_to_persian(article["title"]))
    summary = translate_to_persian(article["summary"])
    summary = html.escape(summary[:700].strip())
    source = html.escape(article["source"])
    link = html.escape(article["link"], quote=True)

    message = f"⚽ <b>{title}</b>\n\n"
    if summary:
        message += f"{summary}\n\n"
    message += f"منبع: {source}\n"
    message += f'🔗 <a href="{link}">متن کامل خبر</a>\n\n'
    message += "<i>فوتبال‌نما | مرجع خبرهای فوتبال</i>"
    return message


def main():
    if not TOKEN:
        sys.exit("خطا: رمز ربات در تنظیمات مخزن تعریف نشده است.")

    seen = load_seen()
    articles = collect_articles()
    fresh = [article for article in articles if article["id"] not in seen]
    selected = fresh[:MAX_POSTS_PER_RUN]

    if not selected:
        print("خبر تازه‌ای برای انتشار پیدا نشد.")
        return

    posted = 0
    for article in selected:
        message = make_post(article)
        send_message(message)
        seen.add(article["id"])
        posted += 1
        print(f"خبر منتشر شد: {article['title']}")
        time.sleep(2)

    save_seen(seen)
    print(f"تعداد خبرهای منتشرشده: {posted}")


if __name__ == "__main__":
    main()
