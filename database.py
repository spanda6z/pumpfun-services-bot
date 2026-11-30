import os
from datetime import datetime
from typing import Optional, List, Dict

import aiosqlite
import asyncpg

DATABASE_URL = os.getenv("DATABASE_URL")
LEGACY_SQLITE_PATH = os.getenv("LEGACY_SQLITE_PATH", "orders.db")
_pool: Optional[asyncpg.Pool] = None


async def _get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database pool is not initialized. Call init_db() first.")
    return _pool


async def _import_legacy_sqlite(pool: asyncpg.Pool) -> int:
    """Import an old local orders.db if it is present; safe to run on every startup."""
    if not os.path.isfile(LEGACY_SQLITE_PATH):
        return 0

    imported = 0
    async with aiosqlite.connect(LEGACY_SQLITE_PATH) as legacy:
        legacy.row_factory = aiosqlite.Row
        async with legacy.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ) as cursor:
            tables = {row["name"] for row in await cursor.fetchall()}

        async with pool.acquire() as conn:
            if "orders" in tables:
                async with legacy.execute("SELECT * FROM orders") as cursor:
                    rows = await cursor.fetchall()
                for row in rows:
                    data = dict(row)
                    await conn.execute(
                        """
                        INSERT INTO orders (
                            order_id, user_id, username, package_name, price, ca,
                            token_name, token_symbol, market_cap, telegram, twitter,
                            website, tx_hash, status, created_at, paid_at, completed_at
                        ) VALUES (
                            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12,
                            $13, $14, $15, $16, $17
                        ) ON CONFLICT (order_id) DO NOTHING
                        """,
                        data.get("order_id"), data.get("user_id"), data.get("username"),
                        data.get("package_name"), data.get("price"), data.get("ca"),
                        data.get("token_name"), data.get("token_symbol"), data.get("market_cap"),
                        data.get("telegram"), data.get("twitter"), data.get("website"),
                        data.get("tx_hash"), data.get("status") or "pending_payment",
                        data.get("created_at"), data.get("paid_at"), data.get("completed_at")
                    )
                    imported += 1

            if "bot_users" in tables:
                async with legacy.execute("SELECT * FROM bot_users") as cursor:
                    rows = await cursor.fetchall()
                for row in rows:
                    data = dict(row)
                    await conn.execute(
                        """
                        INSERT INTO bot_users (user_id, username, first_name, started_at)
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (user_id) DO UPDATE SET
                            username = COALESCE(EXCLUDED.username, bot_users.username),
                            first_name = COALESCE(EXCLUDED.first_name, bot_users.first_name)
                        """,
                        data.get("user_id"), data.get("username"),
                        data.get("first_name"), data.get("started_at")
                    )

            if "trending_tokens" in tables:
                async with legacy.execute("SELECT * FROM trending_tokens") as cursor:
                    rows = await cursor.fetchall()
                for row in rows:
                    data = dict(row)
                    await conn.execute(
                        """
                        INSERT INTO trending_tokens (id, name, symbol, ca, link, created_at, updated_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        data.get("id"), data.get("name"), data.get("symbol"),
                        data.get("ca"), data.get("link") or "",
                        data.get("created_at"), data.get("updated_at")
                    )
                await conn.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence('trending_tokens', 'id'),
                        COALESCE((SELECT MAX(id) FROM trending_tokens), 1),
                        EXISTS(SELECT 1 FROM trending_tokens)
                    )
                    """
                )

            # Recover users from orders too, including databases created before user tracking.
            await conn.execute(
                """
                INSERT INTO bot_users (user_id, username, first_name, started_at)
                SELECT DISTINCT user_id, username, NULL, COALESCE(created_at, $1)
                FROM orders
                WHERE user_id IS NOT NULL
                ON CONFLICT (user_id) DO NOTHING
                """,
                datetime.now().isoformat()
            )
    return imported


