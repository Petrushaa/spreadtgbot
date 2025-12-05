from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import BOT_TOKEN, SUPPORTED_EXCHANGES
from core.database import get_user_settings, save_user_settings
from bot.menus import main_menu, exchanges_menu, back_button, main_reply_keyboard
import logging

logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class Form(StatesGroup):
    waiting_for_spread = State()
    waiting_for_pos_size = State()
    waiting_for_volume = State()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    settings = await get_user_settings(user_id)
    if not settings:
        # Initial registration: inactive until configured
        await save_user_settings(user_id, ["binance", "okx"], 0.1, 1000.0, is_active=False, min_daily_volume=0.0)
    
    await message.answer(
        "Привет! Это бот для мониторинга спредов.\n\n"
        "Чтобы начать получать уведомления, настройте биржи и порог спреда, "
        "а затем включите уведомления в меню 'Статус'.", 
        reply_markup=main_reply_keyboard(settings['is_active'] if settings else False)
    )
    await message.answer("Вы также можете использовать кнопки снизу:", reply_markup=main_menu(settings['is_active'] if settings else False))

@dp.message(F.text == "🏦 Биржи")
async def btn_exchanges(message: types.Message):
    settings = await get_user_settings(message.from_user.id)
    user_exchanges = settings['exchanges'] if settings else []
    await message.answer("Выберите биржи для мониторинга (минимум 2):", reply_markup=exchanges_menu(user_exchanges))

@dp.message(F.text == "📈 Спред %")
async def btn_spread(message: types.Message, state: FSMContext):
    await message.answer("Введите минимальный процент спреда (например, 0.5):", reply_markup=back_button())
    await state.set_state(Form.waiting_for_spread)

@dp.message(F.text == "💰 Размер позиции")
async def btn_pos_size(message: types.Message, state: FSMContext):
    await message.answer(
        "Введите минимальный порог для максимального размера позиции (в USDT).\n\n"
        "⚠️ <b>Внимание:</b> Этот фильтр применяется <b>только если в спреде участвует биржа MEXC</b>, "
        "так как на ней часто бывают заниженные лимиты. Для остальных бирж фильтр игнорируется.", 
        reply_markup=back_button(),
        parse_mode="HTML"
    )
    await state.set_state(Form.waiting_for_pos_size)

@dp.message(F.text == "📊 Объем")
async def btn_volume(message: types.Message, state: FSMContext):
    await message.answer(
        "Введите минимальный суточный объем торгов (24h Volume) в <b>млн $</b>.\n\n"
        "Пример: если ввести 5, бот будет присылать только те монеты, у которых объем на обеих биржах > $5,000,000.", 
        reply_markup=back_button(),
        parse_mode="HTML"
    )
    await state.set_state(Form.waiting_for_volume)

@dp.message(F.text == "🔄 Вкл/Выкл")
async def btn_toggle_status(message: types.Message):
    settings = await get_user_settings(message.from_user.id)
    if not settings: return
    new_active = not settings['is_active']
    await save_user_settings(message.from_user.id, **{**settings, 'is_active': new_active})
    status_text = "ВКЛЮЧЕНЫ" if new_active else "ВЫКЛЮЧЕНЫ"
    await message.answer(f"Уведомления {status_text}", reply_markup=main_reply_keyboard(new_active))
    await message.answer("Главное меню:", reply_markup=main_menu(new_active))

@dp.callback_query(F.data == "back_main")
async def back_main(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    settings = await get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "Вы можете изменить настройки кнопками ниже или через команды.", 
        reply_markup=main_menu(settings['is_active'] if settings else False)
    )
    await callback.answer()

@dp.callback_query(F.data == "settings_exchanges")
async def settings_exchanges(callback: types.CallbackQuery):
    settings = await get_user_settings(callback.from_user.id)
    user_exchanges = settings['exchanges'] if settings else []
    await callback.message.edit_text("Выберите биржи для мониторинга (минимум 2):", reply_markup=exchanges_menu(user_exchanges))
    await callback.answer()

@dp.callback_query(F.data.startswith("toggle_"))
async def toggle_exchange(callback: types.CallbackQuery):
    exchange = callback.data.replace("toggle_", "")
    if exchange not in SUPPORTED_EXCHANGES: return
    if exchange == "uniswapv3":
        await callback.answer("⏳ DEX (Uniswap) скоро будет доступен!", show_alert=True)
        return
    settings = await get_user_settings(callback.from_user.id)
    user_exchanges = settings['exchanges']
    if exchange in user_exchanges: user_exchanges.remove(exchange)
    else: user_exchanges.append(exchange)
    await save_user_settings(callback.from_user.id, **{**settings, 'exchanges': user_exchanges})
    await callback.message.edit_reply_markup(reply_markup=exchanges_menu(user_exchanges))
    await callback.answer()

