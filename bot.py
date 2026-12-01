import asyncio
import logging
from html import escape
from datetime import datetime
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, ADMIN_IDS, WALLET_ADDRESS, CALLOUTS, TRENDING, MOVERS
from database import (
    init_db, close_db, create_order, update_order_status, get_order, get_user_orders,
    get_orders_by_status, get_stats, register_user, get_bot_users,
    add_trending_token, update_trending_token, delete_trending_token, get_trending_tokens,
    add_tracked_coin, get_tracked_coins, mark_coin_milestone, update_coin_market_cap
)
from payment import verify_solana_payment

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DISCLAIMER = "⚠️ <b>Disclaimer:</b> For informational purposes only — not financial advice. Crypto assets are highly volatile and you may lose your entire investment. Always DYOR. No returns are guaranteed."

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Banner image URLs (Telegram fetches these directly; no local asset files required)
BANNER_MAIN = "https://cdn.phototourl.com/anon/2026-11-30-7a1aa97c-1f4d-4ae8-a84a-23381a913b70.jpg"
BANNER_CALLOUTS = "https://cdn.phototourl.com/anon/2026-11-30-c99be26e-770f-42b9-8868-fa611292da1d.jpg"
BANNER_TRENDING = "https://cdn.phototourl.com/anon/2026-11-30-2558b76d-7b0c-4001-9512-cb146532a5e4.jpg"
BANNER_MOVERS = "https://cdn.phototourl.com/anon/2026-11-30-0a18adc5-439e-45d5-b81c-4798f515738a.jpg"


class OrderStates(StatesGroup):
    waiting_for_ca = State()
    confirm_token = State()
    waiting_for_telegram = State()
    waiting_for_twitter = State()
    waiting_for_website = State()
    waiting_for_tx = State()


# -------------------- Keyboards --------------------

def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📢 Callouts", callback_data="menu_callouts"),
            InlineKeyboardButton(text="📈 Trending", callback_data="menu_trending")
        ],
        [
            InlineKeyboardButton(text="🔥 Movers", callback_data="menu_movers")
        ],
        [
            InlineKeyboardButton(text="📋 My Orders", callback_data="my_orders")
        ]
    ])


def callouts_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="50 Callouts — 2 SOL", callback_data="pkg_callouts_50"),
            InlineKeyboardButton(text="100 Callouts — 3.5 SOL", callback_data="pkg_callouts_100")
        ],
        [
            InlineKeyboardButton(text="250 Callouts — 8 SOL", callback_data="pkg_callouts_250"),
            InlineKeyboardButton(text="500 Callouts — 15 SOL", callback_data="pkg_callouts_500")
        ],
        [
            InlineKeyboardButton(text="1000 Callouts — 25 SOL", callback_data="pkg_callouts_1000")
        ],
        [InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")]
    ])


def trending_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Top 3 • 3h — 2.2 SOL", callback_data="pkg_top3_3h"),
            InlineKeyboardButton(text="Top 3 • 6h — 4 SOL", callback_data="pkg_top3_6h")
        ],
        [
            InlineKeyboardButton(text="Top 3 • 12h — 7 SOL", callback_data="pkg_top3_12h"),
            InlineKeyboardButton(text="Top 3 • 24h — 10 SOL", callback_data="pkg_top3_24h")
        ],
        [
            InlineKeyboardButton(text="Top 6 • 3h — 1.5 SOL", callback_data="pkg_top6_3h"),
            InlineKeyboardButton(text="Top 6 • 6h — 2.5 SOL", callback_data="pkg_top6_6h")
        ],
        [
            InlineKeyboardButton(text="Top 6 • 12h — 4 SOL", callback_data="pkg_top6_12h"),
            InlineKeyboardButton(text="Top 6 • 24h — 6 SOL", callback_data="pkg_top6_24h")
        ],
        [
            InlineKeyboardButton(text="Top 12 • 3h — 1 SOL", callback_data="pkg_top12_3h"),
            InlineKeyboardButton(text="Top 12 • 6h — 1.5 SOL", callback_data="pkg_top12_6h")
        ],
        [
            InlineKeyboardButton(text="Top 12 • 12h — 2.5 SOL", callback_data="pkg_top12_12h"),
            InlineKeyboardButton(text="Top 12 • 24h — 4 SOL", callback_data="pkg_top12_24h")
        ],
        [InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")]
    ])


def movers_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Buy Movers — 3 SOL", callback_data="pkg_movers")],
        [InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")]
    ])