async def init_db():
    global _pool
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is missing. Set it to the Railway Postgres DATABASE_URL reference."
        )

    dsn = DATABASE_URL
    if dsn.startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://"):]

    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=dsn,
            min_size=1,
            max_size=5,
            command_timeout=60
        )

    async with _pool.acquire() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id BIGSERIAL PRIMARY KEY,
                order_id TEXT UNIQUE,
                user_id BIGINT,
                username TEXT,
                package_name TEXT,
                price DOUBLE PRECISION,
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
                user_id BIGINT PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                started_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trending_tokens (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                symbol TEXT NOT NULL,
                ca TEXT NOT NULL,
                link TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tracked_coins (
                id BIGSERIAL PRIMARY KEY,
                ca TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                symbol TEXT NOT NULL,
                image_url TEXT NOT NULL,
                baseline_market_cap DOUBLE PRECISION NOT NULL,
                last_market_cap DOUBLE PRECISION NOT NULL,
                started_at TEXT NOT NULL,
                active BOOLEAN NOT NULL DEFAULT TRUE,
                milestone_2x_sent BOOLEAN NOT NULL DEFAULT FALSE,
                milestone_3x_sent BOOLEAN NOT NULL DEFAULT FALSE,
                milestone_5x_sent BOOLEAN NOT NULL DEFAULT FALSE,
                milestone_10x_sent BOOLEAN NOT NULL DEFAULT FALSE
            )
        """)
        await db.execute("""
            INSERT INTO bot_users (user_id, username, first_name, started_at)
            SELECT DISTINCT user_id, username, NULL, COALESCE(created_at, $1)
            FROM orders
            WHERE user_id IS NOT NULL
            ON CONFLICT (user_id) DO NOTHING
        """, datetime.now().isoformat())

    imported = await _import_legacy_sqlite(_pool)
    if imported:
        print(f"Imported {imported} legacy SQLite orders into PostgreSQL.")


async def close_db():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def register_user(user_id: int, username: str = None, first_name: str = None):
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO bot_users (user_id, username, first_name, started_at)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (user_id) DO UPDATE SET
            username = EXCLUDED.username,
            first_name = EXCLUDED.first_name
        """,
        user_id, username, first_name, datetime.now().isoformat()
    )


async def get_bot_users() -> List[Dict]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT * FROM bot_users ORDER BY started_at")
    return [dict(row) for row in rows]


async def add_trending_token(name: str, symbol: str, ca: str, link: str = "") -> int:
    pool = await _get_pool()
    return await pool.fetchval(
        """
        INSERT INTO trending_tokens (name, symbol, ca, link, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, $5)
        RETURNING id
        """,
        name, symbol, ca, link, datetime.now().isoformat()
    )


async def update_trending_token(token_id: int, name: str, symbol: str, ca: str, link: str = "") -> int:
    pool = await _get_pool()
    result = await pool.execute(
        """
        UPDATE trending_tokens
        SET name = $1, symbol = $2, ca = $3, link = $4, updated_at = $5
        WHERE id = $6
        """,
        name, symbol, ca, link, datetime.now().isoformat(), token_id
    )
    return int(result.rsplit(" ", 1)[-1])


async def delete_trending_token(token_id: int) -> int:
    pool = await _get_pool()
    result = await pool.execute("DELETE FROM trending_tokens WHERE id = $1", token_id)
    return int(result.rsplit(" ", 1)[-1])


async def get_trending_tokens() -> List[Dict]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT * FROM trending_tokens ORDER BY id DESC")
    return [dict(row) for row in rows]


