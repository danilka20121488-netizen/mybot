import sqlite3
import secrets
import os
import time
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "9120185278:AAEaR5ml1saKC7nAFi0Zw88B3EJ-t8QUTdc")
BOT_USERNAME = os.getenv("BOT_USERNAME", "GORWEEK_BOT")
BASE_URL = f"https://t.me/{BOT_USERNAME}"
DB_PATH = "files.db"
EXPIRE_SECONDS = 15 * 60

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS files (
        token TEXT PRIMARY KEY,
        file_id TEXT,
        file_type TEXT,
        caption TEXT,
        created_by INTEGER)""")
    conn.commit()
    conn.close()

def save_file(token, file_id, file_type, caption, user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO files (token, file_id, file_type, caption, created_by) VALUES (?,?,?,?,?)",
              (token, file_id, file_type, caption, user_id))
    conn.commit()
    conn.close()

def get_file(token):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT file_id, file_type, caption FROM files WHERE token=?", (token,))
    row = c.fetchone()
    conn.close()
    return row

async def auto_delete(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    chat_id = job.data["chat_id"]
    msg_id = job.data["msg_id"]
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
    except Exception:
        pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args:
        token = context.args[0]
        row = get_file(token)
        if not row:
            await update.message.reply_text("❌ Ссылка недействительна.")
            return
        file_id, ftype, caption = row
        sent_msg = None
        try:
            if ftype == "video":
                sent_msg = await update.message.reply_video(file_id, caption=caption)
            elif ftype == "photo":
                sent_msg = await update.message.reply_photo(file_id, caption=caption)
            elif ftype == "document":
                sent_msg = await update.message.reply_document(file_id, caption=caption)
            elif ftype == "audio":
                sent_msg = await update.message.reply_audio(file_id, caption=caption)
            elif ftype == "voice":
                sent_msg = await update.message.reply_voice(file_id, caption=caption)
            elif ftype == "text":
                sent_msg = await update.message.reply_text(caption)
        except Exception as e:
            await update.message.reply_text(f"❌ Ошибка: {e}")
            return

        if sent_msg:
            context.job_queue.run_once(
                auto_delete, EXPIRE_SECONDS,
                data={"chat_id": sent_msg.chat_id, "msg_id": sent_msg.message_id},
                name=f"del_{token}_{sent_msg.message_id}_{int(time.time())}"
            )
            await update.message.reply_text(
                "⏳ Файл отправлен. Он будет удалён через 15 минут.\n"
                "Чтобы получить его снова — просто перейди по ссылке ещё раз."
            )
    else:
        await update.message.reply_text(
            "👋 Отправь видео/фото/документ/текст — верну ссылку.\n"
            "Ссылка постоянная: каждый переход заново присылает файл и запускает таймер на 15 минут."
        )

async def handle_content(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    user_id = msg.from_user.id
    token = secrets.token_urlsafe(8)
    caption = msg.caption or ""
    file_id = None
    ftype = None

    if msg.video:
        file_id = msg.video.file_id; ftype = "video"
    elif msg.photo:
        file_id = msg.photo[-1].file_id; ftype = "photo"
    elif msg.document:
        file_id = msg.document.file_id; ftype = "document"
    elif msg.audio:
        file_id = msg.audio.file_id; ftype = "audio"
    elif msg.voice:
        file_id = msg.voice.file_id; ftype = "voice"
    elif msg.text:
        file_id = ""; ftype = "text"; caption = msg.text
    else:
        await msg.reply_text("❌ Тип не поддерживается.")
        return

    save_file(token, file_id, ftype, caption, user_id)
    link = f"{BASE_URL}?start={token}"
    await msg.reply_text(f"✅ Ссылка готова:\n{link}\n\nОна постоянная: каждый переход присылает файл и запускает таймер на 15 минут.")

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(
        filters.VIDEO | filters.PHOTO | filters.Document.ALL |
        filters.AUDIO | filters.VOICE | filters.TEXT & ~filters.COMMAND,
        handle_content))
    print("Бот запущен 24/7 на Koyeb.")
    app.run_polling()

if __name__ == "__main__":
    main()
