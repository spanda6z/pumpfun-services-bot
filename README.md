# Pumpfun Boost Bot

Professional Telegram bot for selling Pump.fun visibility services:

- **Callouts**
- **Trending**
- **Movers**

## Features

- Clean multi-button menus
- Package selection
- **Token details collection** (Name, CA, Twitter, Telegram, etc.)
- Order summary + payment screen
- Admin notifications (with full token details)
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

## Flow

1. User selects service & package
2. Bot asks for Token Details
3. User sends token info
4. Bot shows Order Summary + Payment instructions
5. User sends TX hash
6. Bot confirms (currently placeholder verification)

## Notes

- Payment verification is currently a placeholder. Integrate Solana RPC (Helius / QuickNode) for production.
- User state is stored in memory. Add a database for production use.
