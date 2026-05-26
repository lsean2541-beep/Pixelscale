import os
import io
import asyncio
import logging
from PIL import Image
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# Enable logging
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# Command: /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "🖼️ **Welcome to PixelScale!** 🖼️\n\n"
        "I can scale, resize, and optimize your images instantly with zero friction.\n\n"
        "👉 **To begin, simply send or upload any image to this chat as a Photo.**"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

# Handle Image Uploads
async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Get the highest resolution version of the photo sent
    photo = update.message.photo[-1]
    file_id = photo.file_id
    
    # Store file_id in user session memory
    context.user_data["active_file_id"] = file_id
    
    # Inline buttons for scaling options
    keyboard = [
        [
            InlineKeyboardButton("📉 50% Smaller", callback_data="size_pct_0.5"),
            InlineKeyboardButton("📈 200% Larger", callback_data="size_pct_2.0")
        ],
        [
            InlineKeyboardButton("🖥️ HD (1280x720)", callback_data="size_dim_1280_720"),
            InlineKeyboardButton("📺 Full HD (1920x1080)", callback_data="size_dim_1920_1080")
        ],
        [
            InlineKeyboardButton("方 Square (800x800)", callback_data="size_dim_800_800"),
            InlineKeyboardButton("📱 Story (1080x1920)", callback_data="size_dim_1080_1920")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "⚡ **Image Received!**\nChoose your desired size configuration target below:", 
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# Handle Resize Choices via Buttons
async def handle_resize_option(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    file_id = context.user_data.get("active_file_id")
    if not file_id:
        await query.message.edit_text("❌ Session timed out or image missing. Please upload your image again.")
        return
        
    await query.message.edit_text("⏳ Processing and recalculating pixels... please hold.")
    
    try:
        # Download the file from Telegram servers into memory
        bot = context.bot
        tg_file = await bot.get_file(file_id)
        
        img_buffer = io.BytesIO()
        await tg_file.download_to_memory(img_buffer)
        img_buffer.seek(0)
        
        # Open image with Pillow
        with Image.open(img_buffer) as img:
            original_format = img.format if img.format else "JPEG"
            orig_w, orig_h = img.size
            
            # Parse sizing choice logic
            data_parts = query.data.split("_")
            strategy = data_parts[1] # "pct" or "dim"
            
            if strategy == "pct":
                factor = float(data_parts[2])
                new_w = int(orig_w * factor)
                new_h = int(orig_h * factor)
            elif strategy == "dim":
                new_w = int(data_parts[2])
                new_h = int(data_parts[3])
                
            # Perform clean high-quality resizing
            resized_img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            
            # Save back to an output memory buffer
            out_buffer = io.BytesIO()
            resized_img.save(out_buffer, format=original_format)
            out_buffer.seek(0)
            out_buffer.name = f"resized_image.{original_format.lower()}"
            
            # Send final processing back to the user
            caption = f"✅ **Success!**\n📐 **Original:** {orig_w}x{orig_h} px\n✨ **New Size:** {new_w}x{new_h} px"
            await query.message.reply_photo(photo=out_buffer, caption=caption, parse_mode="Markdown")
            
    except Exception as e:
        logger.error(f"Error sizing image: {e}")
        await query.message.reply_text("⚠️ An error occurred while rendering your image layout. Ensure it's a valid graphic.")
        
    # Clear session memory clean
    context.user_data.clear()

def main():
    # Force initialize the explicit event loop for Python 3.14 Render environments
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    if not TOKEN:
        logger.error("No BOT_TOKEN found in environment variables!")
        return

    application = Application.builder().token(TOKEN).build()

    # Handlers Configuration
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.PHOTO, handle_image))
    application.add_handler(CallbackQueryHandler(handle_resize_option, pattern="^size_"))

    print("🤖 PixelScale is active and polling...")
    application.run_polling()

if __name__ == "__main__":
    main()
