from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from config import SUPPORTED_EXCHANGES

def main_reply_keyboard():
    keyboard = [
        [KeyboardButton(text="🏦 Биржи"), KeyboardButton(text="📈 Спред %")],
        [KeyboardButton(text="💰 Порог объема"), KeyboardButton(text="🔄 Статус")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def main_menu():
    keyboard = [
        [InlineKeyboardButton(text="🏦 Выбрать биржи", callback_data="settings_exchanges")],
        [InlineKeyboardButton(text="📊 Порог спреда", callback_data="set_spread"),
         InlineKeyboardButton(text="⚖️ Порог MEXC", callback_data="set_max_pos_size")],
        [InlineKeyboardButton(text="🔄 Статус уведомлений", callback_data="settings_status")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def exchanges_menu(user_exchanges: list):
    keyboard = []
    # Группируем биржи по 2 в ряд
    row = []
    for exchange in SUPPORTED_EXCHANGES:
        status = "✅ " if exchange in user_exchanges else "❌ "
        row.append(InlineKeyboardButton(text=f"{status}{exchange.upper()}", callback_data=f"toggle_{exchange}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def status_menu(is_active: bool):
    status_text = "🔔 Включены" if is_active else "🔕 Выключены"
    keyboard = [
        [InlineKeyboardButton(text=f"Текущий статус: {status_text}", callback_data="toggle_notify")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def back_button():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]])
