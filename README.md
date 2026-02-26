# 🎙 Text Extract Bot

Извлекает текст из аудио и видео файлов через Whisper API + GPT-4o.

## Возможности
- 🎵 Аудио: mp3, wav, ogg, flac, m4a, aac, opus
- 🎬 Видео: mp4, mov, webm, mkv, avi
- 🗜 Авто-сжатие для любого размера файла
- ✨ GPT-4o редактирует и форматирует текст
- 🌐 12 языков

## Структура
```
text_extract_bot/
├── main.py          # Точка входа, обработчики команд
├── processor.py     # Логика сжатия, транскрипции, GPT
├── requirements.txt
├── Dockerfile
├── .env.example
└── .gitignore
```

## Деплой на Railway

1. Залей на GitHub
2. Railway → New Project → Deploy from GitHub
3. В **Variables** добавь:
   - `API_ID`
   - `API_HASH`
   - `BOT_TOKEN`
   - `OPENAI_API_KEY`
4. Railway найдёт `Dockerfile` и задеплоит автоматически

## Локальный запуск

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Заполни .env своими ключами
python main.py
```