@dp.callback_query(F.data == "set_spread")
async def set_spread(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Введите минимальный процент спреда (например, 0.5):", reply_markup=back_button())
    await state.set_state(Form.waiting_for_spread)
    await callback.answer()

@dp.callback_query(F.data == "set_max_pos_size")
async def set_max_pos_size(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите минимальный порог для максимального размера позиции (в USDT).\n\n"
        "⚠️ <b>Внимание:</b> Этот фильтр применяется <b>только если в спреде участвует биржа MEXC</b>, "
        "так как на ней часто бывают заниженные лимиты. Для остальных бирж фильтр игнорируется.", 
        reply_markup=back_button(),
        parse_mode="HTML"
    )
    await state.set_state(Form.waiting_for_pos_size)
    await callback.answer()

@dp.callback_query(F.data == "set_min_volume")
async def set_min_volume(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите минимальный суточный объем торгов (24h Volume) в <b>млн $</b>.\n\n"
        "Пример: если ввести 5, бот будет присылать только те монеты, у которых объем на обеих биржах > $5,000,000.", 
        reply_markup=back_button(),
        parse_mode="HTML"
    )
    await state.set_state(Form.waiting_for_volume)
    await callback.answer()

@dp.callback_query(F.data == "settings_status")
async def settings_status(callback: types.CallbackQuery):
    settings = await get_user_settings(callback.from_user.id)
    new_active = not settings['is_active']
    await save_user_settings(callback.from_user.id, **{**settings, 'is_active': new_active})
    await callback.message.edit_reply_markup(reply_markup=main_menu(new_active))
    await callback.message.answer(f"Статус уведомлений: {'ВКЛ' if new_active else 'ВЫКЛ'}", reply_markup=main_reply_keyboard(new_active))
    await callback.answer()

@dp.message(Form.waiting_for_spread)
async def process_spread(message: types.Message, state: FSMContext):
    try:
        val = float(message.text.replace(',', '.'))
        settings = await get_user_settings(message.from_user.id)
        is_active = settings['is_active'] if settings else False
        await save_user_settings(message.from_user.id, **{**settings, 'min_spread': val})
        await message.answer(f"✅ Минимальный спред установлен на {val}%", reply_markup=main_reply_keyboard(is_active))
        await state.clear()
    except ValueError:
        await message.answer("Пожалуйста, введите корректное число.")

@dp.message(Form.waiting_for_pos_size)
async def process_pos_size(message: types.Message, state: FSMContext):
    try:
        val = float(message.text.replace(',', '.'))
        settings = await get_user_settings(message.from_user.id)
        is_active = settings['is_active'] if settings else False
        await save_user_settings(message.from_user.id, **{**settings, 'max_position_size': val})
        await message.answer(f"✅ Размер позиции установлен на {val} USDT", reply_markup=main_reply_keyboard(is_active))
        await state.clear()
    except ValueError:
        await message.answer("Пожалуйста, введите корректное число.")

@dp.message(Form.waiting_for_volume)
async def process_volume(message: types.Message, state: FSMContext):
    try:
        val = float(message.text.replace(',', '.'))
        settings = await get_user_settings(message.from_user.id)
        is_active = settings['is_active'] if settings else False
        await save_user_settings(message.from_user.id, **{**settings, 'min_daily_volume': val})
        await message.answer(f"✅ Порог объема установлен на {val} млн $", reply_markup=main_reply_keyboard(is_active))
        await state.clear()
    except ValueError:
        await message.answer("Пожалуйста, введите корректное число.")

async def send_notification(user_id: int, text: str, reply_markup=None):
    try:
        await bot.send_message(user_id, text, parse_mode="HTML", reply_markup=reply_markup)
    except Exception as e:
        if "Forbidden: bot was blocked by the user" in str(e):
            logger.info(f"User {user_id} blocked the bot. Deactivating.")
            settings = await get_user_settings(user_id)
            if settings:
                await save_user_settings(user_id, **{**settings, 'is_active': False})
        else:
            logger.error(f"Failed to send message to {user_id}: {e}")
