# Pumpfun Boost Bot

Professional Telegram bot for selling Pump.fun visibility services (Callouts, Trending, Movers).

## New Improved Flow

1. User selects service & package
2. Bot asks for **Contract Address (CA)** only
3. Bot scans the CA and shows token info (Name, Symbol, Market Cap...)
4. User confirms the token
5. Bot asks for Telegram → Skip available
6. Bot asks for Twitter → Skip available
7. Bot asks for Website → Skip available
8. Final Order Summary with all details + Continue button
9. Payment screen

## Features

- Step-by-step clean flow
- CA scanning (placeholder ready for real API)
- Skip options for socials
- Full order summary before payment
- Admin notifications with complete token details
- Unique Order IDs

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your BOT_TOKEN, ADMIN_IDS, WALLET_ADDRESS
python bot.py
```

## Important

The `scan_token()` function is currently a placeholder.  
Replace it with a real API (Birdeye, DexScreener, Helius, or pump.fun) for production use.