def confirm_token_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Confirm", callback_data="confirm_token"),
            InlineKeyboardButton(text="❌ Wrong CA", callback_data="wrong_ca")
        ]
    ])


def skip_kb(skip_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏩ Skip", callback_data=skip_callback)]
    ])


def continue_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➡️ Continue to Payment", callback_data="continue_payment")],
        [InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_order")]
    ])


def payment_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Cancel Order", callback_data="cancel_order")]
    ])


def after_payment_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🏠 Main Menu", callback_data="back_main"),
            InlineKeyboardButton(text="📋 My Orders", callback_data="my_orders")
        ]
    ])


# -------------------- Helpers --------------------

def get_package(callback_data: str):
    if callback_data.startswith("pkg_callouts_"):
        return CALLOUTS.get(callback_data.replace("pkg_", ""))
    if callback_data.startswith("pkg_top"):
        return TRENDING.get(callback_data.replace("pkg_", ""))
    if callback_data == "pkg_movers":
        return MOVERS["movers"]
    return None


async def notify_admins(text: str):
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")


def generate_order_id() -> str:
    return f"PF-{datetime.now().strftime('%y%m%d%H%M%S')}"


def format_number(num):
    try:
        num = float(num)
        if num >= 1_000_000:
            return f"${num/1_000_000:.2f}M"
        elif num >= 1_000:
            return f"${num/1_000:.2f}K"
        else:
            return f"${num:.4f}"
    except:
        return "N/A"


async def scan_token(ca: str) -> dict:
    url = f"https://api.dexscreener.com/latest/dex/tokens/{ca}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status != 200:
                    return {"success": False}
                data = await response.json()
                pairs = data.get("pairs")
                if not pairs:
                    return {"success": False}

                solana_pairs = [p for p in pairs if p.get("chainId") == "solana"] or pairs
                best_pair = max(solana_pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))

                base = best_pair.get("baseToken", {})
                return {
                    "success": True,
                    "name": base.get("name", "Unknown"),
                    "symbol": base.get("symbol", "???"),
                    "ca": ca,
                    "price": f"${float(best_pair.get('priceUsd', 0)):.8f}" if best_pair.get("priceUsd") else "N/A",
                    "market_cap": format_number(best_pair.get("marketCap") or best_pair.get("fdv") or 0),
                    "market_cap_value": float(best_pair.get("marketCap") or best_pair.get("fdv") or 0),
                    "liquidity": format_number(best_pair.get("liquidity", {}).get("usd", 0)),
                    "volume_1h": format_number(best_pair.get("volume", {}).get("h1", 0)),
                    "buys_1h": int(best_pair.get("txns", {}).get("h1", {}).get("buys", 0) or 0),
                    "sells_1h": int(best_pair.get("txns", {}).get("h1", {}).get("sells", 0) or 0),
                    "age_hours": (
                        max(0, (datetime.now().timestamp() * 1000 - int(best_pair["pairCreatedAt"])) / 3600000)
                        if best_pair.get("pairCreatedAt") else None
                    ),
                    "image_url": best_pair.get("info", {}).get("imageUrl") or base.get("imageUrl") or base.get("logoURI"),
                    "dex": best_pair.get("dexId", "Unknown")
                }
    except Exception as e:
        logger.error(f"Scan error: {e}")
        return {"success": False}


async def send_banner_and_text(message: Message, banner_url: str, text: str, reply_markup):
    """Download and upload the banner; keep the menu usable if the image host fails."""
    try:
        timeout = aiohttp.ClientTimeout(total=25)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(banner_url) as response:
                response.raise_for_status()
                image_bytes = await response.read()

        photo = BufferedInputFile(image_bytes, filename="pumpfun-banner.jpg")
        await message.answer_photo(
            photo=photo,
            caption=text,
            reply_markup=reply_markup,
            parse_mode="HTML"
        )
    except Exception:
        logger.exception("Banner failed to load: %s", banner_url)
        await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")


# -------------------- User Handlers --------------------

