import asyncio
import logging
from datetime import datetime
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, ADMIN_IDS, WALLET_ADDRESS, CALLOUTS, TRENDING, MOVERS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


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
        [
            InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")
        ]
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
        [
            InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")
        ]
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
            InlineKeyboardButton(text="💬 Support", callback_data="support")
        ]
    ])


# -------------------- Helpers --------------------

def get_package(callback_data: str):
    if callback_data.startswith("pkg_callouts_"):
        key = callback_data.replace("pkg_", "")
        return CALLOUTS.get(key)
    if callback_data.startswith("pkg_top"):
        key = callback_data.replace("pkg_", "")
        return TRENDING.get(key)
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
    return f"PF-{datetime.now().strftime('%H%M%S')}"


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
    """
    Real token scanner using DexScreener API (free, no key required)
    """
    url = f"https://api.dexscreener.com/latest/dex/tokens/{ca}"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status != 200:
                    return {"success": False}

                data = await response.json()
                pairs = data.get("pairs")

                if not pairs or len(pairs) == 0:
                    return {"success": False}

                # Prefer Solana pairs and highest liquidity
                solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                if not solana_pairs:
                    solana_pairs = pairs

                # Sort by liquidity
                best_pair = max(
                    solana_pairs,
                    key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0)
                )

                base_token = best_pair.get("baseToken", {})
                name = base_token.get("name", "Unknown")
                symbol = base_token.get("symbol", "???")
                price_usd = best_pair.get("priceUsd", "N/A")
                market_cap = best_pair.get("marketCap") or best_pair.get("fdv") or 0
                liquidity = best_pair.get("liquidity", {}).get("usd", 0)

                return {
                    "success": True,
                    "name": name,
                    "symbol": symbol,
                    "ca": ca,
                    "price": f"${float(price_usd):.8f}" if price_usd not in ["N/A", None] else "N/A",
                    "market_cap": format_number(market_cap),
                    "liquidity": format_number(liquidity),
                    "dex": best_pair.get("dexId", "Unknown"),
                    "pair_url": best_pair.get("url", "")
                }

    except Exception as e:
        logger.error(f"Error scanning token {ca}: {e}")
        return {"success": False}


# -------------------- Handlers --------------------

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    text = (
        "🚀 Welcome to Pumpfun Boost\n\n"
        "Boost your token on Pump.fun with real visibility.\n\n"
        "We offer three services:\n\n"
        "📢 Callouts – Push your token into the Callouts feed\n"
        "📈 Trending – Rank on the Trending board\n"
        "🔥 Movers – Appear on the Movers list\n\n"
        "Select a service below to see packages:"
    )
    await message.answer(text, reply_markup=main_menu_kb())


