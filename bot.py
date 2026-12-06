"""Bot Telegram pembuat animasi kartun 1 menit."""
import asyncio
import logging
import os
import tempfile

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from animator import render_video
from story import generate_script

load_dotenv()
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
log = logging.getLogger("cartoon-bot")

# Render itu berat (CPU), jadi proses satu per satu.
RENDER_LOCK = asyncio.Semaphore(int(os.getenv("MAX_CONCURRENT_RENDERS", "1")))

HELP = (
    "🎬 *Bot Animasi Kartun 1 Menit*\n\n"
    "Kirim ide cerita, contoh:\n"
    "`kucing kecil mencari teman di hutan`\n\n"
    "Bot akan membuat video kartun 60 detik dengan narasi suara.\n"
    "Proses sekitar 1-3 menit."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP, parse_mode="Markdown")


async def handle_idea(update: Update, context: ContextTypes.DEFAULT_TYPE):
    idea = (update.message.text or "").strip()
    if len(idea) < 3:
        await update.message.reply_text("Ide ceritanya terlalu pendek, coba lebih jelas ya.")
        return
    if len(idea) > 300:
        await update.message.reply_text("Maksimal 300 karakter ya.")
        return

    chat_id = update.effective_chat.id
    status = await update.message.reply_text("⏳ Menulis naskah cerita...")

    async with RENDER_LOCK:
        try:
            scenes = await asyncio.to_thread(generate_script, idea)
            await status.edit_text("🎨 Menggambar & merender animasi (±1-3 menit)...")
            await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_VIDEO)

            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "cartoon.mp4")
                await asyncio.to_thread(render_video, scenes, out, tmp)
                await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_VIDEO)
                with open(out, "rb") as f:
                    await update.message.reply_video(
                        video=f,
                        caption=f"🎬 {idea}"[:1000],
                        supports_streaming=True,
                        read_timeout=120,
                        write_timeout=120,
                    )
            await status.delete()
        except Exception:
            log.exception("Gagal membuat animasi")
            await status.edit_text("❌ Maaf, gagal membuat animasi. Coba lagi nanti.")


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi (lihat .env.example)")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_idea))
    log.info("Bot berjalan...")
    app.run_polling()


if __name__ == "__main__":
    main()
