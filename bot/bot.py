from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import BOT_TOKEN, SUPPORTED_EXCHANGES
from core.database import get_user_settings, save_user_settings
from bot.menus import main_menu, exchanges_menu, status_menu, back_button, main_reply_keyboard
import logging

logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class Form(StatesGroup):
    waiting_for_spread = State()
    waiting_for_pos_size = State()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    settings = await get_user_settings(user_id)
    if not settings:
        # Initial registration: inactive until configured
        await save_user_settings(user_id, ["binance", "okx"], 0.1, 1000.0, is_active=False)
    
    await message.answer(
        "Привет! Это бот для мониторинга спредов.\n\n"
        "Чтобы начать получать уведомления, настройте биржи и порог спреда, "
        "а затем включите уведомления в меню 'Статус'.", 
        reply_markup=main_reply_keyboard()
    )

@dp.message(F.text == "🏦 Биржи")
async def btn_exchanges(message: types.Message):
    settings = await get_user_settings(message.from_user.id)
    user_exchanges = settings['exchanges'] if settings else []
    await message.answer("Выберите биржи для мониторинга (минимум 2):", reply_markup=exchanges_menu(user_exchanges))

@dp.message(F.text == "📈 Спред %")
async def btn_spread(message: types.Message, state: FSMContext):
    await message.answer("Введите минимальный процент спреда (например, 0.5):", reply_markup=back_button())
    await state.set_state(Form.waiting_for_spread)

@dp.message(F.text == "💰 Порог объема")
async def btn_pos_size(message: types.Message, state: FSMContext):
    await message.answer(
        "Введите минимальный порог для максимального объема позиции (в USDT).\n\n"
        "⚠️ <b>Внимание:</b> Этот фильтр применяется <b>только если в спреде участвует биржа MEXC</b>, "
        "так как на ней часто бывают заниженные лимиты. Для остальных бирж фильтр игнорируется.", 
        reply_markup=back_button()
    )
    await state.set_state(Form.waiting_for_pos_size)

@dp.message(F.text == "🔄 Статус")
async def btn_status(message: types.Message):
    settings = await get_user_settings(message.from_user.id)
    await message.answer("Статус уведомлений:", reply_markup=status_menu(settings['is_active']))

@dp.callback_query(F.data == "back_main")
async def back_main(callback: types.CallbackQuery):
    await callback.message.edit_text("Вы можете изменить настройки кнопками ниже или через команды.", reply_markup=None)
    await callback.answer()

@dp.callback_query(F.data == "settings_exchanges")
async def settings_exchanges(callback: types.CallbackQuery):
    settings = await get_user_settings(callback.from_user.id)
    user_exchanges = settings['exchanges'] if settings else []
    await callback.message.edit_text("Выберите биржи для мониторинга (минимум 2):", reply_markup=exchanges_menu(user_exchanges))
    await callback.answer()

@dp.callback_query(F.data.startswith("toggle_"))
async def toggle_exchange(callback: types.CallbackQuery):
    if callback.data == "toggle_notify":
        settings = await get_user_settings(callback.from_user.id)
        new_active = not settings['is_active']
        await save_user_settings(callback.from_user.id, **{**settings, 'is_active': new_active})
        await callback.message.edit_text("Статус уведомлений:", reply_markup=status_menu(new_active))
        return

    exchange = callback.data.replace("toggle_", "")
    if exchange not in SUPPORTED_EXCHANGES: return

    settings = await get_user_settings(callback.from_user.id)
    user_exchanges = settings['exchanges']
    
    if exchange in user_exchanges:
        user_exchanges.remove(exchange)
    else:
        user_exchanges.append(exchange)
        
    await save_user_settings(callback.from_user.id, **{**settings, 'exchanges': user_exchanges})
    await callback.message.edit_reply_markup(reply_markup=exchanges_menu(user_exchanges))
    await callback.answer()

@dp.callback_query(F.data == "settings_spread")
async def settings_spread(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Введите минимальный процент спреда (например, 0.5):", reply_markup=back_button())
    await state.set_state(Form.waiting_for_spread)
    await callback.answer()

@dp.message(Form.waiting_for_spread)
async def process_spread(message: types.Message, state: FSMContext):
    try:
        val = float(message.text.replace(',', '.'))
        settings = await get_user_settings(message.from_user.id)
        await save_user_settings(message.from_user.id, **{**settings, 'min_spread': val})
        await message.answer(f"✅ Минимальный спред установлен на {val}%", reply_markup=main_reply_keyboard())
        await state.clear()
    except ValueError:
        await message.answer("Пожалуйста, введите корректное число.")

@dp.callback_query(F.data == "settings_pos_size")
async def settings_pos_size(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите минимальный порог для максимального объема позиции (в USDT):\n\n"
        "Пример: если вы введете 500, бот покажет только те пары, где лимит биржи >= $500.", 
        reply_markup=back_button()
    )
    await state.set_state(Form.waiting_for_pos_size)
    await callback.answer()

@dp.message(Form.waiting_for_pos_size)
async def process_pos_size(message: types.Message, state: FSMContext):
    try:
        val = float(message.text.replace(',', '.'))
        settings = await get_user_settings(message.from_user.id)
        await save_user_settings(message.from_user.id, **{**settings, 'max_position_size': val})
        await message.answer(f"✅ Порог макс. объема установлен на {val} USDT", reply_markup=main_reply_keyboard())
        await state.clear()
    except ValueError:
        await message.answer("Пожалуйста, введите корректное число.")

@dp.callback_query(F.data == "settings_status")
async def settings_status(callback: types.CallbackQuery):
    settings = await get_user_settings(callback.from_user.id)
    await callback.message.edit_text("Статус уведомлений:", reply_markup=status_menu(settings['is_active']))
    await callback.answer()

async def send_notification(user_id: int, text: str, reply_markup=None):
    try:
        await bot.send_message(user_id, text, parse_mode="HTML", reply_markup=reply_markup)
    except Exception as e:
        logger.error(f"Failed to send message to {user_id}: {e}")
