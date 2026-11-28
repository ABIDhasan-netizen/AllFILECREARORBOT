import os
import io
import logging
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

# ------------------------------------------------------------------
#  লগিং সেটআপ
# ------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
#  টোকেন ও অন্যান্য কনফিগারেশন
# ------------------------------------------------------------------
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable not set")

# Render থেকে PORT নেওয়া হবে, ডিফল্ট 10000
PORT = int(os.environ.get("PORT", 10000))

# Render-এ ডিপ্লয় করার পর আপনার সার্ভিসের URL
# উদাহরণ: https://my-bot.onrender.com
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")
if not WEBHOOK_URL:
    raise ValueError("WEBHOOK_URL environment variable not set")

# ------------------------------------------------------------------
#  PDF তৈরির ফাংশন
# ------------------------------------------------------------------
def create_pdf_from_image(image_bytes: bytes) -> bytes:
    """
    একটি ছবিকে A4 পেজের PDF-এ রূপান্তর করে।
    ছবিটি অনুপাত ঠিক রেখে পেজের মাঝখানে বসানো হয়।
    """
    # ছবিটি লোড করে তার মাপ বের করা
    img = Image.open(io.BytesIO(image_bytes))
    img_width, img_height = img.size

    # A4 পেজের মাপ (পয়েন্টে)
    page_width, page_height = A4  # 595.27 x 841.89 points

    # পেজের ভেতরে মার্জিন
    margin = 50  # points

    # ছবিটি যাতে পেজে ফিট করে, সেইভাবে স্কেল করা
    available_width = page_width - 2 * margin
    available_height = page_height - 2 * margin

    # অনুপাত ঠিক রেখে স্কেল ফ্যাক্টর বের করা
    scale = min(available_width / img_width, available_height / img_height)
    new_width = img_width * scale
    new_height = img_height * scale

    # ছবিটি পেজের মাঝখানে বসানোর জন্য x, y পজিশন
    x = (page_width - new_width) / 2
    y = (page_height - new_height) / 2

    # PDF তৈরি করা
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    c.drawImage(
        ImageReader(io.BytesIO(image_bytes)),
        x,
        y,
        width=new_width,
        height=new_height,
        preserveAspectRatio=True,
    )
    c.showPage()
    c.save()
    pdf_buffer.seek(0)
    return pdf_buffer.read()


def create_pdf_from_text(text: str) -> bytes:
    """
    একটি সাধারণ টেক্সট থেকে PDF তৈরি করে।
    """
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    page_width, page_height = A4

    # ফন্ট সেট করা (Helvetica ডিফল্টভাবে উপলব্ধ)
    c.setFont("Helvetica", 12)

    # মার্জিন ও লাইন হাইট
    margin = 50
    line_height = 16
    max_width = page_width - 2 * margin

    # টেক্সটকে লাইনে ভাঙা (খুব সাধারণ ওয়ার্ড র‍্যাপিং)
    lines = []
    current_line = ""
    for word in text.split():
        test_line = f"{current_line} {word}".strip()
        # আনুমানিক টেক্সট প্রস্থ (12pt হেলভেটিকার জন্য)
        if c.stringWidth(test_line, "Helvetica", 12) <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    # প্রতিটি লাইন পেজে লেখা
    y = page_height - margin - 12  # প্রথম লাইনের y পজিশন
    for line in lines:
        if y < margin:  # পেজ শেষ হলে নতুন পেজ
            c.showPage()
            c.setFont("Helvetica", 12)
            y = page_height - margin - 12
        c.drawString(margin, y, line)
        y -= line_height

    c.showPage()
    c.save()
    pdf_buffer.seek(0)
    return pdf_buffer.read()


# ------------------------------------------------------------------
#  বট হ্যান্ডলার
# ------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """`/start` কমান্ড পাঠালে মেইন মেনু দেখায়।"""
    keyboard = [
        [InlineKeyboardButton("📄 PDF", callback_data="menu_pdf")],
        [InlineKeyboardButton("🌐 Website", callback_data="menu_website")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "👋 স্বাগতম! নিচের অপশন থেকে বেছে নিন:",
        reply_markup=reply_markup,
    )


async def menu_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """PDF সাব-মেনু দেখায়।"""
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("🖼️ Photo to PDF", callback_data="pdf_photo")],
        [InlineKeyboardButton("📝 Text to PDF", callback_data="pdf_text")],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data="back_menu")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "📄 PDF এর জন্য একটি অপশন বেছে নিন:",
        reply_markup=reply_markup,
    )


