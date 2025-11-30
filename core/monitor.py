import asyncio
import logging
from core.exchange_manager import exchange_manager
from core.database import get_all_active_users
from config import SCAN_INTERVAL
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

logger = logging.getLogger(__name__)

async def calculate_spreads():
    tickers = await exchange_manager.fetch_all_tickers()
    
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
                
    return spreads

async def monitor_loop(bot_send_callback):
    await exchange_manager.load_markets()
    # Track notified spreads per user: {user_id: set((asset, buy_exchange, sell_exchange))}
    sent_notifications = {}
    
    while True:
        try:
            logger.info("Проверка спредов...")
            spreads = await calculate_spreads()
            users = await get_all_active_users()
            
            for user in users:
                user_id = user['user_id']
                if user_id not in sent_notifications:
                    sent_notifications[user_id] = set()
                
                user_exchanges = set(user['exchanges'])
                current_matching_keys = set()
                
                for spread in spreads:
                    e1, e2 = spread['exchanges']
                    
                    # Фильтр по биржам
                    if e1 not in user_exchanges or e2 not in user_exchanges:
                        continue
                        
                    # Фильтр по проценту спреда
                    if spread['spread_pct'] < user['min_spread']:
                        continue
                        
                    # Фильтр по минимальному порогу максимального размера позиции
                    m1 = spread['max_costs'].get(e1, 0)
                    m2 = spread['max_costs'].get(e2, 0)
                    
                    if user['max_position_size'] > 0:
                        if m1 < user['max_position_size'] or m2 < user['max_position_size']:
                            continue
                    
                    # Фильтр по минимальному порогу максимального размера позиции
                    # ТЕПЕРЬ: Применяется только если в спреде участвует MEXC
                    m1 = spread['max_costs'].get(e1, 0)
                    m2 = spread['max_costs'].get(e2, 0)
                    
                    if user['max_position_size'] > 0:
                        if 'mexc' in [e1, e2]:
                            if e1 == 'mexc' and m1 < user['max_position_size']:
                                continue
                            if e2 == 'mexc' and m2 < user['max_position_size']:
                                continue
                    
                    # Ключ для уникальной идентификации спреда
                    spread_key = (spread['asset'], e1, e2)
                    current_matching_keys.add(spread_key)
                    
                    # Если еще не уведомляли об ЭТОМ активно текущем спреде
                    if spread_key not in sent_notifications[user_id]:
                        # Получаем информацию о фандинге
                        f1 = await exchange_manager.fetch_funding_info(e1, spread['symbols'][0])
                        f2 = await exchange_manager.fetch_funding_info(e2, spread['symbols'][1])
                        
                        # Формируем обзор всех бирж с иконками
                        from core.exchange_manager import EXCHANGE_ICONS
                        overview_list = []
                        for eid, price in sorted(spread['all_prices'].items(), key=lambda x: x[1]):
                            icon = EXCHANGE_ICONS.get(eid, "🔸")
                            overview_list.append(f"{icon} {eid.upper()}: ${price:,.4f}")
                        overview = "\n".join(overview_list)
                        
                        msg = (
                            f"📈 <b><code>{spread['asset']}</code> | Спред: {spread['spread_pct']:.2f}%</b>\n"
                            f"🔹 <b>Long</b>  {e1.upper()}: <b>${spread['buy_price']:,.4f}</b>\n"
                            f"🔸 <b>Short</b> {e2.upper()}: <b>${spread['sell_price']:,.4f}</b>\n\n"
                        )
                        
                        if f1:
                            interval = f1.get('interval') or '8H'
                            msg += f"🌕 <b>Funding {e1.upper()}</b>: <code>{f1['rate']:.4f}%</code> | <b>{interval}</b>\n"
                        if f2:
                            interval = f2.get('interval') or '8H'
                            msg += f"🌘 <b>Funding {e2.upper()}</b>: <code>{f2['rate']:.4f}%</code> | <b>{interval}</b>\n"
                            
                        # Секция доп. инфо: теперь только MEXC, если он есть
                        extra_info = ""
                        if 'mexc' in [e1, e2]:
                            mexc_limit = m1 if e1 == 'mexc' else m2
                            extra_info = (
                                f"\n🔍 <b>ДОПОЛНИТЕЛЬНАЯ ИНФА:</b>\n"
                                f"⚖️ <b>Макс размер MEXC</b>: <code>${mexc_limit:,.0f}</code>\n"
                            )
                            
                        msg += (
                            f"{extra_info}\n"
                            f"📝 <b>ЦЕНЫ НА ВСЕХ БИРЖАХ:</b>\n{overview}\n\n"
                            f"💡 <i>Цель: >{user['min_spread']}% | Порог MEXC: >{user['max_position_size']} USDT</i>"
                        )
                        
                        # Кнопки со ссылками на контракты
                        markup = InlineKeyboardMarkup(inline_keyboard=[[
                            InlineKeyboardButton(text=f"↗️ {e1.upper()}", url=spread['urls'].get(e1, "#")),
                            InlineKeyboardButton(text=f"↗️ {e2.upper()}", url=spread['urls'].get(e2, "#"))
                        ]])
                        
                        await bot_send_callback(user_id, msg, reply_markup=markup)
                        sent_notifications[user_id].add(spread_key)
                
                # Рассчитываем те спреды, которые пропали (были в sent_notifications, но нет в current_matching_keys)
                gone_spreads = sent_notifications[user_id].difference(current_matching_keys)
                for spread_key in gone_spreads:
                    asset, b_ex, s_ex = spread_key
                    msg = (
                        f"🏁 <b>Спред закрыт!</b>\n\n"
                        f"🔹 <b>Актив</b>: {asset}\n"
                        f"🔌 {b_ex.upper()} ↔️ {s_ex.upper()}\n"
                        f"✅ <i>Спред больше не соответствует вашим критериям или пропал.</i>"
                    )
                    await bot_send_callback(user_id, msg)
                
                # Обновляем состояние уведомлений
                sent_notifications[user_id] = current_matching_keys
                    
            await asyncio.sleep(SCAN_INTERVAL)
        except Exception as e:
            logger.error(f"Ошибка в цикле мониторинга: {e}")
            await asyncio.sleep(SCAN_INTERVAL)
