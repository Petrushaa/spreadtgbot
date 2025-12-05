import asyncio
import logging
from core.exchange_manager import exchange_manager
from core.database import get_all_active_users, get_user_settings
from config import SCAN_INTERVAL
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.base import StorageKey
from core.exchange_manager import EXCHANGE_ICONS

logger = logging.getLogger(__name__)

async def calculate_spreads():
    tickers, active_exchanges = await exchange_manager.fetch_all_tickers()
    
    # asset_map: { base_asset: { exchange_id: ticker_info } }
    asset_map = {}
    for eid, exchange_tickers in tickers.items():
        for symbol, info in exchange_tickers.items():
            base = info['base']
            if base not in asset_map:
                asset_map[base] = {}
            asset_map[base][eid] = info
            
    spreads = []
    for base, exchanges_info in asset_map.items():
        exchange_ids = list(exchanges_info.keys())
        if len(exchange_ids) < 2:
            continue
            
        for i in range(len(exchange_ids)):
            for j in range(i + 1, len(exchange_ids)):
                e1 = exchange_ids[i]
                e2 = exchange_ids[j]
                
                p1 = exchanges_info[e1]['last']
                p2 = exchanges_info[e2]['last']
                
                if not p1 or not p2:
                    continue
                    
                price_min = min(p1, p2)
                price_max = max(p1, p2)
                spread_pct = (price_max - price_min) / price_min * 100
                
                buy_exchange = e1 if p1 < p2 else e2
                sell_exchange = e2 if p1 < p2 else e1
                
                spreads.append({
                    'asset': base,
                    'exchanges': (buy_exchange, sell_exchange),
                    'buy_price': min(p1, p2),
                    'sell_price': max(p1, p2),
                    'spread_pct': spread_pct,
                    'symbols': (exchanges_info[e1]['symbol'], exchanges_info[e2]['symbol']),
                    'max_costs': {
                        e1: exchanges_info[e1]['max_cost'],
                        e2: exchanges_info[e2]['max_cost']
                    },
                    'all_prices': {eid: info['last'] for eid, info in exchanges_info.items()},
                    'urls': {
                        e1: exchanges_info[e1]['url'],
                        e2: exchanges_info[e2]['url']
                    }
                })
                
    return spreads, active_exchanges, asset_map

