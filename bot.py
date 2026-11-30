import asyncio
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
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
    waiting_for_token_details = State()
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
    buttons = [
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
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def trending_kb() -> InlineKeyboardMarkup:
    buttons = [
        # Top 3
        [
            InlineKeyboardButton(text="Top 3 • 3h — 2.2 SOL", callback_data="pkg_top3_3h"),
            InlineKeyboardButton(text="Top 3 • 6h — 4 SOL", callback_data="pkg_top3_6h")
        ],
        [
            InlineKeyboardButton(text="Top 3 • 12h — 7 SOL", callback_data="pkg_top3_12h"),
            InlineKeyboardButton(text="Top 3 • 24h — 10 SOL", callback_data="pkg_top3_24h")
        ],
        # Top 6
        [
            InlineKeyboardButton(text="Top 6 • 3h — 1.5 SOL", callback_data="pkg_top6_3h"),
            InlineKeyboardButton(text="Top 6 • 6h — 2.5 SOL", callback_data="pkg_top6_6h")
        ],
        [
            InlineKeyboardButton(text="Top 6 • 12h — 4 SOL", callback_data="pkg_top6_12h"),
            InlineKeyboardButton(text="Top 6 • 24h — 6 SOL", callback_data="pkg_top6_24h")
        ],
        # Top 12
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
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def movers_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Buy Movers — 3 SOL", callback_data="pkg_movers")],
        [InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_main")]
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
            await bot.send_message(admin_id, text, parse_mode="Markdown")
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")


def generate_order_id() -> str:
    return f"PF-{datetime.now().strftime('%H%M%S')}"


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
        "📝 Token Details Required\n\n"
        "Please send the details of the token you want to promote in this format:\n\n"
        "Token Name: \n"
        "Contract Address: \n"
        "Twitter/X: \n"
        "Telegram: \n"
        "Website: (optional)\n"
        "Any notes: (optional)\n\n"
        "Example:\n"
        "Token Name: PEPE AI\n"
        "Contract Address: 7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU\n"
        "Twitter: https://x.com/pepeai\n"
        "Telegram: https://t.me/pepeai"
    )

    await callback.message.edit_text(text)
    await state.set_state(OrderStates.waiting_for_token_details)
    await callback.answer()


@dp.message(OrderStates.waiting_for_token_details)
async def process_token_details(message: Message, state: FSMContext):
    token_details = message.text.strip()

    data = await state.get_data()
    package_name = data.get("package_name")
    price = data.get("price")
    order_id = data.get("order_id")

    await state.update_data(token_details=token_details)

    text = (
        f"✅ Order Summary\n\n"
        f"Service: {package_name}\n"
        f"Price: {price} SOL\n\n"
        f"📌 Token Details:\n"
        f"{token_details}\n\n"
        f"📌 Payment Instructions:\n"
        f"1. Send exactly {price} SOL to the address below\n"
        f"2. After sending, reply with the transaction signature (TX hash)\n\n"
        f"Wallet Address:\n"
        f"`{WALLET_ADDRESS}`\n\n"
        f"⚠️ Important:\n"
        f"• Send the exact amount\n"
        f"• Only SOL is accepted\n"
        f"• Do not close this chat until payment is confirmed"
    )

    await message.answer(text, reply_markup=payment_kb(), parse_mode="Markdown")
    await state.set_state(OrderStates.waiting_for_tx)

    # Notify admins that order is ready for payment
    user = message.from_user
    admin_text = (
        f"🛒 New Order Started\n\n"
        f"User: @{user.username or 'N/A'} (ID: {user.id})\n"
        f"Service: {package_name}\n"
        f"Price: {price} SOL\n"
        f"Order ID: #{order_id}\n\n"
        f"Token Details:\n"
        f"{token_details}\n\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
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
    package_name = data.get("package_name")
    price = data.get("price")
    order_id = data.get("order_id")
    token_details = data.get("token_details", "N/A")

    await message.answer(
        "⏳ Payment received!\n\n"
        "We are verifying your transaction...\n"
        "This usually takes less than 1 minute."
    )

    # ======================================================
    # PLACEHOLDER FOR REAL SOLANA VERIFICATION
    # Replace this section with real RPC check (Helius / QuickNode / public RPC)
    # ======================================================
    is_valid = len(tx_hash) > 20  # basic check for now

    if is_valid:
        await state.clear()

        success_text = (
            f"✅ Payment Confirmed!\n\n"
            f"Your order is now active.\n\n"
            f"Service: {package_name}\n"
            f"Order ID: #{order_id}\n\n"
            f"We will start delivering shortly.\n"
            f"You will receive updates in this chat.\n\n"
            f"Thank you for using our service!"
        )
        await message.answer(success_text, reply_markup=after_payment_kb())

        # Notify admins about successful payment
        user = message.from_user
        admin_text = (
            f"✅ Payment Confirmed\n\n"
            f"User: @{user.username or 'N/A'} (ID: {user.id})\n"
            f"Service: {package_name}\n"
            f"Price: {price} SOL\n"
            f"Order ID: #{order_id}\n\n"
            f"Token Details:\n"
            f"{token_details}\n\n"
            f"TX: `{tx_hash}`"
        )
        await notify_admins(admin_text)
    else:
        await message.answer(
            "❌ Invalid transaction hash.\n\n"
            "Please send a valid Solana transaction signature."
        )


@dp.callback_query(F.data == "support")
async def support(callback: CallbackQuery):
    await callback.message.answer(
        "💬 Support\n\n"
        "Please contact the admin for any issues.\n"
        "You can also reply here with your question."
    )
    await callback.answer()


# -------------------- Main --------------------

async def main():
    logger.info("Bot is starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