async def create_order(data: dict) -> str:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO orders (
            order_id, user_id, username, package_name, price, ca, token_name,
            token_symbol, market_cap, telegram, twitter, website, status, created_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
        """,
        data["order_id"], data["user_id"], data.get("username"),
        data["package_name"], data["price"], data.get("ca"),
        data.get("token_name"), data.get("token_symbol"), data.get("market_cap"),
        data.get("telegram"), data.get("twitter"), data.get("website"),
        "pending_payment", datetime.now().isoformat()
    )
    return data["order_id"]


async def update_order_status(order_id: str, status: str, tx_hash: str = None):
    pool = await _get_pool()
    if status == "paid":
        await pool.execute(
            """
            UPDATE orders SET status = $1, tx_hash = $2, paid_at = $3
            WHERE order_id = $4
            """,
            status, tx_hash, datetime.now().isoformat(), order_id
        )
    elif status == "completed":
        await pool.execute(
            "UPDATE orders SET status = $1, completed_at = $2 WHERE order_id = $3",
            status, datetime.now().isoformat(), order_id
        )
    else:
        await pool.execute("UPDATE orders SET status = $1 WHERE order_id = $2", status, order_id)


async def get_order(order_id: str) -> Optional[Dict]:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT * FROM orders WHERE order_id = $1", order_id)
    return dict(row) if row else None


async def get_user_orders(user_id: int) -> List[Dict]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT * FROM orders WHERE user_id = $1 ORDER BY created_at DESC LIMIT 20",
        user_id
    )
    return [dict(row) for row in rows]


async def get_orders_by_status(status: str) -> List[Dict]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT * FROM orders WHERE status = $1 ORDER BY created_at DESC LIMIT 30",
        status
    )
    return [dict(row) for row in rows]


async def get_stats() -> Dict:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT status, COUNT(*) AS count FROM orders GROUP BY status"
    )
    stats = {
        "pending_payment": 0, "paid": 0, "in_progress": 0,
        "completed": 0, "cancelled": 0, "total_revenue": 0
    }
    for row in rows:
        stats[row["status"]] = row["count"]
    stats["total_revenue"] = await pool.fetchval(
        """
        SELECT COALESCE(SUM(price), 0)
        FROM orders
        WHERE status IN ('paid', 'in_progress', 'completed')
        """
    )
    return stats


async def add_tracked_coin(ca: str, name: str, symbol: str, image_url: str, market_cap: float):
    """Start milestone tracking from the market cap at publication time."""
    pool = await _get_pool()
    now = datetime.now().isoformat()
    await pool.execute(
        """
        INSERT INTO tracked_coins (
            ca, name, symbol, image_url, baseline_market_cap,
            last_market_cap, started_at, active
        ) VALUES ($1, $2, $3, $4, $5, $5, $6, TRUE)
        ON CONFLICT (ca) DO UPDATE SET
            name = EXCLUDED.name,
            symbol = EXCLUDED.symbol,
            image_url = EXCLUDED.image_url,
            baseline_market_cap = EXCLUDED.baseline_market_cap,
            last_market_cap = EXCLUDED.last_market_cap,
            started_at = EXCLUDED.started_at,
            active = TRUE,
            milestone_2x_sent = FALSE,
            milestone_3x_sent = FALSE,
            milestone_5x_sent = FALSE,
            milestone_10x_sent = FALSE
        """,
        ca, name, symbol, image_url, market_cap, now
    )


async def get_tracked_coins() -> List[Dict]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT * FROM tracked_coins WHERE active = TRUE ORDER BY started_at"
    )
    return [dict(row) for row in rows]


async def mark_coin_milestone(ca: str, multiplier: int, market_cap: float):
    pool = await _get_pool()
    columns = {2: "milestone_2x_sent", 3: "milestone_3x_sent",
               5: "milestone_5x_sent", 10: "milestone_10x_sent"}
    column = columns.get(multiplier)
    if not column:
        raise ValueError("Unsupported milestone multiplier")
    await pool.execute(
        f"UPDATE tracked_coins SET {column} = TRUE, last_market_cap = $1 WHERE ca = $2",
        market_cap, ca
    )


async def update_coin_market_cap(ca: str, market_cap: float):
    pool = await _get_pool()
    await pool.execute(
        "UPDATE tracked_coins SET last_market_cap = $1 WHERE ca = $2",
        market_cap, ca
    )