async def menu_website(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Website সাব-মেনু দেখায়।"""
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("📥 Source Code Download", callback_data="web_source")],
        [InlineKeyboardButton("📸 Screenshot Website", callback_data="web_screenshot")],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data="back_menu")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "🌐 Website এর জন্য একটি অপশন বেছে নিন:",
        reply_markup=reply_markup,
    )


async def back_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """মেইন মেনুতে ফিরে যায়।"""
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("📄 PDF", callback_data="menu_pdf")],
        [InlineKeyboardButton("🌐 Website", callback_data="menu_website")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "👋 মেইন মেনু:",
        reply_markup=reply_markup,
    )


async def pdf_photo_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ছবি পাঠানোর জন্য বলে।"""
    query = update.callback_query
    await query.answer()

    context.user_data["awaiting"] = "photo"
    await query.edit_message_text(
        "📸 দয়া করে যে ছবিটি PDF করতে চান, সেটি পাঠান।",
    )


async def pdf_text_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """টেক্সট পাঠানোর জন্য বলে।"""
    query = update.callback_query
    await query.answer()

    context.user_data["awaiting"] = "text"
    await query.edit_message_text(
        "📝 দয়া করে যে টেক্সটটি PDF করতে চান, সেটি টাইপ করে পাঠান।",
    )


async def web_source_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """সোর্স কোড ডাউনলোডের জন্য URL চায়।"""
    query = update.callback_query
    await query.answer()

    context.user_data["awaiting"] = "source_url"
    await query.edit_message_text(
        "🔗 যে ওয়েবসাইটের সোর্স কোড ডাউনলোড করতে চান, তার URL পাঠান।",
    )


async def web_screenshot_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """স্ক্রিনশটের জন্য URL চায়।"""
    query = update.callback_query
    await query.answer()

    context.user_data["awaiting"] = "screenshot_url"
    await query.edit_message_text(
        "🔗 যে ওয়েবসাইটের স্ক্রিনশট নিতে চান, তার URL পাঠান।",
    )


# ------------------------------------------------------------------
#  মেসেজ হ্যান্ডলার (ছবি ও টেক্সট)
# ------------------------------------------------------------------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ব্যবহারকারীর পাঠানো ছবি বা টেক্সট প্রসেস করে।"""
    awaiting = context.user_data.get("awaiting")
    if not awaiting:
        await update.message.reply_text("🤖 দয়া করে /start কমান্ড দিয়ে মেনু থেকে শুরু করুন।")
        return

    if awaiting == "photo" and update.message.photo:
        # সবচেয়ে বড় ছবিটি নেওয়া
        photo_file = await update.message.photo[-1].get_file()
        image_bytes = await photo_file.download_as_bytearray()

        try:
            pdf_bytes = create_pdf_from_image(bytes(image_bytes))
        except Exception as e:
            logger.error("Image PDF creation failed: %s", e)
            await update.message.reply_text("❌ PDF তৈরি করা যায়নি। অন্য ছবি চেষ্টা করুন।")
            return

        # PDF পাঠানো
        await update.message.reply_document(
            document=io.BytesIO(pdf_bytes),
            filename="photo.pdf",
            caption="✅ আপনার PDF তৈরি হয়েছে।",
        )
        # state রিসেট
        context.user_data.pop("awaiting", None)

    elif awaiting == "text" and update.message.text:
        text = update.message.text
        try:
            pdf_bytes = create_pdf_from_text(text)
        except Exception as e:
            logger.error("Text PDF creation failed: %s", e)
            await update.message.reply_text("❌ PDF তৈরি করা যায়নি।")
            return

        await update.message.reply_document(
            document=io.BytesIO(pdf_bytes),
            filename="text.pdf",
            caption="✅ আপনার PDF তৈরি হয়েছে।",
        )
        context.user_data.pop("awaiting", None)

    else:
        # অপ্রত্যাশিত মেসেজ
        await update.message.reply_text(
            "🤖 দয়া করে নির্দেশনা অনুযায়ী ছবি বা টেক্সট পাঠান, অথবা /start দিন।"
        )


# ------------------------------------------------------------------
#  অ্যাপ্লিকেশন তৈরি ও Webhook সেটআপ
# ------------------------------------------------------------------
def main() -> None:
    """বট অ্যাপ্লিকেশন চালু করে।"""
    # Application তৈরি
    application = Application.builder().token(BOT_TOKEN).build()

    # হ্যান্ডলার যোগ করা
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(menu_pdf, pattern="^menu_pdf$"))
    application.add_handler(CallbackQueryHandler(menu_website, pattern="^menu_website$"))
    application.add_handler(CallbackQueryHandler(back_menu, pattern="^back_menu$"))
    application.add_handler(CallbackQueryHandler(pdf_photo_prompt, pattern="^pdf_photo$"))
    application.add_handler(CallbackQueryHandler(pdf_text_prompt, pattern="^pdf_text$"))
    application.add_handler(CallbackQueryHandler(web_source_prompt, pattern="^web_source$"))
    application.add_handler(CallbackQueryHandler(web_screenshot_prompt, pattern="^web_screenshot$"))
    # ছবি ও টেক্সট মেসেজের জন্য
    application.add_handler(MessageHandler(filters.PHOTO | filters.TEXT & ~filters.COMMAND, handle_message))

    # Webhook চালু করা (Render-এর জন্য এটাই সঠিক পদ্ধতি)
    logger.info("Starting webhook on port %s...", PORT)
    application.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=BOT_TOKEN,  # URL-এ টোকেন থাকলে নিরাপদ
        webhook_url=f"{WEBHOOK_URL}/{BOT_TOKEN}",
    )


if __name__ == "__main__":
    main()