WELCOME_TEXT = """🚀 <b>Welcome to Pumpfun Boost!</b>

Boost your token’s visibility on <b>Pump.fun</b> and reach more traders.

📢 <b>Callouts</b> — Get discovered in the Callouts feed.
📈 <b>Trending</b> — Gain exposure on the Top 3 / 6 / 12 boards.
🔥 <b>Movers</b> — Reach traders watching market momentum.

✅ Fast delivery  •  🔒 Secure payment verification

Choose a service to get started:"""


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = message.from_user
    # Persist the audience record before sending media so a banner failure
    # cannot prevent a valid /start from registering the user.
    await register_user(user.id, user.username, user.first_name)
    await send_banner_and_text(message, BANNER_MAIN, WELCOME_TEXT, main_menu_kb())
    username = f"@{escape(user.username)}" if user.username else "Not set"
    await notify_admins(
        "🆕 <b>New Bot Start</b>\n\n"
        f"<b>Name:</b> {escape(user.full_name)}\n"
        f"<b>Username:</b> {username}\n"
        f"<b>User ID:</b> <code>{user.id}</code>\n"
        f"<b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )


@dp.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.delete()
    await send_banner_and_text(callback.message, BANNER_MAIN, WELCOME_TEXT, main_menu_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_callouts")
async def show_callouts(callback: CallbackQuery):
    text = (
        "📢 <b>Pump.fun Callouts</b>\n\n"
        "We will push your token into the Callouts section so more users discover it.\n\n"
        "Choose how many callouts you want:"
    )
    await callback.message.delete()
    await send_banner_and_text(callback.message, BANNER_CALLOUTS, text, callouts_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_trending")
async def show_trending(callback: CallbackQuery):
    tokens = await get_trending_tokens()
    text = (
        "📈 <b>Pump.fun Trending</b>\n\n"
        "Get your token ranked on the official Trending board.\n"
        "Higher position + longer duration = much more exposure."
    )
    if tokens:
        text += "\n\n🔥 <b>Currently Trending</b>\n"
        for token in tokens[:10]:
            token_line = f"• <b>{escape(token['name'])}</b> (${escape(token['symbol'])})"
            if token.get("link"):
                token_line += f' — <a href="{escape(token["link"], quote=True)}">View</a>'
            text += token_line + "\n"
    else:
        text += "\n\nNo tokens featured right now."
    text += "\nSelect your package:"
    await callback.message.delete()
    await send_banner_and_text(callback.message, BANNER_TRENDING, text, trending_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_movers")
async def show_movers(callback: CallbackQuery):
    text = (
        "🔥 <b>Pump.fun Movers</b>\n\n"
        "Get listed on the Movers board and attract short-term traders looking for momentum.\n\n"
        "Price: <b>3 SOL</b>"
    )
    await callback.message.delete()
    await send_banner_and_text(callback.message, BANNER_MOVERS, text, movers_kb())
    await callback.answer()


@dp.callback_query(F.data.startswith("pkg_"))
async def select_package(callback: CallbackQuery, state: FSMContext):
    package = get_package(callback.data)
    if not package:
        await callback.answer("Package not found", show_alert=True)
        return

    order_id = generate_order_id()
    await state.update_data(
        package_name=package["name"],
        price=package["price"],
        order_id=order_id
    )

    await callback.message.answer(
        f"✅ Selected: <b>{package['name']}</b>\nPrice: <b>{package['price']} SOL</b>\n\n"
        f"Paste the <b>Contract Address (CA)</b> of your token:",
        parse_mode="HTML"
    )
    await state.set_state(OrderStates.waiting_for_ca)
    await callback.answer()


@dp.message(OrderStates.waiting_for_ca)
async def process_ca(message: Message, state: FSMContext):
    ca = message.text.strip()
    if len(ca) < 32 or len(ca) > 50:
        await message.answer("❌ Invalid CA. Please send a valid Solana contract address.")
        return

    msg = await message.answer("🔍 Scanning token...")
    token_info = await scan_token(ca)

    if not token_info.get("success"):
        await msg.edit_text("❌ Token not found. Please check the CA and try again.")
        return

    await state.update_data(
        ca=ca,
        token_name=token_info["name"],
        token_symbol=token_info["symbol"],
        market_cap=token_info["market_cap"],
        price_usd=token_info["price"],
        liquidity=token_info["liquidity"]
    )

    text = (
        f"🔍 <b>Token Found</b>\n\n"
        f"Name: <b>{token_info['name']}</b>\n"
        f"Symbol: <b>{token_info['symbol']}</b>\n"
        f"CA: <code>{ca}</code>\n"
        f"Price: {token_info['price']}\n"
        f"Market Cap: {token_info['market_cap']}\n"
        f"Liquidity: {token_info['liquidity']}\n\n"
        f"Is this correct?"
    )
    await msg.edit_text(text, reply_markup=confirm_token_kb(), parse_mode="HTML")
    await state.set_state(OrderStates.confirm_token)


@dp.callback_query(F.data == "wrong_ca")
async def wrong_ca(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Please paste the correct <b>Contract Address</b>:", parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_ca)
    await callback.answer()


@dp.callback_query(F.data == "confirm_token")
async def confirm_token(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "💬 Send the <b>Telegram</b> link of the project\nOr press Skip.",
        reply_markup=skip_kb("skip_telegram"), parse_mode="HTML"
    )
    await state.set_state(OrderStates.waiting_for_telegram)
    await callback.answer()


@dp.message(OrderStates.waiting_for_telegram)
async def process_telegram(message: Message, state: FSMContext):
    await state.update_data(telegram=message.text.strip())
    await ask_twitter(message, state)


@dp.callback_query(F.data == "skip_telegram")
async def skip_telegram(callback: CallbackQuery, state: FSMContext):
    await state.update_data(telegram="Not provided")
    await ask_twitter(callback.message, state, edit=True)
    await callback.answer()


async def ask_twitter(msg, state: FSMContext, edit=False):
    text = "🐦 Send the <b>Twitter / X</b> link\nOr press Skip."
    kb = skip_kb("skip_twitter")
    if edit:
        await msg.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await msg.answer(text, reply_markup=kb, parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_twitter)


@dp.message(OrderStates.waiting_for_twitter)
async def process_twitter(message: Message, state: FSMContext):
    await state.update_data(twitter=message.text.strip())
    await ask_website(message, state)


@dp.callback_query(F.data == "skip_twitter")
async def skip_twitter(callback: CallbackQuery, state: FSMContext):
    await state.update_data(twitter="Not provided")
    await ask_website(callback.message, state, edit=True)
    await callback.answer()


async def ask_website(msg, state: FSMContext, edit=False):
    text = "🌐 Send the <b>Website</b>\nOr press Skip."
    kb = skip_kb("skip_website")
    if edit:
        await msg.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await msg.answer(text, reply_markup=kb, parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_website)


@dp.message(OrderStates.waiting_for_website)
async def process_website(message: Message, state: FSMContext):
    await state.update_data(website=message.text.strip())
    await show_final_summary(message, state)


@dp.callback_query(F.data == "skip_website")
async def skip_website(callback: CallbackQuery, state: FSMContext):
    await state.update_data(website="Not provided")
    await show_final_summary(callback.message, state, edit=True)
    await callback.answer()


async def show_final_summary(msg, state: FSMContext, edit=False):
    data = await state.get_data()
    text = (
        f"📋 <b>Order Summary</b>\n\n"
        f"<b>Service:</b> {data.get('package_name')}\n"
        f"<b>Price:</b> {data.get('price')} SOL\n\n"
        f"<b>Token:</b> {data.get('token_name')} ({data.get('token_symbol')})\n"
        f"CA: <code>{data.get('ca')}</code>\n"
        f"Market Cap: {data.get('market_cap')}\n"
        f"Telegram: {data.get('telegram')}\n"
        f"Twitter: {data.get('twitter')}\n"
        f"Website: {data.get('website')}\n\n"
        f"Please review carefully."
    )
    if edit:
        await msg.edit_text(text, reply_markup=continue_kb(), parse_mode="HTML")
    else:
        await msg.answer(text, reply_markup=continue_kb(), parse_mode="HTML")


@dp.callback_query(F.data == "continue_payment")
async def continue_to_payment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = callback.from_user

    await create_order({
        "order_id": data["order_id"],
        "user_id": user.id,
        "username": user.username,
        "package_name": data["package_name"],
        "price": data["price"],
        "ca": data.get("ca"),
        "token_name": data.get("token_name"),
        "token_symbol": data.get("token_symbol"),
        "market_cap": data.get("market_cap"),
        "telegram": data.get("telegram"),
        "twitter": data.get("twitter"),
        "website": data.get("website")
    })

    text = (
        f"💰 <b>Payment</b>\n\n"
        f"Service: {data.get('package_name')}\n"
        f"Price: <b>{data.get('price')} SOL</b>\n\n"
        f"Send exactly <b>{data.get('price')} SOL</b> to:\n\n"
        f"<code>{WALLET_ADDRESS}</code>\n\n"
        f"After payment, reply with the <b>TX hash</b>."
    )
    await callback.message.edit_text(text, reply_markup=payment_kb(), parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_tx)
    await callback.answer()

    await notify_admins(
        f"🛒 <b>New Order</b>\n\n"
        f"User: @{user.username or 'N/A'} (<code>{user.id}</code>)\n"
        f"Service: {data.get('package_name')}\n"
        f"Price: {data.get('price')} SOL\n"
        f"Order: <code>#{data.get('order_id')}</code>\n"
        f"Token: {data.get('token_name')} ({data.get('token_symbol')})\n"
        f"CA: <code>{data.get('ca')}</code>"
    )


@dp.callback_query(F.data == "cancel_order")
async def cancel_order(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if data.get("order_id"):
        await update_order_status(data["order_id"], "cancelled")
    await state.clear()
    await callback.message.edit_text("❌ Order cancelled.", reply_markup=main_menu_kb())
    await callback.answer()


@dp.message(OrderStates.waiting_for_tx)
async def process_tx(message: Message, state: FSMContext):
    tx_hash = message.text.strip()
    data = await state.get_data()

    msg = await message.answer("⏳ Verifying payment on Solana...")

    result = await verify_solana_payment(tx_hash, data.get("price", 0))

    if result["success"]:
        await update_order_status(data["order_id"], "paid", tx_hash)
        await state.clear()

        await msg.edit_text(
            f"✅ <b>Payment Confirmed!</b>\n\n"
            f"Order <code>#{data.get('order_id')}</code> is now active.\n"
            f"We will start delivering shortly.\n\n"
            f"Thank you for using Pumpfun Boost!",
            reply_markup=after_payment_kb(), parse_mode="HTML"
        )

        user = message.from_user
        await notify_admins(
            f"✅ <b>Payment Confirmed</b>\n\n"
            f"User: @{user.username or 'N/A'}\n"
            f"Order: <code>#{data.get('order_id')}</code>\n"
            f"Service: {data.get('package_name')}\n"
            f"Amount: {data.get('price')} SOL\n"
            f"TX: <code>{tx_hash}</code>\n\n"
            f"Use /complete {data.get('order_id')} when finished."
        )
    else:
        await msg.edit_text(f"❌ {result['message']}\n\nPlease try again with a valid TX hash.")


@dp.callback_query(F.data == "my_orders")
async def my_orders_callback(callback: CallbackQuery):
    orders = await get_user_orders(callback.from_user.id)
    if not orders:
        await callback.message.answer("You have no orders yet.")
        await callback.answer()
        return

    text = "📋 <b>Your Orders</b>\n\n"
    for o in orders[:10]:
        text += f"• <code>#{o['order_id']}</code> — {o['package_name']} — <b>{o['status']}</b>\n"
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()


@dp.message(Command("myorders"))
async def cmd_myorders(message: Message):
    orders = await get_user_orders(message.from_user.id)
    if not orders:
        await message.answer("You have no orders yet.")
        return
    text = "📋 <b>Your Orders</b>\n\n"
    for o in orders[:10]:
        text += f"• <code>#{o['order_id']}</code> — {o['package_name']} — <b>{o['status']}</b>\n"
    await message.answer(text, parse_mode="HTML")


# -------------------- Admin Commands --------------------

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


@dp.message(Command("pending"))
async def cmd_pending(message: Message):
    if not is_admin(message.from_user.id):
        return
    orders = await get_orders_by_status("paid")
    if not orders:
        await message.answer("No paid orders waiting.")
        return
    text = "⏳ <b>Paid Orders (Waiting)</b>\n\n"
    for o in orders:
        text += (
            f"• <code>#{o['order_id']}</code>\n"
            f"  {o['package_name']} | {o['price']} SOL\n"
            f"  {o['token_name']} ({o['token_symbol']})\n"
            f"  User: {o['user_id']}\n\n"
        )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("complete"))
async def cmd_complete(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Usage: /complete ORDER_ID")
        return

    order_id = args[1].replace("#", "")
    order = await get_order(order_id)
    if not order:
        await message.answer("Order not found.")
        return

    await update_order_status(order_id, "completed")
    await message.answer(f"✅ Order <code>#{order_id}</code> marked as completed.", parse_mode="HTML")

    try:
        await bot.send_message(
            order["user_id"],
            f"✅ Your order <code>#{order_id}</code> has been completed!\nThank you for using Pumpfun Boost.",
            parse_mode="HTML"
        )
    except:
        pass


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_admin(message.from_user.id):
        return
    stats = await get_stats()
    text = (
        f"📊 <b>Bot Stats</b>\n\n"
        f"Pending Payment: {stats.get('pending_payment', 0)}\n"
        f"Paid: {stats.get('paid', 0)}\n"
        f"In Progress: {stats.get('in_progress', 0)}\n"
        f"Completed: {stats.get('completed', 0)}\n"
        f"Cancelled: {stats.get('cancelled', 0)}\n\n"
        f"Total Revenue: <b>{stats.get('total_revenue', 0):.2f} SOL</b>"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("order"))
async def cmd_order(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Usage: /order ORDER_ID")
        return
    order = await get_order(args[1].replace("#", ""))
    if not order:
        await message.answer("Order not found.")
        return

    text = (
        f"📋 <b>Order #{order['order_id']}</b>\n\n"
        f"Status: <b>{order['status']}</b>\n"
        f"User: {order['user_id']} (@{order.get('username')})\n"
        f"Service: {order['package_name']}\n"
        f"Price: {order['price']} SOL\n"
        f"Token: {order['token_name']} ({order['token_symbol']})\n"
        f"CA: <code>{order['ca']}</code>\n"
        f"TX: <code>{order.get('tx_hash') or 'N/A'}</code>\n"
        f"Created: {order['created_at']}"
    )
    await message.answer(text, parse_mode="HTML")


notification_stats = {"sent": 0, "failed": 0}


async def notify_all_users(text: str, photo_url: str = None):
    """Broadcast with a photo when supplied; token milestone posts always supply their logo."""
    users = await get_bot_users()
    sent = 0
    failed = 0
    for user in users:
        user_id = user["user_id"]
        try:
            if photo_url:
                await bot.send_photo(
                    user_id, photo=photo_url, caption=text, parse_mode="HTML"
                )
            else:
                await bot.send_message(
                    user_id, text, parse_mode="HTML",
                    disable_web_page_preview=True
                )
            sent += 1
        except Exception as e:
            failed += 1
            logger.warning("Announcement delivery failed for user %s: %s", user_id, e)

    notification_stats["sent"] += sent
    notification_stats["failed"] += failed
    logger.info(
        "Broadcast finished: %s delivered, %s failed, %s registered recipients",
        sent, failed, len(users)
    )
    return sent


@dp.message(Command("usercount"))
async def cmd_usercount(message: Message):
    if not is_admin(message.from_user.id):
        return
    users = await get_bot_users()
    total = len(users)
    sent = notification_stats["sent"]
    failed = notification_stats["failed"]
    await message.answer(
        "👥 <b>Bot Audience Statistics</b>\\n\\n"
        f"📋 Registered users: <b>{total}</b>\\n"
        f"✅ Successful deliveries (since restart): <b>{sent}</b>\\n"
        f"❌ Failed deliveries (since restart): <b>{failed}</b>\\n"
        f"📨 Total delivery attempts: <b>{sent + failed}</b>\\n\\n"
        "Note: Telegram does not provide a way to ping users in advance. "
        "Successful/failed delivery counts are tracked from actual broadcast attempts "
        "and reset when the bot restarts."
    ,
        parse_mode="HTML"
    )


def trending_post_review_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Publish to all users", callback_data="trendingpost_publish"),
            InlineKeyboardButton(text="❌ Cancel", callback_data="trendingpost_cancel")
        ]
    ])


@dp.message(Command("trendingpost"))
async def cmd_trendingpost(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    args = message.text.split(maxsplit=1)
    if len(args) != 2:
        await message.answer("Usage: /trendingpost CONTRACT_ADDRESS")
        return

    ca = args[1].strip()
    if len(ca) < 32 or len(ca) > 50:
        await message.answer("❌ That does not look like a valid Solana contract address.")
        return

    status = await message.answer("🔎 Fetching token data from DexScreener...")
    token = await scan_token(ca)
    if not token.get("success"):
        await status.edit_text("❌ Token data not found. Check the contract address and try again.")
        return

    age = f"{token['age_hours']:.1f}h" if token.get("age_hours") is not None else "N/A"
    pump_url = f"https://pump.fun/coin/{ca}"
    chart_url = f"https://dexscreener.com/solana/{ca}"
    post = (
        "🚨 <b>NEW PUMP.FUN TRENDING</b>\n"
        f"🪙 <b>{escape(token['name'])} (${escape(token['symbol'])})</b>\n"
        f"⏱ Age: {age}\n\n"
        "📊 <b>Stats</b>\n"
        f"💎 Market Cap: {escape(token['market_cap'])}\n"
        f"💧 Liquidity: {escape(token['liquidity'])}\n"
        f"📊 Volume (1H): {escape(token['volume_1h'])}\n"
        f"🛒 Buys (1H): {token['buys_1h']}  |  Sells: {token['sells_1h']}\n\n"
        f"📄 <b>CA:</b> <code>{escape(ca)}</code>\n"
        f"🚀 <a href=\"{pump_url}\">Buy on Pump.fun</a>  |  "
        f"📈 <a href=\"{chart_url}\">View Chart</a>\n"
        f"{DISCLAIMER}"
    )

    image_url = token.get("image_url")
    if not image_url:
        await status.edit_text(
            "❌ This token has no logo image available from DexScreener. "
            "A logo is mandatory for trending announcements, so nothing was prepared or sent."
        )
        return

    await state.update_data(
        pending_trending_post=post,
        pending_trending_ca=ca,
        pending_trending_image=image_url,
        pending_trending_name=token['name'],
        pending_trending_symbol=token['symbol'],
        pending_trending_market_cap=token['market_cap_value']
    )
    await status.delete()
    review_text = (
        "👀 <b>Review your trending announcement below.</b>\\n"
        "Nothing will be sent to users until you approve it.\\n\\n"
        + post
    )
    try:
        await message.answer_photo(
            photo=image_url,
            caption=review_text,
            reply_markup=trending_post_review_kb(),
            parse_mode="HTML"
        )
    except Exception as e:
        await state.update_data(
            pending_trending_post=None,
            pending_trending_ca=None,
            pending_trending_image=None
        )
        logger.warning("Could not display mandatory token logo for %s: %s", ca, e)
        await message.answer(
            "❌ The token logo could not be loaded by Telegram. "
            "The announcement was not created. Please fix the token image and try again."
        )


@dp.callback_query(F.data == "trendingpost_publish")
async def publish_trendingpost(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return

    data = await state.get_data()
    post = data.get("pending_trending_post")
    ca = data.get("pending_trending_ca")
    image_url = data.get("pending_trending_image")
    token_name = data.get("pending_trending_name")
    token_symbol = data.get("pending_trending_symbol")
    baseline_market_cap = data.get("pending_trending_market_cap")
    if not post or not ca:
        await callback.answer("This preview has expired. Generate it again.", show_alert=True)
        return
    if not image_url:
        await callback.answer("A token logo is mandatory. Generate a preview with a valid logo.", show_alert=True)
        return

    await callback.answer("Publishing logo announcement...")
    sent = await notify_all_users(post, photo_url=image_url)
    if not baseline_market_cap or baseline_market_cap <= 0:
        await callback.message.answer("⚠️ Announcement sent, but tracking could not start: no usable market cap.")
    else:
        await add_tracked_coin(ca, token_name, token_symbol, image_url, baseline_market_cap)
        logger.info("Started milestone tracking for %s (%s) from market cap %s", token_name, ca, baseline_market_cap)
    await state.update_data(
        pending_trending_post=None,
        pending_trending_ca=None,
        pending_trending_image=None
    )
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "✅ <b>Trending announcement published.</b>\n"
        f"Notifications delivered: <b>{sent}</b> users.",
        parse_mode="HTML"
    )
    logger.info("Trending post approved by admin %s for %s; delivered to %s users",
                callback.from_user.id, ca, sent)


@dp.callback_query(F.data == "trendingpost_cancel")
async def cancel_trendingpost(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return

    await state.update_data(
        pending_trending_post=None,
        pending_trending_ca=None,
        pending_trending_image=None
    )
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("❌ Trending announcement cancelled. No users were notified.")
    await callback.answer("Cancelled.")


@dp.message(Command("trendinglist"))
async def cmd_trendinglist(message: Message):
    if not is_admin(message.from_user.id):
        return
    tokens = await get_trending_tokens()
    if not tokens:
        await message.answer("No trending tokens have been added yet.")
        return
    lines = ["📈 <b>Current Trending Tokens</b>"]
    for token in tokens:
        lines.append(
            f"\n<b>#{token['id']} — {escape(token['name'])} (${escape(token['symbol'])})</b>\n"
            f"CA: <code>{escape(token['ca'])}</code>"
            + (f"\nLink: {escape(token['link'])}" if token.get("link") else "")
        )
    await message.answer("\n".join(lines), parse_mode="HTML", disable_web_page_preview=True)


@dp.message(Command("trendingadd"))
async def cmd_trendingadd(message: Message):
    if not is_admin(message.from_user.id):
        return
    raw = message.text.partition(" ")[2].strip()
    parts = [part.strip() for part in raw.split("|")]
    if len(parts) not in (3, 4) or any(not part for part in parts[:3]):
        await message.answer("Usage:\n/trendingadd Name | SYMBOL | ContractAddress | Link(optional)")
        return
    name, symbol, ca = parts[:3]
    link = parts[3] if len(parts) == 4 else ""
    token_id = await add_trending_token(name, symbol, ca, link)
    sent = await notify_all_users(
        "🔥 <b>New Trending Token Added!</b>\n\n"
        f"<b>{escape(name)} (${escape(symbol)})</b>\n"
        f"CA: <code>{escape(ca)}</code>"
        + (f'\n<a href="{escape(link, quote=True)}">View token</a>' if link else "")
        + f"\n\n{DISCLAIMER}"
    )
    await message.answer(f"✅ Added token #{token_id}. Notification sent to {sent} users.")


@dp.message(Command("trendingedit"))
async def cmd_trendingedit(message: Message):
    if not is_admin(message.from_user.id):
        return
    raw = message.text.partition(" ")[2].strip()
    parts = [part.strip() for part in raw.split("|")]
    if len(parts) not in (4, 5) or not parts[0].isdigit() or any(not part for part in parts[1:4]):
        await message.answer("Usage:\n/trendingedit ID | Name | SYMBOL | ContractAddress | Link(optional)")
        return
    token_id = int(parts[0])
    name, symbol, ca = parts[1:4]
    link = parts[4] if len(parts) == 5 else ""
    if not await update_trending_token(token_id, name, symbol, ca, link):
        await message.answer("Token ID not found.")
        return
    sent = await notify_all_users(
        "🔔 <b>Trending Token Updated</b>\n\n"
        f"<b>{escape(name)} (${escape(symbol)})</b>\n"
        f"CA: <code>{escape(ca)}</code>"
        + (f'\n<a href="{escape(link, quote=True)}">View token</a>' if link else "")
        + f"\n\n{DISCLAIMER}"
    )
    await message.answer(f"✅ Updated token #{token_id}. Notification sent to {sent} users.")


@dp.message(Command("trendingremove"))
async def cmd_trendingremove(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split(maxsplit=1)
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("Usage: /trendingremove ID")
        return
    token_id = int(args[1])
    tokens = await get_trending_tokens()
    token = next((item for item in tokens if item["id"] == token_id), None)
    if not token:
        await message.answer("Token ID not found.")
        return
    await delete_trending_token(token_id)
    sent = await notify_all_users(
        "➖ <b>Trending Token Removed</b>\n\n"
        f"<b>{escape(token['name'])} (${escape(token['symbol'])})</b> is no longer featured."
    )
    await message.answer(f"✅ Removed token #{token_id}. Notification sent to {sent} users.")


# -------------------- Main --------------------


async def monitor_trending_coins():
    """Poll published trending coins and announce each milestone once."""
    milestones = (2, 3, 5, 10)
    while True:
        try:
            tracked = await get_tracked_coins()
            for coin in tracked:
                try:
                    latest = await scan_token(coin["ca"])
                    current = latest.get("market_cap_value") if latest.get("success") else None
                    if not current or current <= 0:
                        continue
                    baseline = float(coin["baseline_market_cap"])
                    if baseline <= 0:
                        continue
                    await update_coin_market_cap(coin["ca"], current)
                    for multiple in milestones:
                        sent_flag = coin.get(f"milestone_{multiple}x_sent", False)
                        if sent_flag or current < baseline * multiple:
                            continue
                        message = (
                            f"📈 <b>{escape(coin['name'])} ($" + escape(coin["symbol"]) + ") "
                            f"is up {multiple}X 📈</b>\n"
                            "from ⚡ <b>Entry Signal</b>\n\n"
                            f"{format_number(baseline)} → {format_number(current)}\n\n"
                            f"📄 CA: <code>{escape(coin['ca'])}</code>\n"
                            "📊 <a href=\"https://dexscreener.com/solana/"
                            + escape(coin["ca"]) + "\">View Chart</a>\n\n"
                            + DISCLAIMER
                        )
                        await notify_all_users(message, photo_url=coin["image_url"])
                        await mark_coin_milestone(coin["ca"], multiple, current)
                        logger.info("Milestone %sx reached for %s: %s -> %s",
                                    multiple, coin["ca"], baseline, current)
                except Exception:
                    logger.exception("Milestone tracking failed for %s", coin.get("ca"))
        except Exception:
            logger.exception("Trending coin monitor cycle failed")
        await asyncio.sleep(90)


async def main():
    await init_db()
    logger.info("PostgreSQL database initialized. Bot starting...")
    monitor_task = asyncio.create_task(monitor_trending_coins())
    try:
        await dp.start_polling(bot)
    finally:
        monitor_task.cancel()
        try:
            await monitor_task
        except asyncio.CancelledError:
            pass
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
