# language: Python 3.11 | file: db.py
import aiosqlite
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    chat_id INTEGER NOT NULL,
    source_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    photo_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()

async def create_session(token: str, chat_id: int, source_url: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO sessions (token, chat_id, source_url) VALUES (?, ?, ?)",
            (token, chat_id, source_url),
        )
        await db.commit()

async def get_session(token: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT token, chat_id, source_url, status FROM sessions WHERE token = ?",
            (token,),
        ) as cur:
            return await cur.fetchone()

async def mark_sent(token: str, photo_path: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE sessions SET status = 'sent', photo_path = ? WHERE token = ?",
            (photo_path, token),
        )
        await db.commit()