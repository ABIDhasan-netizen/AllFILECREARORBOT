import os
import io
import logging
import requests
import qrcode
import urllib.request
import asyncio
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from PIL import Image

# ==================================================================
# কনফিগারেশন
# ==================================================================
BOT_TOKEN = "9009894013:AAFYCaXhyC2FbAc9SPYU8mRRCiurm_Sb_i0"
WEBHOOK_URL = "https://allfilecrearorbot.onrender.com"
PORT = int(os.environ.get("PORT", 10000))

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# Reply Keyboards (নিচের বাটনগুলো)
# ------------------------------------------------------------------
MAIN_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("📄 PDF"), KeyboardButton("🌐 Website")],
    [KeyboardButton("📱 QR Code")]
], resize_keyboard=True)

PDF_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("🖼️ Photo to PDF")],
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

WEB_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("📥 Source Code"), KeyboardButton("📸 Screenshot")],
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

QR_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("🔗 Link QR"), KeyboardButton("📶 WiFi QR")],
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

BACK_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

# ------------------------------------------------------------------
# PDF জেনারেটর (Pillow দিয়ে ক্রিস্টাল ক্লিয়ার)
# ------------------------------------------------------------------
def create_pdf_from_images(image_bytes_list: list) -> bytes:
    images = []
    for img_byte in image_bytes_list:
        img = Image.open(io.BytesIO(img_byte))
        # RGB কনভার্ট করা (CMYK বা PNG এর জন্য)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        images.append(img)
    
    pdf_buffer = io.BytesIO()
    if images:
        # প্রথম ছবিটি সেভ করবে এবং বাকিগুলো অ্যাপেন্ড করবে
        images[0].save(pdf_buffer, format="PDF", save_all=True, append_images=images[1:])
    
    return pdf_buffer.getvalue()

