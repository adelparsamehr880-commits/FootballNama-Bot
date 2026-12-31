import json
import os
import glob
import requests
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL = "@FootballNamaNews"
QUEUE_FILE = "publish_queue.json"
IMAGE_FILE = "footballnama_table.png"

def fa(text):
    return get_display(arabic_reshaper.reshape(str(text)))

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    matches = glob.glob("/usr/share/fonts/**/*Arabic*.*tf", recursive=True)
    if matches:
        return ImageFont.truetype(matches[0], size)
    raise RuntimeError("Persian font not found on runner.")

def centered(draw, text, xy, fnt, fill):
    draw.text(xy, fa(text), font=fnt, fill=fill, anchor="mm", direction="rtl")

def draw_group(draw, y, title, rows, fonts):
    x0, x1 = 42, 1038
    widths = [58, 244, 76, 65, 70, 65, 72, 72, 92, 94]
    headers = ["رتبه", "تیم", "بازی", "برد", "مساوی", "باخت", "گل زده", "گل خورده", "تفاضل", "امتیاز"]
    top = y + 88
    rh = 62
    draw.rounded_rectangle((x0, y, x1, top + rh * (len(rows) + 1) + 18), radius=24,
                           fill="#f7f8fc", outline="#d9b45b", width=4)
    draw.rounded_rectangle((x0, y, x1, y + 70), radius=22, fill="#12366b")
    draw.rectangle((x0, y + 45, x1, y + 70), fill="#12366b")
    centered(draw, title, (540, y + 35), fonts["section"], "#f6d77e")
    right = x1 - 15
    cells = []
    for w in widths:
        left = right - w
        cells.append((left, right))
        right = left
    for j, label in enumerate(headers):
        left, right = cells[j]
        draw.rectangle((left, top, right, top + rh), fill="#dce6f6", outline="#a9b8cf", width=2)
        centered(draw, label, ((left + right)//2, top + rh//2), fonts["small"], "#10254b")
    for i, row in enumerate(rows):
        yy = top + rh * (i + 1)
        bg = "#ffffff" if i % 2 == 0 else "#edf2fa"
        for j, value in enumerate(row):
            left, right = cells[j]
            draw.rectangle((left, yy, right, yy + rh), fill=bg, outline="#c4cfdf", width=2)
            fnt = fonts["team"] if j == 1 else fonts["number"]
            centered(draw, value, ((left + right)//2, yy + rh//2), fnt, "#0b2450")

def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured in GitHub Secrets.")
    with open(QUEUE_FILE, "r", encoding="utf-8") as file:
        post = json.load(file)
    groups = post.get("groups")
    if not groups or len(groups) != 2:
        raise RuntimeError("Queue must contain exactly two standings groups.")

    W, H = 1080, 1570
    image = Image.new("RGB", (W, H), "#091a38")
    draw = ImageDraw.Draw(image)
    for yy in range(H):
        t = yy / H
        c1, c2 = (5, 17, 43), (13, 39, 78)
        color = tuple(int(c1[k] * (1-t) + c2[k] * t) for k in range(3))
        draw.line((0, yy, W, yy), fill=color)
    draw.ellipse((-260, -380, 1340, 430), fill="#102d59", outline="#d8b45a", width=7)

    fonts = {
        "title": font(58, True), "subtitle": font(36, True),
        "section": font(34, True), "small": font(17, True),
        "team": font(19, True), "number": font(21, True),
        "footer": font(25, True), "note": font(19, False)
    }
    centered(draw, "جام پیشکسوتان منگشت", (540, 92), fonts["title"], "#fff4d5")
    centered(draw, "جدول رده‌بندی مسابقات", (540, 170), fonts["subtitle"], "#e8c66e")
    centered(draw, "وضعیت دو گروه پس از هفته نخست", (540, 225), fonts["note"], "#d4e0f3")

    draw_group(draw, 275, "گروه اول", groups[0]["rows"], fonts)
    draw_group(draw, 920, "گروه دوم", groups[1]["rows"], fonts)

    draw.rounded_rectangle((90, 1530, 990, 1565), radius=14, fill="#12366b", outline="#d8b45a", width=2)
    centered(draw, "فوتبال‌نما  |  t.me/FootballNamaNews", (540, 1547), fonts["note"], "#fff4d5")
    image.save(IMAGE_FILE, "PNG", optimize=True)

    caption = post.get("caption", "🏆 جدول رده‌بندی دو گروه جام پیشکسوتان منگشت پس از هفته نخست\n📢 فوتبال‌نما | https://t.me/FootballNamaNews")
    endpoint = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
    with open(IMAGE_FILE, "rb") as photo:
        response = requests.post(endpoint, data={
            "chat_id": CHANNEL,
            "caption": caption,
            "parse_mode": "HTML",
        }, files={"photo": (IMAGE_FILE, photo, "image/png")}, timeout=60)
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    print(f"Published photo post_id={post.get('post_id', 'unspecified')} message_id={result['result']['message_id']}")

if __name__ == "__main__":
    main()
