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

# جست‌وجوهای متعدد و مستقل برای افزایش پوشش خبرهای روز فوتبال ایران
IRAN_QUERIES = [
    "فوتبال ایران لیگ برتر آخرین اخبار",
    "نقل و انتقالات فوتبال ایران لیگ برتر",
    "حواشی فوتبال ایران باشگاه های لیگ برتر",
    "پرسپولیس آخرین اخبار باشگاه",
    "استقلال آخرین اخبار باشگاه فوتبال",
    "سپاهان آخرین اخبار فوتبال",
    "تراکتور آخرین اخبار فوتبال",
    "فولاد خوزستان آخرین اخبار فوتبال",
    "ملوان آخرین اخبار لیگ برتر",
    "گل گهر سیرجان اخبار فوتبال",
    "چادرملو اردکان اخبار فوتبال",
    "شش تیم بالای جدول لیگ برتر فوتبال ایران",
    "لژیونرهای ایرانی گل پاس گل",
    "مهدی طارمی اخبار اینتر گل پاس گل",
    "سردار آزمون اخبار گل پاس گل",
    "علیرضا جهانبخش اخبار فوتبال",
    "خلاصه بازی لژیونرهای ایرانی",
    "جام حذفی فوتبال ایران نتایج",
    "تیم ملی فوتبال ایران اخبار",
    "site:football360.ir فوتبال ایران",
    "site:khabarvarzeshi.com فوتبال ایران",
    "site:fc-perspolis.com پرسپولیس",
    "site:varzesh3.com فوتبال ایران لیگ برتر",
    "site:isna.ir فوتبال ایران لیگ برتر",
    "site:tasnimnews.com فوتبال ایران",
    "site:mehrnews.com فوتبال ایران",
    "site:irna.ir فوتبال ایران",
    "site:akharinkhabar.ir/sport فوتبال ایران نقل و انتقالات لیگ برتر",
]
FOREIGN_QUERIES = [
    "football latest news transfer results",
    "UEFA Champions League latest football news",
]

def google_news_url(query):
    q = quote(query + " when:3d")
    return f"https://news.google.com/rss/search?q={q}&hl=fa&gl=IR&ceid=IR:fa"

FEEDS = [(f"Google News: {q}", google_news_url(q), "iran") for q in IRAN_QUERIES]
FEEDS += [(f"Google News: {q}", google_news_url(q), "foreign") for q in FOREIGN_QUERIES]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 FootballNamaBot/3.0"})

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return html.unescape(re.sub(r"\s+", " ", value)).strip()

def translate_to_persian(value):
    value = clean_text(value)
    if not value:
        return ""
    # متن فارسی را دوباره ترجمه نمی‌کنیم.
    if re.search(r"[آ-ی]", value):
        return value
    try:
        response = SESSION.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": "fa", "dt": "t", "q": value[:3500]},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        return "".join(part[0] for part in data[0] if part and part[0]).strip() or value
    except Exception as exc:
        print(f"هشدار ترجمه: {exc}")
        return value

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

