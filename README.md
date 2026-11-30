# Pumpfun Boost Bot — Professional Version

Full-featured Telegram bot for selling Pump.fun Callouts, Trending & Movers services.

## Features

### User Side
- Clean multi-button menus
- Real-time CA scanning (DexScreener)
- Step-by-step flow with Skip options
- Order Summary before payment
- Real Solana payment verification
- `/myorders` command + button

### Admin Side
- `/pending` — show paid orders waiting for delivery
- `/complete ORDER_ID` — mark order as completed + notify user
- `/stats` — revenue & order statistics
- `/order ORDER_ID` — view full order details
- Automatic admin notifications
- Admin-managed trending token list with subscriber notifications on add, edit, and removal

### Technical
- SQLite database for all orders
- Order statuses: pending_payment → paid → completed / cancelled
- Helius API support (recommended) + public RPC fallback
- Clean modular code

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:
```
BOT_TOKEN=...
ADMIN_IDS=123456789,987654321
WALLET_ADDRESS=YourSolanaWallet
HELIUS_API_KEY=optional_but_recommended
```

Run:
```bash
python bot.py
```

## Admin Commands

| Command | Description |
|--------|-------------|
| `/pending` | Show paid orders |
| `/complete PF-xxxxxx` | Mark order completed |
| `/stats` | Show statistics |
| `/order PF-xxxxxx` | View order details |
| `/trendinglist` | List featured tokens |
| `/trendingadd Name \| SYMBOL \| CA \| Link` | Add a token and notify users |
| `/trendingedit ID | Name \| SYMBOL \| CA \| Link` | Edit a token and notify users |
| `/trendingremove ID` | Remove a token and notify users |
| `/trendingpost CONTRACT_ADDRESS` | Fetch live DexScreener stats, format a trending post, and notify all registered bot users |
| `/usercount` | Show registered users and broadcast delivery statistics (admin) |

## Notes

- For best payment verification, add a free Helius API key (https://helius.dev)
- Database file `orders.db` is created automatically
