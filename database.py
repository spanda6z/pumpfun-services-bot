import aiosqlite
from datetime import datetime
from typing import Optional, List, Dict

DB_PATH = "orders.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT UNIQUE,
                user_id INTEGER,
                username TEXT,
                package_name TEXT,
                price REAL,
                ca TEXT,
                token_name TEXT,
                token_symbol TEXT,
                market_cap TEXT,
                telegram TEXT,
                twitter TEXT,
                website TEXT,
                tx_hash TEXT,
                status TEXT DEFAULT 'pending_payment',
                created_at TEXT,
                paid_at TEXT,
                completed_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                started_at TEXT
            )
        """)
        # Recover users from historical orders created before bot_users tracking existed.
        # This cannot recover users who never placed an order or whose old database was lost.
        await db.execute("""
            INSERT OR IGNORE INTO bot_users (user_id, username, first_name, started_at)
            SELECT user_id, username, NULL, COALESCE(created_at, ?)
            FROM orders
            WHERE user_id IS NOT NULL
        """, (datetime.now().isoformat(),))
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trending_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                symbol TEXT NOT NULL,
                ca TEXT NOT NULL,
                link TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
        """)
        await db.commit()


async def register_user(user_id: int, username: str = None, first_name: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO bot_users (user_id, username, first_name, started_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username = excluded.username,
                first_name = excluded.first_name
        """, (user_id, username, first_name, datetime.now().isoformat()))
        await db.commit()


async def get_bot_users() -> List[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bot_users") as cursor:
            return [dict(row) for row in await cursor.fetchall()]


async def add_trending_token(name: str, symbol: str, ca: str, link: str = "") -> int:
    now = datetime.now().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO trending_tokens (name, symbol, ca, link, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, symbol, ca, link, now, now))
        await db.commit()
        return cursor.lastrowid


async def update_trending_token(token_id: int, name: str, symbol: str, ca: str, link: str = "") -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            UPDATE trending_tokens SET name = ?, symbol = ?, ca = ?, link = ?, updated_at = ?
            WHERE id = ?
        """, (name, symbol, ca, link, datetime.now().isoformat(), token_id))
        await db.commit()
        return cursor.rowcount


async def delete_trending_token(token_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM trending_tokens WHERE id = ?", (token_id,))
        await db.commit()
        return cursor.rowcount


async def get_trending_tokens() -> List[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM trending_tokens ORDER BY id DESC") as cursor:
            return [dict(row) for row in await cursor.fetchall()]


async def create_order(data: dict) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO orders (
                order_id, user_id, username, package_name, price,
                ca, token_name, token_symbol, market_cap,
                telegram, twitter, website, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["order_id"],
            data["user_id"],
            data.get("username"),
            data["package_name"],
            data["price"],
            data.get("ca"),
            data.get("token_name"),
            data.get("token_symbol"),
            data.get("market_cap"),
            data.get("telegram"),
            data.get("twitter"),
            data.get("website"),
            "pending_payment",
            datetime.now().isoformat()
        ))
        await db.commit()
    return data["order_id"]


async def update_order_status(order_id: str, status: str, tx_hash: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        if status == "paid":
            await db.execute("""
                UPDATE orders SET status = ?, tx_hash = ?, paid_at = ? WHERE order_id = ?
            """, (status, tx_hash, datetime.now().isoformat(), order_id))
        elif status == "completed":
            await db.execute("""
                UPDATE orders SET status = ?, completed_at = ? WHERE order_id = ?
            """, (status, datetime.now().isoformat(), order_id))
        else:
            await db.execute("""
                UPDATE orders SET status = ? WHERE order_id = ?
            """, (status, order_id))
        await db.commit()


async def get_order(order_id: str) -> Optional[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_user_orders(user_id: int) -> List[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (user_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_orders_by_status(status: str) -> List[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC LIMIT 30", (status,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_stats() -> Dict:
    async with aiosqlite.connect(DB_PATH) as db:
        stats = {}
        for status in ["pending_payment", "paid", "in_progress", "completed", "cancelled"]:
            async with db.execute("SELECT COUNT(*) FROM orders WHERE status = ?", (status,)) as cursor:
                count = (await cursor.fetchone())[0]
                stats[status] = count

        async with db.execute("SELECT SUM(price) FROM orders WHERE status IN ('paid', 'in_progress', 'completed')") as cursor:
            total = (await cursor.fetchone())[0] or 0
            stats["total_revenue"] = total

        return stats
