import logging
import os
import tempfile

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, FSInputFile

from downloader import detect_platform, download_video

router = Router()
logger = logging.getLogger(__name__)


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "👋 Привет! Я скачиваю видео без водяного знака.\n\n"
        "Поддерживаю:\n"
        "🎵 TikTok\n"
        "📸 Instagram (Reels)\n"
        "▶️ YouTube Shorts\n\n"
        "Просто отправь мне ссылку на видео!"
    )


@router.message(F.text)
async def handle_link(message: Message):
    url = message.text.strip()
    platform = detect_platform(url)

    if not platform:
        await message.answer("❌ Не могу распознать ссылку. Поддерживаются TikTok, Instagram и YouTube Shorts.")
        return

    icons = {"tiktok": "🎵", "instagram": "📸", "youtube": "▶️"}
    status = await message.answer(f"{icons[platform]} Скачиваю видео... Подожди немного!")

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = await download_video(url, platform, tmpdir)

            if filepath is None:
                await status.edit_text("❌ Не удалось скачать видео. Возможно, оно приватное или ссылка устарела.")
                return

            file_size_mb = os.path.getsize(filepath) / (1024 * 1024)

            if file_size_mb > 50:
                await status.edit_text(
                    f"⚠️ Видео слишком большое ({file_size_mb:.1f} МБ). "
                    "Telegram позволяет отправлять файлы до 50 МБ."
                )
                return

            await status.edit_text("📤 Отправляю...")
            await message.answer_video(
                video=FSInputFile(filepath),
                caption=f"✅ Готово! | {icons[platform]} {platform.capitalize()}",
            )
            await status.delete()

    except Exception as e:
        logger.error(f"Error processing {url}: {e}")
        await status.edit_text("❌ Что-то пошло не так. Попробуй ещё раз или проверь ссылку.")