def parse_date(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime.fromtimestamp(time.mktime(parsed), timezone.utc)
    return datetime.now(timezone.utc)

IRAN_FOOTBALL_MARKERS = [
    "پرسپولیس", "استقلال", "سپاهان", "تراکتور", "فولاد", "ملوان",
    "گل گهر", "گل‌گهر", "چادرملو", "لیگ برتر", "جام حذفی", "تیم ملی",
    "فدراسیون فوتبال", "لژیونر", "طارمی", "آزمون", "جهانبخش", "قایدی",
    "محبی", "کنعانی", "بیرانوند", "یحیی", "اسکوچیچ", "قلعه نویی",
    "فوتبال ایران", "باشگاه فوتبال", "دروازه بان", "مهاجم", "مدافع",
]
FOOTBALL_TERMS = [
    "فوتبال", "لیگ", "باشگاه", "مهاجم", "مدافع", "دروازه بان", "گل ",
    "پاس گل", "سرمربی", "بازیکن", "جام", "football", "soccer", "premier league",
    "champions league", "striker", "goalkeeper", "transfer", "manager",
]
IRAN_EXCLUSIONS = ["والیبال", "کشتی", "بسکتبال", "فوتسال بانوان", "فوتبال آمریکایی"]

def is_relevant_football_article(title, summary, category, feed_name):
    text = (title + " " + summary).lower()
    football_signals = ["فوتبال", "football", "soccer", "لیگ برتر", "جام حذفی"]
    non_football_signals = ["والیبال", "کشتی", "بسکتبال", "فوتسال بانوان", "فوتبال آمریکایی"]

    # همه خوراک‌های گروه ایران از جست‌وجوهای مشخص فوتبال ایران، باشگاه‌ها
    # و لژیونرهای ایرانی ساخته شده‌اند؛ عنوان خبر لزوماً واژه فوتبال ندارد.
    # بنابراین برای خوراک داخلی به زمینه جست‌وجو اعتماد می‌کنیم و فقط
    # خبرهای آشکارا مربوط به ورزش دیگر را کنار می‌گذاریم.
    if category == "iran":
        if any(term in text for term in non_football_signals) and not any(
            term in text for term in football_signals
        ):
            return False
        return True

    # خبر خارجی فقط با نشانه روشن فوتبال در عنوان یا خلاصه پذیرفته می‌شود.
    return any(term in text for term in FOOTBALL_TERMS)

def collect_articles():
    articles = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    fetched = 0
    for feed_name, url, category in FEEDS:
        try:
            response = SESSION.get(url, timeout=20)
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            for entry in feed.entries:
                title = clean_text(entry.get("title", ""))
                link = entry.get("link", "").strip()
                if not title or not link:
                    continue
                published = parse_date(entry)
                if published < cutoff:
                    continue
                fetched += 1
                publisher = entry.get("source", {}).get("title", "") if isinstance(entry.get("source"), dict) else ""
                publisher = clean_text(publisher) or feed_name
                identity = entry.get("id") or entry.get("guid") or link
                summary = clean_text(entry.get("summary", "") or entry.get("description", ""))
                if not is_relevant_football_article(title, summary, category, feed_name):
                    continue
                articles.append({
                    "id": str(identity), "source": publisher, "title": title,
                    "summary": summary, "link": link, "published": published,
                    "category": category,
                })
        except Exception as exc:
            print(f"خطا در دریافت {feed_name}: {exc}")
    # حذف خبرهای تکراری که در چند جست‌وجو دیده شده‌اند
    unique = {}
    for article in articles:
        key = article["link"].split("?")[0].rstrip("/")
        if key not in unique or article["published"] > unique[key]["published"]:
            unique[key] = article
    result = sorted(unique.values(), key=lambda item: item["published"], reverse=True)
    print(f"خبرهای دریافت‌شده از خوراک‌ها: {fetched} | پس از حذف تکراری‌ها: {len(result)}")
    return result

def send_message(message):
    response = SESSION.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHANNEL, "text": message, "parse_mode": "HTML",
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
    summary = html.escape(translate_to_persian(article["summary"])[:650].strip())
    source = html.escape(article["source"])
    link = html.escape(article["link"], quote=True)
    label = "فوتبال ایران" if article["category"] == "iran" else "فوتبال جهان"
    message = f"🇮🇷 <b>{label}</b>\n⚽ <b>{title}</b>\n\n"
    if summary:
        message += f"{summary}\n\n"
    message += f"منبع: {source}\n🔗 <a href=\"{link}\">متن کامل خبر</a>\n\n"
    message += "<i>فوتبال‌نما | رسانه هواداران فوتبال</i>"
    return message

def publish_manual_queue():
    queue_file = "manual_queue.json"
    queue = load_json(queue_file, [])
    if not queue:
        print("صف انتشار دستی خالی است.")
        return 0
    remaining = []
    posted = 0
    for article in queue:
        try:
            title = html.escape(clean_text(article.get("title", "")))
            url = html.escape(article.get("url", ""), quote=True)
            source = html.escape(article.get("source", "آخرین خبر"))
            category = html.escape(article.get("category", "فوتبال ایران"))
            if not title or not url:
                continue
            message = (
                f"🇮🇷 <b>{category}</b>\n"
                f"⚽ <b>{title}</b>\n\n"
                f"منبع: {source}\n"
                f"🔗 <a href=\"{url}\">متن کامل خبر</a>\n\n"
                "<i>فوتبال‌نما | رسانه هواداران فوتبال</i>"
            )
            result = send_message(message)
            message_id = result.get("result", {}).get("message_id")
            posted += 1
            print(f"انتشار خبر دستی تأیید شد: message_id={message_id} | {title}")
            time.sleep(2)
        except Exception as exc:
            print(f"انتشار خبر دستی ناموفق بود و در صف باقی می‌ماند: {exc}")
            remaining.append(article)
    save_json(queue_file, remaining)
    print(f"گزارش خبرهای دستی: {posted} منتشر شد | {len(remaining)} در صف باقی ماند.")
    return posted

def main():
    if not TOKEN:
        sys.exit("خطا: TELEGRAM_BOT_TOKEN در GitHub Secrets تنظیم نشده است.")
    manual_posted = publish_manual_queue()
    if manual_posted:
        return
    seen = set(load_json(STATE_FILE, []))
    history = load_json(HISTORY_FILE, [])[-HISTORY_WINDOW:]
    articles = collect_articles()
    fresh = [a for a in articles if a["id"] not in seen]
    iran_news = [a for a in fresh if a["category"] == "iran"]
    foreign_news = [a for a in fresh if a["category"] == "foreign"]
    selected = iran_news[:MAX_POSTS_PER_RUN]
    remaining = MAX_POSTS_PER_RUN - len(selected)

    foreign_count = sum(1 for item in history if item == "foreign")
    total_count = len(history)
    while remaining and foreign_news:
        if (foreign_count + 1) / max(total_count + 1, 1) <= MAX_FOREIGN_SHARE:
            selected.append(foreign_news.pop(0))
            foreign_count += 1
            total_count += 1
            remaining -= 1
        else:
            break

    print(f"خبر تازه: {len(fresh)} | داخلی: {len(iran_news)} | خارجی: {len(foreign_news)} | انتخاب‌شده: {len(selected)}")
    if not selected:
        print("علت عدم انتشار: خبر تازه و واجد شرایطی در خوراک‌های بررسی‌شده باقی نمانده است.")
        return

    posted = 0
    for article in selected:
        result = send_message(make_post(article))
        message_id = result.get("result", {}).get("message_id")
        seen.add(article["id"])
        history.append(article["category"])
        history = history[-HISTORY_WINDOW:]
        posted += 1
        print(f"انتشار تأیید شد: message_id={message_id} | منبع={article['source']} | عنوان={article['title']}")
        time.sleep(2)

    save_json(STATE_FILE, sorted(seen)[-5000:])
    save_json(HISTORY_FILE, history)
    print(f"گزارش نهایی: {posted} خبر با پاسخ موفق Telegram API منتشر شد.")

if __name__ == "__main__":
    main()
