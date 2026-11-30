import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
WALLET_ADDRESS = os.getenv("WALLET_ADDRESS", "YOUR_SOLANA_WALLET_ADDRESS")
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "")

# Packages
CALLOUTS = {
    "callouts_50": {"name": "50 Callouts", "price": 2.0},
    "callouts_100": {"name": "100 Callouts", "price": 3.5},
    "callouts_250": {"name": "250 Callouts", "price": 8.0},
    "callouts_500": {"name": "500 Callouts", "price": 15.0},
    "callouts_1000": {"name": "1000 Callouts", "price": 25.0},
}

TRENDING = {
    "top3_3h": {"name": "Top 3 Trending • 3h", "price": 2.2},
    "top3_6h": {"name": "Top 3 Trending • 6h", "price": 4.0},
    "top3_12h": {"name": "Top 3 Trending • 12h", "price": 7.0},
    "top3_24h": {"name": "Top 3 Trending • 24h", "price": 10.0},
    "top6_3h": {"name": "Top 6 Trending • 3h", "price": 1.5},
    "top6_6h": {"name": "Top 6 Trending • 6h", "price": 2.5},
    "top6_12h": {"name": "Top 6 Trending • 12h", "price": 4.0},
    "top6_24h": {"name": "Top 6 Trending • 24h", "price": 6.0},
    "top12_3h": {"name": "Top 12 Trending • 3h", "price": 1.0},
    "top12_6h": {"name": "Top 12 Trending • 6h", "price": 1.5},
    "top12_12h": {"name": "Top 12 Trending • 12h", "price": 2.5},
    "top12_24h": {"name": "Top 12 Trending • 24h", "price": 4.0},
}

MOVERS = {
    "movers": {"name": "Movers", "price": 3.0}
}
