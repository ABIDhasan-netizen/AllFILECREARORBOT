import os
import io
import logging
import urllib.request
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image

# ==================================================================
# আপনার টোকেন এবং লিংক (এখানে পরিবর্তন করার দরকার নেই)
# ==================================================================
BOT_TOKEN = "9009894013:AAFYCaXhyC2FbAc9SPYU8mRRCiurm_Sb_i0"
WEBHOOK_URL = "https://allfilecrearorbot.onrender.com"
PORT = int(os.environ.get("PORT", 10000))

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# PDF তৈরির ফাংশন
# ------------------------------------------------------------------
def create_pdf_from_image(image_bytes: bytes) -> bytes:
    img = Image.open(io.BytesIO(image_bytes))
    img_width, img_height = img.size
    page_width, page_height = A4
    margin = 50
    available_width = page_width - 2 * margin
    available_height = page_height - 2 * margin
    scale = min(available_width / img_width, available_height / img_height)
    new_width = img_width * scale
    new_height = img_height * scale
    x = (page_width - new_width) / 2
    y = (page_height - new_height) / 2

    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    c.drawImage(ImageReader(io.BytesIO(image_bytes)), x, y, width=new_width, height=new_height, preserveAspectRatio=True)
    c.showPage()
    c.save()
    return pdf_buffer.getvalue()

def create_pdf_from_text(text: str) -> bytes:
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    page_width, page_height = A4
    c.setFont("Helvetica", 12)
    margin = 50
    line_height = 16
    max_width = page_width - 2 * margin

    lines = []
    current_line = ""
    for word in text.split():
        test_line = f"{current_line} {word}".strip()
        if c.stringWidth(test_line, "Helvetica", 12) <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    y = page_height - margin - 12
    for line in lines:
        if y < margin:
            c.showPage()
            c.setFont("Helvetica", 12)
            y = page_height - margin - 12
        c.drawString(margin, y, line)
        y -= line_height

    c.showPage()
    c.save()
    return pdf_buffer.getvalue()

# ------------------------------------------------------------------
# বটের বাটন ও মেসেজ হ্যান্ডলার
# ------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [
        [InlineKeyboardButton("📄 PDF", callback_data="menu_pdf"), InlineKeyboardButton("🌐 Website", callback_data="menu_website")],
    ]
    await update.message.reply_text("👋 স্বাগতম! নিচের অপশন থেকে বেছে নিন:", reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("🖼️ Photo to PDF", callback_data="pdf_photo"), InlineKeyboardButton("📝 Text to PDF", callback_data="pdf_text")],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data="back_menu")],
    ]
    await query.edit_message_text("📄 PDF এর জন্য একটি অপশন বেছে নিন:", reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_website(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("📥 Source Code Download", callback_data="web_source")],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data="back_menu")],
    ]
    await query.edit_message_text("🌐 Website এর জন্য অপশন বেছে নিন:", reply_markup=InlineKeyboardMarkup(keyboard))

async def back_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("📄 PDF", callback_data="menu_pdf"), InlineKeyboardButton("🌐 Website", callback_data="menu_website")],
    ]
    await query.edit_message_text("👋 মেইন মেনু:", reply_markup=InlineKeyboardMarkup(keyboard))

async def pdf_photo_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    context.user_data["awaiting"] = "photo"
    await update.callback_query.edit_message_text("📸 দয়া করে যে ছবিটি PDF করতে চান, সেটি পাঠান।")

async def pdf_text_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    context.user_data["awaiting"] = "text"
    await update.callback_query.edit_message_text("📝 দয়া করে যে টেক্সটটি PDF করতে চান, সেটি টাইপ করে পাঠান।")

async def web_source_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    context.user_data["awaiting"] = "source_url"
    await update.callback_query.edit_message_text("🔗 যে ওয়েবসাইটের সোর্স কোড ডাউনলোড করতে চান, তার URL পাঠান।")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    awaiting = context.user_data.get("awaiting")
    if not awaiting:
        await update.message.reply_text("🤖 দয়া করে /start কমান্ড দিয়ে শুরু করুন।")
        return

    if awaiting == "photo" and update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
        image_bytes = await photo_file.download_as_bytearray()
        try:
            pdf_bytes = create_pdf_from_image(bytes(image_bytes))
            await update.message.reply_document(document=io.BytesIO(pdf_bytes), filename="photo.pdf", caption="✅ আপনার PDF তৈরি হয়েছে।")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ PDF তৈরি করা যায়নি। অন্য ছবি চেষ্টা করুন।")
        context.user_data.pop("awaiting", None)

    elif awaiting == "text" and update.message.text:
        try:
            pdf_bytes = create_pdf_from_text(update.message.text)
            await update.message.reply_document(document=io.BytesIO(pdf_bytes), filename="text.pdf", caption="✅ আপনার PDF তৈরি হয়েছে।")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ PDF তৈরি করা যায়নি।")
        context.user_data.pop("awaiting", None)

    elif awaiting == "source_url" and update.message.text:
        url = update.message.text
        if not url.startswith("http"):
            await update.message.reply_text("❌ দয়া করে সঠিক লিংক পাঠান (যেমন: https://google.com)।")
            return
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            html = urllib.request.urlopen(req, timeout=10).read().decode('utf-8', errors='ignore')
            await update.message.reply_document(document=io.BytesIO(html.encode('utf-8')), filename="source.html", caption=f"✅ {url} এর সোর্স কোড।")
        except Exception as e:
            logger.error(e)
            await update.message.reply_text("❌ ওয়েবসাইটটি খুঁজে পাওয়া যায়নি।")
        context.user_data.pop("awaiting", None)

# ------------------------------------------------------------------
# মেইন ফাংশন (বট চালু করা)
# ------------------------------------------------------------------
def main() -> None:
    # Python 3.14 এর Event Loop বাগ ফিক্স করার কোড
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(menu_pdf, pattern="^menu_pdf$"))
    application.add_handler(CallbackQueryHandler(menu_website, pattern="^menu_website$"))
    application.add_handler(CallbackQueryHandler(back_menu, pattern="^back_menu$"))
    application.add_handler(CallbackQueryHandler(pdf_photo_prompt, pattern="^pdf_photo$"))
    application.add_handler(CallbackQueryHandler(pdf_text_prompt, pattern="^pdf_text$"))
    application.add_handler(CallbackQueryHandler(web_source_prompt, pattern="^web_source$"))
    application.add_handler(MessageHandler(filters.PHOTO | filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Starting bot...")
    application.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=BOT_TOKEN,
        webhook_url=f"{WEBHOOK_URL}/{BOT_TOKEN}",
    )

if __name__ == "__main__":
    main()