# ------------------------------------------------------------------
# QR জেনারেটর
# ------------------------------------------------------------------
def generate_qr(data: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()

# ------------------------------------------------------------------
# বটের মেইন হ্যান্ডলার
# ------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await update.message.reply_text("👋 স্বাগতম! নিচের মেনু থেকে বেছে নিন:", reply_markup=MAIN_MENU)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text
    state = context.user_data.get("state")

    # ----- নেভিগেশন বাটন -----
    if text == "⬅️ Back to Menu":
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)
        return
    elif text == "📄 PDF":
        context.user_data.clear()
        await update.message.reply_text("📄 PDF অপশন:", reply_markup=PDF_MENU)
        return
    elif text == "🌐 Website":
        context.user_data.clear()
        await update.message.reply_text("🌐 Website অপশন:", reply_markup=WEB_MENU)
        return
    elif text == "📱 QR Code":
        context.user_data.clear()
        await update.message.reply_text("📱 QR Code অপশন:", reply_markup=QR_MENU)
        return

    # ----- PDF ফ্লো -----
    elif text == "🖼️ Photo to PDF":
        context.user_data["state"] = "waiting_for_photos"
        context.user_data["photos"] = []
        await update.message.reply_text("📸 ছবি পাঠান। আপনি একাধিক ছবি পাঠাতে পারেন। সব পাঠানো শেষ হলে '✅ Done' লিখুন।", reply_markup=ReplyKeyboardMarkup([[KeyboardButton("✅ Done")], [KeyboardButton("⬅️ Back to Menu")]], resize_keyboard=True))
        return
    elif text == "✅ Done" and state == "waiting_for_photos":
        photos = context.user_data.get("photos", [])
        if not photos:
            await update.message.reply_text("❌ আপনি কোনো ছবি পাঠাননি।", reply_markup=PDF_MENU)
            return
        await update.message.reply_text("⏳ আপনার PDF তৈরি হচ্ছে, একটু অপেক্ষা করুন...")
        try:
            pdf_bytes = create_pdf_from_images(photos)
            await update.message.reply_document(document=io.BytesIO(pdf_bytes), filename="images.pdf", caption="✅ আপনার PDF তৈরি হয়েছে।")
        except Exception as e:
            logger.error(f"PDF Error: {e}")
            await update.message.reply_text("❌ PDF তৈরি করা যায়নি।")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)
        return

    # ----- Website ফ্লো -----
    elif text == "📥 Source Code":
        context.user_data["state"] = "waiting_for_source_url"
        await update.message.reply_text("🔗 ওয়েবসাইটের লিংক দিন (যেমন: example.com):", reply_markup=BACK_MENU)
        return
    elif text == "📸 Screenshot":
        context.user_data["state"] = "waiting_for_screenshot_url"
        await update.message.reply_text("🔗 ওয়েবসাইটের লিংক দিন (যেমন: example.com):", reply_markup=BACK_MENU)
        return

    # ----- QR ফ্লো -----
    elif text == "🔗 Link QR":
        context.user_data["state"] = "waiting_for_qr_link"
        await update.message.reply_text("🔗 যে লিংকের QR Code বানাতে চান, সেটি দিন:", reply_markup=BACK_MENU)
        return
    elif text == "📶 WiFi QR":
        context.user_data["state"] = "waiting_for_qr_wifi"
        await update.message.reply_text("📶 WiFi-এর নাম এবং পাসওয়ার্ড দিন এভাবে: `WiFiName, Password`", reply_markup=BACK_MENU)
        return

    # ----- স্টেট অনুযায়ী ইনপুট প্রসেস -----
    if state == "waiting_for_source_url":
        url = text
        if not url.startswith("http"):
            url = "https://" + url
        await update.message.reply_text("⏳ সোর্স কোড আনা হচ্ছে...")
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', errors='ignore')
            await update.message.reply_document(document=io.BytesIO(html.encode('utf-8')), filename="source.html", caption=f"✅ {url} এর সোর্স কোড।")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ ওয়েবসাইটটি খুঁজে পাওয়া যায়নি।")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_screenshot_url":
        url = text
        if not url.startswith("http"):
            url = "https://" + url
        await update.message.reply_text("⏳ স্ক্রিনশট নেওয়া হচ্ছে...")
        try:
            # ফ্রি API (কোনো key লাগে না)
            api_url = f"https://api.microlink.io/?url={url}&screenshot=true&meta=false&embed=screenshot.url"
            response = requests.get(api_url, timeout=30)
            if response.status_code == 200:
                await update.message.reply_photo(photo=io.BytesIO(response.content), caption=f"📸 {url} এর স্ক্রিনশট।")
            else:
                await update.message.reply_text("❌ স্ক্রিনশট নিতে সমস্যা হয়েছে।")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ স্ক্রিনশট নিতে সমস্যা হয়েছে।")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_qr_link":
        url = text
        try:
            qr_bytes = generate_qr(url)
            await update.message.reply_photo(photo=io.BytesIO(qr_bytes), caption=f"✅ QR Code তৈরি হয়েছে: {url}")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ QR তৈরি করা যায়নি।")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_qr_wifi":
        if "," in text:
            ssid, password = text.split(",", 1)
            wifi_data = f"WIFI:T:WPA;S:{ssid.strip()};P:{password.strip()};;"
            try:
                qr_bytes = generate_qr(wifi_data)
                await update.message.reply_photo(photo=io.BytesIO(qr_bytes), caption=f"✅ WiFi QR তৈরি হয়েছে: {ssid.strip()}")
            except Exception as e:
                logger.error(e)
                await update.message.reply_text("❌ QR তৈরি করা যায়নি।")
        else:
            await update.message.reply_text("❌ ফরম্যাট ভুল। এভাবে দিন: `WiFiName, Password`")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # ছবি কালেক্ট করা
    if context.user_data.get("state") == "waiting_for_photos":
        photo_file = await update.message.photo[-1].get_file()
        image_bytes = await photo_file.download_as_bytearray()
        context.user_data.setdefault("photos", []).append(bytes(image_bytes))
        await update.message.reply_text(f"✅ ছবি যোগ হয়েছে ({len(context.user_data['photos'])} টি)। আরও পাঠান অথবা '✅ Done' লিখুন।")

# ------------------------------------------------------------------
# মেইন
# ------------------------------------------------------------------
def main() -> None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Starting bot...")
    application.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=BOT_TOKEN,
        webhook_url=f"{WEBHOOK_URL}/{BOT_TOKEN}",
    )

if __name__ == "__main__":
    main()
