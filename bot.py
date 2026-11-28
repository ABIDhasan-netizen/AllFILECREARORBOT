import os
import io
import logging
import requests
import qrcode
import zipfile
import pyzipper
import asyncio
import urllib.parse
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
    [KeyboardButton("📦 ZIP File"), KeyboardButton("📱 QR Code")],
    [KeyboardButton("🤖 Ask AI"), KeyboardButton("👨‍💻 Developer")]
], resize_keyboard=True)

PDF_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("🖼️ Photo to PDF")],
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

WEB_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("📥 Source Code"), KeyboardButton("📸 Screenshot")],
    [KeyboardButton("⬅️ Back to Menu")]
], resize_keyboard=True)

ZIP_MENU = ReplyKeyboardMarkup([
    [KeyboardButton("🔐 Password ZIP"), KeyboardButton("🔓 No Password ZIP")],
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
# PDF জেনারেটর (হাই কোয়ালিটি)
# ------------------------------------------------------------------
def create_pdf_from_images(image_bytes_list: list) -> bytes:
    images = []
    for img_byte in image_bytes_list:
        img = Image.open(io.BytesIO(img_byte))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        images.append(img)
    
    pdf_buffer = io.BytesIO()
    if images:
        # resolution=300.0 দিলে পিডিএফ একদম ক্রিস্টাল ক্লিয়ার হয়
        images[0].save(pdf_buffer, format="PDF", save_all=True, append_images=images[1:], resolution=300.0)
    
    return pdf_buffer.getvalue()

# ------------------------------------------------------------------
# QR জেনারেটর (লিংক ও ওয়াইফাই)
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
# অটোমেটিক PDF তৈরির ফাংশন (ব্যাকগ্রাউন্ডে চলবে)
# ------------------------------------------------------------------
async def auto_generate_pdf(context: ContextTypes.DEFAULT_TYPE) -> None:
    job = context.job
    chat_id = job.chat_id
    files = context.user_data.get("files", [])
    if not files:
        return

    await context.bot.send_message(chat_id=chat_id, text="⏳ আপনার হাই-কোয়ালিটি PDF তৈরি হচ্ছে, অপেক্ষা করুন...")
    try:
        pdf_bytes = create_pdf_from_images(files)
        await context.bot.send_document(chat_id=chat_id, document=io.BytesIO(pdf_bytes), filename="images.pdf", caption="✅ আপনার PDF তৈরি হয়েছে। (সেরা কোয়ালিটি)")
    except Exception as e:
        logger.error(f"PDF Error: {e}")
        await context.bot.send_message(chat_id=chat_id, text=f"❌ PDF Error: {str(e)}")
    
    context.user_data.clear()
    await context.bot.send_message(chat_id=chat_id, text="👋 মেইন মেনু:", reply_markup=MAIN_MENU)

# ------------------------------------------------------------------
# মেসেজ হ্যান্ডলার
# ------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await update.message.reply_text("👋 স্বাগতম! নিচের মেনু থেকে বেছে নিন:", reply_markup=MAIN_MENU)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text
    state = context.user_data.get("state")

    # ----- নেভিগেশন -----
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
    elif text == "📦 ZIP File":
        context.user_data.clear()
        await update.message.reply_text("📦 ZIP অপশন বেছে নিন:", reply_markup=ZIP_MENU)
        return
    elif text == "📱 QR Code":
        context.user_data.clear()
        await update.message.reply_text("📱 QR Code অপশন:", reply_markup=QR_MENU)
        return
    elif text == "👨‍💻 Developer":
        await update.message.reply_text("👨‍💻 ডেভেলপার: @DevAbid\n\nযোগাযোগ করতে পারেন।", reply_markup=MAIN_MENU)
        return

    # ----- PDF ফ্লো -----
    elif text == "🖼️ Photo to PDF":
        context.user_data["state"] = "waiting_for_photos"
        context.user_data["files"] = []
        await update.message.reply_text("📸 ছবিগুলো পাঠান। আপনি ছবি 'Photo' বা 'File' হিসেবে পাঠাতে পারেন। ছবি পাঠানো শেষ হলে বট নিজে থেকেই PDF বানিয়ে দেবে।", reply_markup=BACK_MENU)
        return

    # ----- ZIP ফ্লো -----
    elif text == "🔐 Password ZIP":
        context.user_data["state"] = "waiting_for_zip_files"
        context.user_data["zip_password_mode"] = True
        context.user_data["files"] = []
        await update.message.reply_text("📂 ফাইলগুলো পাঠান। সব শেষ হলে '✅ Done' লিখুন।", reply_markup=ReplyKeyboardMarkup([[KeyboardButton("✅ Done")], [KeyboardButton("⬅️ Back to Menu")]], resize_keyboard=True))
        return
    elif text == "🔓 No Password ZIP":
        context.user_data["state"] = "waiting_for_zip_files"
        context.user_data["zip_password_mode"] = False
        context.user_data["files"] = []
        await update.message.reply_text("📂 ফাইলগুলো পাঠান। সব শেষ হলে '✅ Done' লিখুন।", reply_markup=ReplyKeyboardMarkup([[KeyboardButton("✅ Done")], [KeyboardButton("⬅️ Back to Menu")]], resize_keyboard=True))
        return
    elif text == "✅ Done" and state == "waiting_for_zip_files":
        files = context.user_data.get("files", [])
        if not files:
            await update.message.reply_text("❌ আপনি কোনো ফাইল পাঠাননি।")
            return
        if context.user_data.get("zip_password_mode"):
            context.user_data["state"] = "waiting_for_zip_password"
            await update.message.reply_text("🔐 ZIP ফাইলের জন্য একটি পাসওয়ার্ড দিন:", reply_markup=BACK_MENU)
        else:
            await update.message.reply_text("⏳ আপনার ZIP ফাইল তৈরি হচ্ছে...")
            await create_and_send_zip(update, context, files, None)
        return
    elif state == "waiting_for_zip_password":
        password = text
        files = context.user_data.get("files", [])
        await update.message.reply_text("⏳ পাসওয়ার্ড যুক্ত ZIP তৈরি হচ্ছে...")
        await create_and_send_zip(update, context, files, password)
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

    # ----- AI ফ্লো -----
    elif text == "🤖 Ask AI":
        context.user_data["state"] = "waiting_for_ai"
        await update.message.reply_text("🤖 আপনি কী জানতে চান বা কী কোড করতে চান? বিস্তারিত লিখুন:", reply_markup=BACK_MENU)
        return

    # ==========================================================
    # স্টেট প্রসেসিং (ইনপুট নেওয়া)
    # ==========================================================
    if state == "waiting_for_source_url":
        url = text if text.startswith("http") else "https://" + text
        await update.message.reply_text("⏳ সোর্স কোড আনা হচ্ছে...")
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
            response = requests.get(url, headers=headers, timeout=15)
            if response.status_code == 200:
                response.encoding = response.apparent_encoding
                await update.message.reply_document(document=io.BytesIO(response.text.encode('utf-8')), filename="source.html", caption=f"✅ {url} এর সোর্স কোড।")
            else:
                await update.message.reply_text(f"❌ HTTP Error {response.status_code}: {response.reason}")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_screenshot_url":
        context.user_data["screenshot_url"] = text if text.startswith("http") else "https://" + text
        context.user_data["state"] = "waiting_for_screenshot_count"
        await update.message.reply_text("🔢 কতগুলো স্ক্রিনশট চান? (যেমন: 1 বা 3 বা 5 সংখ্যাটি লিখুন):", reply_markup=BACK_MENU)

    elif state == "waiting_for_screenshot_count":
        if not text.isdigit():
            await update.message.reply_text("❌ দয়া করে শুধু সংখ্যা লিখুন (যেমন: 1 বা 3)।")
            return
        count = int(text)
        url = context.user_data.get("screenshot_url")
        await update.message.reply_text(f"⏳ {count} টি স্ক্রিনশট নেওয়া হচ্ছে, অপেক্ষা করুন...")
        
        api_url = f"https://api.microlink.io/?url={url}&screenshot=true&meta=false&embed=screenshot.url&fullPage=true"
        
        for i in range(count):
            try:
                response = requests.get(api_url, timeout=40)
                if response.status_code == 200:
                    await update.message.reply_photo(photo=io.BytesIO(response.content), caption=f"📸 {url} (ছবি {i+1}/{count})")
                else:
                    await update.message.reply_text(f"❌ HTTP Error {response.status_code}: {response.reason}")
            except Exception as e:
                await update.message.reply_text(f"❌ Error: {str(e)}")
                
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_qr_link":
        url = text if text.startswith("http") else "https://" + text
        try:
            qr_bytes = generate_qr(url)
            await update.message.reply_photo(photo=io.BytesIO(qr_bytes), caption=f"✅ QR Code: {url}")
        except Exception as e:
            await update.message.reply_text(f"❌ QR Error: {str(e)}")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_qr_wifi":
        if "," in text:
            ssid, password = text.split(",", 1)
            wifi_data = f"WIFI:T:WPA;S:{ssid.strip()};P:{password.strip()};;"
            try:
                qr_bytes = generate_qr(wifi_data)
                await update.message.reply_photo(photo=io.BytesIO(qr_bytes), caption=f"✅ WiFi QR: {ssid.strip()}")
            except Exception as e:
                await update.message.reply_text(f"❌ QR Error: {str(e)}")
        else:
            await update.message.reply_text("❌ ফরম্যাট ভুল। এভাবে দিন: `WiFiName, Password`")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

    elif state == "waiting_for_ai":
        await update.message.reply_text("⏳ AI উত্তর তৈরি করছে, একটু অপেক্ষা করুন...")
        try:
            encoded_prompt = urllib.parse.quote(text)
            res = requests.get(f"https://text.pollinations.ai/{encoded_prompt}", timeout=40)
            if res.status_code == 200:
                ai_text = res.text
                # মেসেজ যদি ৪০০০ অক্ষরের বেশি হয়, তবে ভেঙে পাঠাবে
                for i in range(0, len(ai_text), 4000):
                    await update.message.reply_text(ai_text[i:i+4000])
            else:
                await update.message.reply_text(f"❌ AI Error: HTTP {res.status_code}")
        except Exception as e:
            await update.message.reply_text(f"❌ AI Connection Error: {str(e)}")
        context.user_data.clear()
        await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

# ------------------------------------------------------------------
# ফাইল কালেক্ট করার হ্যান্ডলার (ছবি ও ডকুমেন্ট)
# ------------------------------------------------------------------
async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state = context.user_data.get("state")
    
    if state in ["waiting_for_photos", "waiting_for_zip_files"]:
        file_obj = None
        if update.message.photo:
            file_obj = await update.message.photo[-1].get_file()
        elif update.message.document:
            file_obj = await update.message.document.get_file()
            
        if file_obj:
            file_bytes = await file_obj.download_as_bytearray()
            context.user_data.setdefault("files", []).append(bytes(file_bytes))
            
            if state == "waiting_for_photos":
                # আগের জব থাকলে বাতিল করা
                if "pdf_job" in context.user_data:
                    context.user_data["pdf_job"].schedule_removal()
                
                # নতুন জব শিডিউল করা (৩ সেকেন্ড পর অটো PDF বানাবে)
                job = context.job_queue.run_once(auto_generate_pdf, 3.0, chat_id=update.effective_chat.id)
                context.user_data["pdf_job"] = job
                # স্প্যাম এড়াতে এখানে আলাদা করে কোনো মেসেজ দেওয়া হচ্ছে না, শুধু ছবি নিচ্ছে
            elif state == "waiting_for_zip_files":
                await update.message.reply_text(f"✅ ফাইল যুক্ত হয়েছে ({len(context.user_data['files'])} টি)। আরও পাঠান অথবা '✅ Done' দিন।")

# ------------------------------------------------------------------
# ZIP তৈরি ও পাঠানোর ফাংশন
# ------------------------------------------------------------------
async def create_and_send_zip(update: Update, context: ContextTypes.DEFAULT_TYPE, files: list, password: str = None):
    zip_buffer = io.BytesIO()
    try:
        if password:
            with pyzipper.AESZipFile(zip_buffer, 'w', compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as zf:
                zf.setpassword(password.encode('utf-8'))
                for i, f_bytes in enumerate(files):
                    zf.writestr(f"file_{i+1}", f_bytes)
            filename = "protected_files.zip"
            caption = "✅ পাসওয়ার্ড প্রোটেক্টেড ZIP তৈরি হয়েছে।"
        else:
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
                for i, f_bytes in enumerate(files):
                    zf.writestr(f"file_{i+1}", f_bytes)
            filename = "files.zip"
            caption = "✅ আপনার ZIP ফাইল তৈরি হয়েছে।"

        await update.message.reply_document(document=io.BytesIO(zip_buffer.getvalue()), filename=filename, caption=caption)
    except Exception as e:
        logger.error(f"ZIP Error: {e}")
        await update.message.reply_text(f"❌ ZIP Error: {str(e)}")
    
    context.user_data.clear()
    await update.message.reply_text("👋 মেইন মেনু:", reply_markup=MAIN_MENU)

# ------------------------------------------------------------------
# মেইন ফাংশন
# ------------------------------------------------------------------
def main() -> None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, handle_file))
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
