import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Admin IDs (list of integers)
ADMIN_IDS = [int(id) for id in os.getenv("ADMIN_IDS", "").split(",") if id]

# Scan frequency for spreads (in seconds)
SCAN_INTERVAL = int(os.getenv("SCAN_INTERVAL", "5"))

# Database path
DB_PATH = "data/settings.db"

# Supported Exchanges
SUPPORTED_EXCHANGES = [
    "binance",
    "okx",
    "bybit",
    "bitget",
    "bingx",
    "mexc",
    "gate",
    "uniswapv3" # Representing DEX
]
