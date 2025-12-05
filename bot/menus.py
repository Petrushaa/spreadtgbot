from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from config import SUPPORTED_EXCHANGES

def main_reply_keyboard(is_active: bool = False):
    keyboard = [
        [KeyboardButton(text="🏦 Биржи"), KeyboardButton(text="📈 Спред %")],
        [KeyboardButton(text="💰 Размер позиции"), KeyboardButton(text="📊 Объем")],
        [KeyboardButton(text="🔄 Вкл/Выкл")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def main_menu(is_active: bool = False):
    status_icon = "🔔" if is_active else "🔕"
    status_text = "Включены" if is_active else "Выключены"
    keyboard = [
        [InlineKeyboardButton(text="🏦 Выбрать биржи", callback_data="settings_exchanges")],
        [InlineKeyboardButton(text="📈 Спред %", callback_data="set_spread"),
         InlineKeyboardButton(text="⚖️ Размер позиции", callback_data="set_max_pos_size")],
        [InlineKeyboardButton(text="📊 Объем", callback_data="set_min_volume")],
        [InlineKeyboardButton(text=f"{status_icon} Уведомления: {status_text}", callback_data="settings_status")],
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

def back_button():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]])
