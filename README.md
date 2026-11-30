# Pumpfun Boost Bot

Professional Telegram bot for selling Pump.fun visibility services (Callouts, Trending, Movers).

## Features

- Clean multi-button menus
- Real-time **CA Scanner** using DexScreener API
- Step-by-step flow with skip options
- Full order summary before payment
- Admin notifications with complete token details
- Unique Order IDs

## Flow

1. Select service & package
2. Paste Contract Address (CA)
3. Bot scans token live → shows Name, Symbol, Price, Market Cap, Liquidity
4. User confirms token
5. Ask Telegram → Skip available
6. Ask Twitter → Skip available
7. Ask Website → Skip available
8. Final Order Summary + Continue button
9. Payment screen

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with BOT_TOKEN, ADMIN_IDS, WALLET_ADDRESS
python bot.py
```

## Notes

- Token scanning uses free DexScreener API (no key required)
- Payment verification is still a placeholder (ready for Solana RPC integration)
