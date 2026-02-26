import logging
import os

from pyrogram import Client, filters
from pyrogram.types import Message
from dotenv import load_dotenv

from processor import process_file

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Client(
    "text_extract_bot",
    api_id=int(os.getenv("API_ID")),
    api_hash=os.getenv("API_HASH"),
    bot_token=os.getenv("BOT_TOKEN"),
)

SUPPORTED_EXTENSIONS = {
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac",
    ".opus", ".mp4", ".webm", ".mov", ".mkv", ".avi"
}

user_settings = {}


def get_settings(user_id: int) -> dict:
    return user_settings.get(user_id, {"language": "auto", "use_gpt": True})


LANG_NAMES = {
    "auto": "🌐 Авто", "ru": "🇷🇺 Русский", "en": "🇺🇸 English",
    "uk": "🇺🇦 Українська", "de": "🇩🇪 Deutsch", "fr": "🇫🇷 Français",
    "es": "🇪🇸 Español", "it": "🇮🇹 Italiano", "zh": "🇨🇳 中文",
    "ja": "🇯🇵 日本語", "ko": "🇰🇷 한국어", "ar": "🇸🇦 العربية",
}


@app.on_message(filters.command("start"))
async def cmd_start(client, message: Message):
    await message.reply(
        "📝 **Text Extract Bot**\n\n"
        "Извлекаю текст из аудио и видео файлов.\n\n"
        "🤖 Whisper: **API (large-v2)**\n"
        "✨ GPT-4o: исправляет и форматирует текст\n"
        "🗜 Авто-сжатие: **любой размер файла**\n\n"
        "Поддерживаю:\n"
        "🎵 Аудио: mp3, wav, ogg, flac, m4a\n"
        "🎬 Видео: mp4, mov, hevc, webm, mkv, avi\n"
        "🎤 Голосовые сообщения\n\n"
        "📌 Команды:\n"
        "/lang — выбрать язык\n"
        "/gpt — вкл/выкл GPT-редактор\n\n"
        "Просто отправь файл!"
    )


@app.on_message(filters.command("lang"))
async def cmd_lang(client, message: Message):
    await message.reply(
        "🌐 Выбери язык:\n\n"
        "/lang_auto — 🌐 Авто\n"
        "/lang_ru — 🇷🇺 Русский\n"
        "/lang_en — 🇺🇸 English\n"
        "/lang_uk — 🇺🇦 Українська\n"
        "/lang_de — 🇩🇪 Deutsch\n"
        "/lang_fr — 🇫🇷 Français\n"
        "/lang_es — 🇪🇸 Español\n"
        "/lang_it — 🇮🇹 Italiano\n"
        "/lang_zh — 🇨🇳 中文\n"
        "/lang_ja — 🇯🇵 日本語\n"
        "/lang_ko — 🇰🇷 한국어\n"
        "/lang_ar — 🇸🇦 العربية"
    )


@app.on_message(filters.regex(r"^/lang_(\w+)$"))
async def cmd_set_lang(client, message: Message):
    lang = message.text.split("_", 1)[1]
    if lang not in LANG_NAMES:
        await message.reply("❌ Неизвестный язык.")
        return
    user_settings.setdefault(message.from_user.id, {})["language"] = lang
    await message.reply(f"✅ Язык: **{LANG_NAMES[lang]}**\n\nТеперь отправь файл.")


@app.on_message(filters.command("gpt"))
async def cmd_gpt(client, message: Message):
    await message.reply(
        "✨ GPT-4o редактор:\n\n"
        "/gpt_on — включить\n"
        "/gpt_off — выключить"
    )


@app.on_message(filters.command("gpt_on"))
async def cmd_gpt_on(client, message: Message):
    user_settings.setdefault(message.from_user.id, {})["use_gpt"] = True
    await message.reply("✅ GPT-4o редактор включён!")


@app.on_message(filters.command("gpt_off"))
async def cmd_gpt_off(client, message: Message):
    user_settings.setdefault(message.from_user.id, {})["use_gpt"] = False
    await message.reply("⚠️ GPT-4o редактор выключен.")


async def handle_media(client, message: Message):
    s = get_settings(message.from_user.id)
    await process_file(client, message, s.get("language", "auto"), s.get("use_gpt", True))


@app.on_message(filters.voice)
async def handle_voice(client, message: Message):
    await handle_media(client, message)


@app.on_message(filters.audio)
async def handle_audio(client, message: Message):
    await handle_media(client, message)


@app.on_message(filters.video)
async def handle_video(client, message: Message):
    await handle_media(client, message)


@app.on_message(filters.video_note)
async def handle_video_note(client, message: Message):
    await handle_media(client, message)


@app.on_message(filters.document)
async def handle_document(client, message: Message):
    doc = message.document
    name = doc.file_name or ""
    ext = os.path.splitext(name)[-1].lower()
    if ext in SUPPORTED_EXTENSIONS or (doc.mime_type or "").startswith(("audio/", "video/")):
        await handle_media(client, message)
    else:
        await message.reply("❌ Неподдерживаемый формат. Отправь аудио или видео файл.")


if __name__ == "__main__":
    logger.info("Text extract bot started!")
    app.run()