@dp.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    text = (
        "🚀 Welcome to Pumpfun Boost\n\n"
        "Boost your token on Pump.fun with real visibility.\n\n"
        "We offer three services:\n\n"
        "📢 Callouts – Push your token into the Callouts feed\n"
        "📈 Trending – Rank on the Trending board\n"
        "🔥 Movers – Appear on the Movers list\n\n"
        "Select a service below to see packages:"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_callouts")
async def show_callouts(callback: CallbackQuery):
    text = (
        "📢 Pump.fun Callouts\n\n"
        "We will post your token in the Callouts section so more users see it.\n\n"
        "Choose how many callouts you want:"
    )
    await callback.message.edit_text(text, reply_markup=callouts_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_trending")
async def show_trending(callback: CallbackQuery):
    text = (
        "📈 Pump.fun Trending\n\n"
        "Get your token ranked on the official Trending board.\n\n"
        "Higher position + longer time = more exposure."
    )
    await callback.message.edit_text(text, reply_markup=trending_kb())
    await callback.answer()


@dp.callback_query(F.data == "menu_movers")
async def show_movers(callback: CallbackQuery):
    text = (
        "🔥 Pump.fun Movers\n\n"
        "Get your token listed on the Movers board for maximum short-term visibility.\n\n"
        "Price: 3 SOL"
    )
    await callback.message.edit_text(text, reply_markup=movers_kb())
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
        order_id=order_id,
        callback_data=callback.data
    )

    text = (
        f"✅ You selected: <b>{package['name']}</b>\n"
        f"Price: <b>{package['price']} SOL</b>\n\n"
        f"Please paste the <b>Contract Address (CA)</b> of the token you want to promote:"
    )
    await callback.message.edit_text(text, parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_ca)
    await callback.answer()


@dp.message(OrderStates.waiting_for_ca)
async def process_ca(message: Message, state: FSMContext):
    ca = message.text.strip()

    # Basic Solana address validation
    if len(ca) < 32 or len(ca) > 50:
        await message.answer("❌ Invalid Contract Address. Please send a valid Solana CA.")
        return

    scanning_msg = await message.answer("🔍 Scanning token on DexScreener...")

    token_info = await scan_token(ca)

    if not token_info.get("success"):
        await scanning_msg.edit_text("❌ Could not find this token. Please check the CA and try again.")
        return

    await state.update_data(
        ca=ca,
        token_name=token_info.get("name", "Unknown"),
        token_symbol=token_info.get("symbol", "???"),
        market_cap=token_info.get("market_cap", "N/A"),
        price_usd=token_info.get("price", "N/A"),
        liquidity=token_info.get("liquidity", "N/A"),
        dex=token_info.get("dex", "N/A")
    )

    text = (
        f"🔍 <b>Token Found</b>\n\n"
        f"Name: <b>{token_info.get('name')}</b>\n"
        f"Symbol: <b>{token_info.get('symbol')}</b>\n"
        f"CA: <code>{ca}</code>\n"
        f"Price: {token_info.get('price')}\n"
        f"Market Cap: {token_info.get('market_cap')}\n"
        f"Liquidity: {token_info.get('liquidity')}\n"
        f"DEX: {token_info.get('dex')}\n\n"
        f"Is this the correct token?"
    )
    await scanning_msg.edit_text(text, reply_markup=confirm_token_kb(), parse_mode="HTML")
    await state.set_state(OrderStates.confirm_token)


@dp.callback_query(F.data == "wrong_ca")
async def wrong_ca(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Please paste the correct <b>Contract Address (CA)</b>:",
        parse_mode="HTML"
    )
    await state.set_state(OrderStates.waiting_for_ca)
    await callback.answer()


@dp.callback_query(F.data == "confirm_token")
async def confirm_token(callback: CallbackQuery, state: FSMContext):
    text = (
        "💬 Please send the <b>Telegram</b> link of the project\n\n"
        "Or press Skip if not available."
    )
    await callback.message.edit_text(text, reply_markup=skip_kb("skip_telegram"), parse_mode="HTML")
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


async def ask_twitter(message_or_msg, state: FSMContext, edit: bool = False):
    text = (
        "🐦 Please send the <b>Twitter / X</b> link of the project\n\n"
        "Or press Skip if not available."
    )
    kb = skip_kb("skip_twitter")
    if edit:
        await message_or_msg.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await message_or_msg.answer(text, reply_markup=kb, parse_mode="HTML")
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


async def ask_website(message_or_msg, state: FSMContext, edit: bool = False):
    text = (
        "🌐 Please send the <b>Website</b> of the project\n\n"
        "Or press Skip if not available."
    )
    kb = skip_kb("skip_website")
    if edit:
        await message_or_msg.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await message_or_msg.answer(text, reply_markup=kb, parse_mode="HTML")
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


async def show_final_summary(message_or_msg, state: FSMContext, edit: bool = False):
    data = await state.get_data()

    text = (
        f"📋 <b>Order Summary</b>\n\n"
        f"<b>Service:</b> {data.get('package_name')}\n"
        f"<b>Price:</b> {data.get('price')} SOL\n\n"
        f"<b>Token Details:</b>\n"
        f"• Name: {data.get('token_name')} ({data.get('token_symbol')})\n"
        f"• CA: <code>{data.get('ca')}</code>\n"
        f"• Price: {data.get('price_usd')}\n"
        f"• Market Cap: {data.get('market_cap')}\n"
        f"• Liquidity: {data.get('liquidity')}\n"
        f"• Telegram: {data.get('telegram')}\n"
        f"• Twitter: {data.get('twitter')}\n"
        f"• Website: {data.get('website')}\n\n"
        f"Please review everything carefully."
    )

    if edit:
        await message_or_msg.edit_text(text, reply_markup=continue_kb(), parse_mode="HTML")
    else:
        await message_or_msg.answer(text, reply_markup=continue_kb(), parse_mode="HTML")


@dp.callback_query(F.data == "continue_payment")
async def continue_to_payment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()

    text = (
        f"💰 <b>Payment</b>\n\n"
        f"Service: {data.get('package_name')}\n"
        f"Price: <b>{data.get('price')} SOL</b>\n\n"
        f"Send exactly <b>{data.get('price')} SOL</b> to:\n\n"
        f"<code>{WALLET_ADDRESS}</code>\n\n"
        f"After sending, reply with the <b>Transaction Signature (TX hash)</b>."
    )

    await callback.message.edit_text(text, reply_markup=payment_kb(), parse_mode="HTML")
    await state.set_state(OrderStates.waiting_for_tx)
    await callback.answer()

    # Notify admins
    user = callback.from_user
    admin_text = (
        f"🛒 <b>New Order Ready for Payment</b>\n\n"
        f"User: @{user.username or 'N/A'} (ID: {user.id})\n"
        f"Service: {data.get('package_name')}\n"
        f"Price: {data.get('price')} SOL\n"
        f"Order ID: #{data.get('order_id')}\n\n"
        f"Token: {data.get('token_name')} ({data.get('token_symbol')})\n"
        f"CA: <code>{data.get('ca')}</code>\n"
        f"Market Cap: {data.get('market_cap')}\n"
        f"Telegram: {data.get('telegram')}\n"
        f"Twitter: {data.get('twitter')}\n"
        f"Website: {data.get('website')}"
    )
    await notify_admins(admin_text)


@dp.callback_query(F.data == "cancel_order")
async def cancel_order(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "❌ Order cancelled.\n\nYou can start again anytime.",
        reply_markup=main_menu_kb()
    )
    await callback.answer()


@dp.message(OrderStates.waiting_for_tx)
async def process_tx(message: Message, state: FSMContext):
    tx_hash = message.text.strip()
    data = await state.get_data()

    await message.answer(
        "⏳ Payment received!\n\nWe are verifying your transaction...\nThis usually takes less than 1 minute."
    )

    # Placeholder verification - replace with real Solana RPC later
    is_valid = len(tx_hash) > 20

    if is_valid:
        await state.clear()

        success_text = (
            f"✅ <b>Payment Confirmed!</b>\n\n"
            f"Your order is now active.\n\n"
            f"Service: {data.get('package_name')}\n"
            f"Order ID: #{data.get('order_id')}\n\n"
            f"We will start delivering shortly.\n"
            f"Thank you for using Pumpfun Boost!"
        )
        await message.answer(success_text, reply_markup=after_payment_kb(), parse_mode="HTML")

        user = message.from_user
        admin_text = (
            f"✅ <b>Payment Confirmed</b>\n\n"
            f"User: @{user.username or 'N/A'} (ID: {user.id})\n"
            f"Service: {data.get('package_name')}\n"
            f"Price: {data.get('price')} SOL\n"
            f"Order ID: #{data.get('order_id')}\n\n"
            f"Token: {data.get('token_name')} ({data.get('token_symbol')})\n"
            f"CA: <code>{data.get('ca')}</code>\n"
            f"TX: <code>{tx_hash}</code>"
        )
        await notify_admins(admin_text)
    else:
        await message.answer("❌ Invalid transaction hash. Please send a valid Solana TX signature.")


@dp.callback_query(F.data == "support")
async def support(callback: CallbackQuery):
    await callback.message.answer(
        "💬 Support\n\nPlease contact the admin for any issues."
    )
    await callback.answer()


async def main():
    logger.info("Bot is starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