async def monitor_loop(bot_send_callback, dp, bot):
    await exchange_manager.load_markets()
    # Track notified spreads per user: {user_id: {asset: {'pair': (e1, e2)}}}
    sent_notifications = {}
    
    while True:
        loop_start = asyncio.get_event_loop().time()
        try:
            logger.info("Проверка спредов...")
            spreads, active_exchanges, asset_map = await calculate_spreads()
            users = await get_all_active_users()
            
            # Ensure bot.id is available for StorageKey
            if bot.id is None:
                bot_user = await bot.get_me()
                bot.id = bot_user.id

            for user in users:
                user_id = user['user_id']
                if user_id not in sent_notifications:
                    sent_notifications[user_id] = {}
                
                # ПАУЗА: Если пользователь в процессе ввода настроек (FSM state), пропускаем его
                state_key = StorageKey(bot_id=bot.id, chat_id=user_id, user_id=user_id)
                user_state = await dp.storage.get_state(state_key)
                # logger.info(f"Checking state for user {user_id}: bot_id={bot.id}, state={user_state}")
                if user_state is not None:
                    logger.info(f"User {user_id} is in state {user_state}. Skipping notifications.")
                    continue

                user_exchanges = set(user['exchanges'])
                HYSTERESIS_BUFFER = 0.5  
                
                # 1. Группируем лучшие спреды по активу для текущего пользователя
                best_spreads_per_asset = {}
                for spread in spreads:
                    e1, e2 = spread['exchanges']
                    if e1 not in user_exchanges or e2 not in user_exchanges:
                        continue
                        
                    asset = spread['asset']
                    # Фильтр по объему (только для MEXC)
                    if user['max_position_size'] > 0 and 'mexc' in [e1, e2]:
                        m1 = spread['max_costs'].get(e1, 0)
                        m2 = spread['max_costs'].get(e2, 0)
                        if (e1 == 'mexc' and m1 < user['max_position_size']) or \
                           (e2 == 'mexc' and m2 < user['max_position_size']):
                            continue
                                
                         # Фильтр по суточному объему (в млн $)
                    min_vol_usdt = user.get('min_daily_volume', 0.0) * 1_000_000
                    if min_vol_usdt > 0:
                        v1 = asset_map[asset][e1].get('volume', 0)
                        v2 = asset_map[asset][e2].get('volume', 0)
                        if v1 < min_vol_usdt or v2 < min_vol_usdt:
                            continue
                                
                    if asset not in best_spreads_per_asset or spread['spread_pct'] > best_spreads_per_asset[asset]['spread_pct']:
                        best_spreads_per_asset[asset] = spread
                
                # 2. Обрабатываем текущие спреды и новые уведомления
                for asset, spread in best_spreads_per_asset.items():
                    e1, e2 = spread['exchanges']
                    
                    # ПРОВЕРКА КИЛЛ-СВИТЧА: проверяем статус и FSM прямо перед возможной отправкой
                    updated_settings = await get_user_settings(user_id)
                    if not updated_settings or not updated_settings['is_active']:
                        # Пользователь выключил бота в процессе рассылки пачки
                        break
                    
                    state_key = StorageKey(bot_id=bot.id, chat_id=user_id, user_id=user_id)
                    user_state = await dp.storage.get_state(state_key)
                    if user_state is not None:
                        # Пользователь вошел в настройки в процессе рассылки
                        break

                    state = sent_notifications[user_id].get(asset)
                    is_notified = state is not None
                    
                    # Порог с учетом гистерезиса
                    threshold = user['min_spread'] - (HYSTERESIS_BUFFER if is_notified else 0)
                    
                    if spread['spread_pct'] >= threshold:
                        if not is_notified:
                            # Новое уведомление
                            f1 = await exchange_manager.fetch_funding_info(e1, spread['symbols'][0])
                            f2 = await exchange_manager.fetch_funding_info(e2, spread['symbols'][1])
                            
                            overview = "\n".join([
                                f"{EXCHANGE_ICONS.get(eid, '🔸')} {eid.upper()}: ${price:,.4f}" 
                                for eid, price in sorted(spread['all_prices'].items(), key=lambda x: x[1])
                            ])
                            
                            msg = (
                                f"📈 <b><code>{asset}</code> | Спред: {spread['spread_pct']:.2f}%</b>\n"
                                f"🔹 <b>Long</b>  {e1.upper()}: <b>${spread['buy_price']:,.4f}</b>\n"
                                f"🔸 <b>Short</b> {e2.upper()}: <b>${spread['sell_price']:,.4f}</b>\n\n"
                            )
                            if f1: msg += f"🌕 <b>Funding {e1.upper()}</b>: <code>{f1['rate']:.4f}%</code> | <b>{f1.get('interval') or '8H'}</b>\n"
                            if f2: msg += f"🌘 <b>Funding {e2.upper()}</b>: <code>{f2['rate']:.4f}%</code> | <b>{f2.get('interval') or '8H'}</b>\n"
                            
                            if 'mexc' in [e1, e2]:
                                m1 = spread['max_costs'].get(e1, 0)
                                m2 = spread['max_costs'].get(e2, 0)
                                mexc_limit = m1 if e1 == 'mexc' else m2
                                rounded_mexc = round(mexc_limit / 1000) * 1000 if mexc_limit > 1000 else mexc_limit
                                msg += f"\n🔍 <b>ДОПОЛНИТЕЛЬНАЯ ИНФА:</b>\n⚖️ <b>Макс размер MEXC</b>: <code>${rounded_mexc:,.0f}</code>\n"
                                
                            msg += (
                                f"\n📝 <b>ЦЕНЫ НА ВСЕХ БИРЖАХ:</b>\n{overview}\n\n"
                                f"💡 <i>Цель: >{user['min_spread']}% | Порог MEXC: >{user['max_position_size']} USDT | Порог объема: >{user.get('min_daily_volume', 0)}M$</i>"
                            )
                            
                            markup = InlineKeyboardMarkup(inline_keyboard=[[
                                InlineKeyboardButton(text=f"↗️ {e1.upper()}", url=spread['urls'].get(e1, "#")),
                                InlineKeyboardButton(text=f"↗️ {e2.upper()}", url=spread['urls'].get(e2, "#"))
                            ]])
                            
                            await bot_send_callback(user_id, msg, reply_markup=markup)
                        
                        # Сохраняем/обновляем состояние: записываем текущую пару
                        sent_notifications[user_id][asset] = {'pair': (e1, e2)}
                
                # 3. Проверка на закрытие уже уведомленных активов
                notified_assets = list(sent_notifications[user_id].keys())
                for asset in notified_assets:
                    state = sent_notifications[user_id][asset]
                    spread = best_spreads_per_asset.get(asset)
                    threshold = user['min_spread'] - HYSTERESIS_BUFFER
                    
                    e1, e2 = state['pair']
                    
                    # Если спреда в списке бест-спредов нет ИЛИ он ниже порога
                    if not spread or spread['spread_pct'] < threshold:
                        # Проверяем причину отсутствия спреда
                        
                        # 1. Если любая из бирж ВООБЩЕ не ответила (exchange failure) -> ТИХО ЖДЕМ
                        if e1 not in active_exchanges or e2 not in active_exchanges:
                            logger.info(f"⏳ [{asset}] Ожидание: Биржа {e1 if e1 not in active_exchanges else e2} не ответила.")
                            continue
                            
                        # 2. Если обе биржи ответили, но для этой монеты конкретный ТИКЕР пропал (глюк API) -> ТИХО ЖДЕМ
                        ticker1 = asset_map.get(asset, {}).get(e1)
                        ticker2 = asset_map.get(asset, {}).get(e2)
                        
                        if not ticker1 or not ticker2:
                            missed = e1 if not ticker1 else e2
                            logger.info(f"⏳ [{asset}] Ожидание: {missed} не прислал тикер в ответе.")
                            continue
                        
                        # 3. Если ОБА тикера есть, значит серверы работают и цена реально изменилась
                        # Спред закрылся (или упал ниже порога) -> ЗАКРЫВАЕМ МГНОВЕННО
                        p1 = ticker1['last']
                        p2 = ticker2['last']
                        current_spread = abs(p1 - p2) / min(p1, p2) * 100
                        
                        logger.info(f"🏁 [{asset}] Закрытие: {e1}(${p1}) vs {e2}(${p2}). Спред: {current_spread:.2f}% (Порог: {threshold:.2f}%)")
                        msg = (
                            f"🏁 <b>Спред закрыт!</b>\n\n"
                            f"🔹 <b>Актив</b>: {asset}\n"
                            f"✅ <i>Спред пропал или упал ниже порога.</i>"
                        )
                        await bot_send_callback(user_id, msg)
                        del sent_notifications[user_id][asset]
                    else:
                        # Спред на месте и в норме - обнуляем состояние
                        state['pair'] = spread['exchanges'] # Обновляем пару на случай, если лучшая пара сменилась
                    
            loop_duration = asyncio.get_event_loop().time() - loop_start
            logger.info(f"Цикл завершен за {loop_duration:.2f} сек. Спим {SCAN_INTERVAL} сек.")
            await asyncio.sleep(SCAN_INTERVAL)
        except Exception as e:
            logger.error(f"Ошибка в цикле мониторинга: {e}")
            await asyncio.sleep(SCAN_INTERVAL)
