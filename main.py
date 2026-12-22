# language: Python 3.11 | file: main.py | target: Render (bot + server в одному процесі)
import os
import uuid
import asyncio
import secrets
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

from config import BOT_TOKEN, PUBLIC_URL, UPLOAD_DIR, MAX_PHOTO_BYTES
from db import init_db, create_session, get_session, mark_sent

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def on_start(msg: Message):
    await msg.answer("Кинь посилання — згенерую сторінку, де людина сама дозволить камеру і надішле фото.")

@dp.message(F.text.regexp(r"^https?://"))
async def on_url(msg: Message):
    token = secrets.token_urlsafe(16)
    await create_session(token, msg.chat.id, msg.text.strip())
    link = f"{PUBLIC_URL}/c/{token}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Відкрити сторінку", url=link)
    ]])
    await msg.answer(
        "Посилання готове. Людина відкриває його, натискає «Дозволити камеру» — фото прийде сюди.",
        reply_markup=kb,
    )

async def index(_: web.Request):
    with open("static/index.html", "r", encoding="utf-8") as f:
        html = f.read()
    return web.Response(text=html, content_type="text/html")
    
async def get_session_info(req: web.Request):
    token = req.match_info["token"]
    row = await get_session(token)
    if not row:
        return web.json_response({"error": "not_found"}, status=404)
    _, _, source_url, status = row
    return web.json_response({"source_url": source_url, "status": status})

async def handle_photo(req: web.Request):
    token = req.match_info["token"]
    row = await get_session(token)
    if not row:
        return web.json_response({"error": "not_found"}, status=404)
    _, chat_id, source_url, status = row
    if status == "sent":
        return web.json_response({"error": "already_sent"}, status=409)

    post = await req.post()
    file = post.get("photo")
    if not file or not hasattr(file, "file"):
        return web.json_response({"error": "no_photo"}, status=400)

    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        return web.json_response({"error": "too_large"}, status=413)

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}.jpg")
    with open(path, "wb") as f:
        f.write(data)

    await mark_sent(token, path)
    await bot.send_photo(
        chat_id=chat_id,
        photo=FSInputFile(path),
        caption=f"Фото зі сторінки: {source_url}",
    )
    return web.json_response({"ok": True})

async def main():
    await init_db()

    app = web.Application(client_max_size=MAX_PHOTO_BYTES * 2)
    app.router.add_get("/", index)
    app.router.add_get("/c/{token}", index)
    app.router.add_get("/api/session/{token}", get_session_info)
    app.router.add_post("/api/session/{token}/photo", handle_photo)

    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"server on 0.0.0.0:{port}")

    await bot.delete_webhook(drop_pending_updates=True)
    await asyncio.gather(
        dp.start_polling(bot),
        asyncio.Event().wait(),
    )

if __name__ == "__main__":
    asyncio.run(main())
