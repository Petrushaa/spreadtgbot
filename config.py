import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Admin IDs (list of integers)
ADMIN_IDS = [int(id) for id in os.getenv("ADMIN_IDS", "").split(",") if id]

# Scan frequency for spreads (in seconds)
SCAN_INTERVAL = int(os.getenv("SCAN_INTERVAL", "2"))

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

# Exchange Credentials
EXCHANGE_CONFIG = {
    "binance": {
        "apiKey": os.getenv("BINANCE_API_KEY"),
        "secret": os.getenv("BINANCE_API_SECRET"),
    },
    "okx": {
        "apiKey": os.getenv("OKX_API_KEY"),
        "secret": os.getenv("OKX_API_SECRET"),
        "password": os.getenv("OKX_API_PASSWORD"),
    },
    "bybit": {
        "apiKey": os.getenv("BYBIT_API_KEY"),
        "secret": os.getenv("BYBIT_API_SECRET"),
    },
    "bitget": {
        "apiKey": os.getenv("BITGET_API_KEY"),
        "secret": os.getenv("BITGET_API_SECRET"),
        "password": os.getenv("BITGET_API_PASSWORD"),
    },
    "bingx": {
        "apiKey": os.getenv("BINGX_API_KEY"),
        "secret": os.getenv("BINGX_API_SECRET"),
    },
    "mexc": {
        "apiKey": os.getenv("MEXC_API_KEY"),
        "secret": os.getenv("MEXC_API_SECRET"),
    },
    "gate": {
        "apiKey": os.getenv("GATE_API_KEY"),
        "secret": os.getenv("GATE_API_SECRET"),
    },
}
