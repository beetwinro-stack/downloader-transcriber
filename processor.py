import asyncio
import logging
import os
import subprocess
import tempfile
from typing import Optional, Tuple

from pyrogram.types import Message
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
def get_openai_client():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable is not set")
    return AsyncOpenAI(api_key=api_key)

MAX_WHISPER_SIZE = 19 * 1024 * 1024

LANG_NAMES = {
    "auto": "🌐 Авто", "ru": "🇷🇺 Русский", "en": "🇺🇸 English",
    "uk": "🇺🇦 Українська", "de": "🇩🇪 Deutsch", "fr": "🇫🇷 Français",
    "es": "🇪🇸 Español", "it": "🇮🇹 Italiano", "zh": "🇨🇳 中文",
    "ja": "🇯🇵 日本語", "ko": "🇰🇷 한국어", "ar": "🇸🇦 العربية",
}

GPT_SYSTEM_PROMPT = """Ты — редактор текста. Тебе дан текст, распознанный автоматически из аудио (Whisper ASR).

Твоя задача:
1. Исправь грамматические и орфографические ошибки.
2. Расставь правильную пунктуацию.
3. Раздели на логические абзацы.
4. Убери слова-паразиты (ну, типа, вот, эээ, ааа) если они мешают пониманию.
5. Сохрани оригинальный смысл и стиль — не перефразируй и не сокращай.

Верни только исправленный текст, без комментариев."""


# ──────────────────────────────────────────────
# ffmpeg compression
# ──────────────────────────────────────────────

def compress_audio(input_path: str, output_path: str):
    attempts = [
        {"bitrate": 64,  "sample_rate": 22050},
        {"bitrate": 32,  "sample_rate": 16000},
        {"bitrate": 24,  "sample_rate": 16000},
        {"bitrate": 16,  "sample_rate": 16000},
        {"bitrate": 12,  "sample_rate": 12000},
        {"bitrate": 8,   "sample_rate": 8000},
    ]

    for attempt in attempts:
        cmd = [
            "ffmpeg", "-y", "-i", input_path,
            "-vn",
            "-acodec", "libmp3lame",
            "-ar", str(attempt["sample_rate"]),
            "-ac", "1",
            "-b:a", f"{attempt['bitrate']}k",
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg error: {result.stderr[-500:]}")

        size = os.path.getsize(output_path)
        logger.info(f"Compressed: {attempt['bitrate']}k → {size / 1024 / 1024:.2f} MB")

        if size <= MAX_WHISPER_SIZE:
            return

    # Обрезаем по длительности если всё ещё большой
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", output_path],
        capture_output=True, text=True
    )
    duration = float(probe.stdout.strip() or 0)
    size = os.path.getsize(output_path)
    max_dur = int(duration * MAX_WHISPER_SIZE / size)
    tmp = output_path + ".trim.mp3"
    subprocess.run(["ffmpeg", "-y", "-i", output_path, "-t", str(max_dur), "-acodec", "copy", tmp], capture_output=True)
    os.replace(tmp, output_path)
    logger.warning(f"Trimmed to {max_dur}s")


# ──────────────────────────────────────────────
# Transcription
# ──────────────────────────────────────────────

async def transcribe(path: str, language: Optional[str] = None) -> Tuple[Optional[str], str]:
    try:
        with open(path, "rb") as f:
            kwargs = dict(
                model="whisper-1",
                file=f,
                response_format="verbose_json",
            )
            if language and language != "auto":
                kwargs["language"] = language
            response = await get_openai_client().audio.transcriptions.create(**kwargs)

        raw = response.model_dump()
        text = raw.get("text", "").strip()
        detected_language = raw.get("language", "unknown")
        return text, detected_language

    except Exception as e:
        logger.error(f"Whisper error: {e}")
        return None, "unknown"


# ──────────────────────────────────────────────
# GPT refinement
# ──────────────────────────────────────────────

async def refine_with_gpt(text: str, language: str) -> str:
    try:
        response = await get_openai_client().chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": GPT_SYSTEM_PROMPT},
                {"role": "user", "content": f"Язык: {language}\n\nТекст:\n{text}"},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"GPT error: {e}")
        return text


# ──────────────────────────────────────────────
# Main pipeline
# ──────────────────────────────────────────────

async def process_file(client, message: Message, language: str = "auto", use_gpt: bool = True):
    status = await message.reply("⏳ Скачиваю файл...")

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = os.path.join(tmpdir, "input")
            mp3_path = os.path.join(tmpdir, "audio.mp3")

            await client.download_media(message, file_name=input_path)

            downloaded = None
            for f in os.listdir(tmpdir):
                if f.startswith("input"):
                    downloaded = os.path.join(tmpdir, f)
                    break

            if not downloaded:
                await status.edit("❌ Не удалось скачать файл.")
                return

            size_mb = os.path.getsize(downloaded) / 1024 / 1024
            lang_name = LANG_NAMES.get(language, language)
            await status.edit(f"🗜 Сжимаю файл ({size_mb:.1f} МБ)...\nЯзык: {lang_name}")

            await asyncio.to_thread(compress_audio, downloaded, mp3_path)

            await status.edit("🔍 Распознаю речь...")

            text, detected_lang = await transcribe(mp3_path, language)

            if not text:
                await status.edit("❌ Речь не найдена. Проверь качество аудио.")
                return

            if use_gpt:
                await status.edit("✨ GPT-4o редактирует текст...")
                text = await refine_with_gpt(text, detected_lang)

            detected_name = LANG_NAMES.get(detected_lang, detected_lang)
            gpt_status = "✨ Отредактировано GPT-4o" if use_gpt else "⚠️ Без GPT"
            header = f"🌐 Язык: **{detected_name}** | {gpt_status}\n\n"

            await status.delete()

            # Отправляем текст — если длинный, разбиваем на части
            full_text = header + text
            if len(full_text) <= 4096:
                await message.reply(full_text)
            else:
                await message.reply(header + "📄 Текст длинный, отправляю частями...")
                chunks = [text[i:i+3800] for i in range(0, len(text), 3800)]
                for i, chunk in enumerate(chunks, 1):
                    await message.reply(f"📝 Часть {i}/{len(chunks)}:\n\n{chunk}")

    except Exception as e:
        logger.error(f"Processing error: {e}", exc_info=True)
        await status.edit(f"❌ Ошибка:\n`{e}`")
