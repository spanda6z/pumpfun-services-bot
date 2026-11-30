# Pump.fun Services Bot

Professional Telegram bot for selling Pump.fun visibility services:

- **Callouts**
- **Trending**
- **Movers**

Features:
- Clean multi-button menus
- Full package selection flow
- Automatic order summary
- Admin notifications
- Unique Order IDs
- Ready for Solana payment verification

## Setup

1. Clone the repository
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Copy `.env.example` to `.env` and fill in your values
4. Run the bot:
```bash
python bot.py
```

## Configuration

Edit `.env`:

```
BOT_TOKEN=your_telegram_bot_token
ADMIN_IDS=123456789,987654321
WALLET_ADDRESS=YourSolanaWalletAddress
```

## Notes

- Payment verification is currently a placeholder. You can integrate Solana RPC (Helius, QuickNode, or public RPC) to automatically check transactions.
- The bot stores temporary user state in memory. For production, add a database (SQLite / Redis / MongoDB).
