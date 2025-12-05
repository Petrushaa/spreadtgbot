import aiosqlite
import json
import os
from config import DB_PATH

async def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                exchanges TEXT,
                min_spread REAL DEFAULT 0.1,
                max_position_size REAL DEFAULT 1000.0,
                is_active INTEGER DEFAULT 0,
                min_daily_volume REAL DEFAULT 0.0
            )
        """)
        # Migration: Add column if it doesn't exist
        try:
            await db.execute("ALTER TABLE user_settings ADD COLUMN min_daily_volume REAL DEFAULT 0.0")
        except:
            pass
        await db.commit()

async def get_user_settings(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT exchanges, min_spread, max_position_size, is_active, min_daily_volume FROM user_settings WHERE user_id = ?", (user_id,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    return {
                        "exchanges": json.loads(row[0]),
                        "min_spread": row[1],
                        "max_position_size": row[2],
                        "is_active": bool(row[3]),
                        "min_daily_volume": row[4]
                    }
            return None

async def save_user_settings(user_id: int, exchanges: list, min_spread: float, max_position_size: float, is_active: bool = False, min_daily_volume: float = 0.0):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR REPLACE INTO user_settings (user_id, exchanges, min_spread, max_position_size, is_active, min_daily_volume)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, json.dumps(exchanges), min_spread, max_position_size, int(is_active), min_daily_volume))
        await db.commit()

async def get_all_active_users():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id, exchanges, min_spread, max_position_size, min_daily_volume FROM user_settings WHERE is_active = 1") as cursor:
            rows = await cursor.fetchall()
            return [
                {
                    "user_id": row[0],
                    "exchanges": json.loads(row[1]),
                    "min_spread": row[2],
                    "max_position_size": row[3],
                    "min_daily_volume": row[4]
                } for row in rows
            ]
