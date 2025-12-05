import ccxt.async_support as ccxt
import asyncio
import logging
from config import SUPPORTED_EXCHANGES, EXCHANGE_CONFIG

logger = logging.getLogger(__name__)

# URL mapping patterns for futures contracts
URL_PATTERNS = {
    'binance': 'https://www.binance.com/en/futures/{base}USDT',
    'okx': 'https://www.okx.com/trade-swap/{base}-usdt-sw',
    'bybit': 'https://www.bybit.com/trading/futures/usdt/{base}USDT',
    'bitget': 'https://www.bitget.com/mix/usdt/{base}USDT_UMCBL',
    'bingx': 'https://bingx.com/ru-ru/perpetual/{base}-USDT',
    'mexc': 'https://futures.mexc.com/exchange/{base}_USDT',
    'gate': 'https://www.gate.io/futures/usdt/{base}_USDT'
}

EXCHANGE_ICONS = {
    'binance': '🟡',
    'okx': '⬛',
    'bybit': '⚫',
    'bitget': '🔵',
    'bingx': '🟣',
    'mexc': '⚪',
    'gate': '🔴',
}

class ExchangeManager:
    def __init__(self):
        self.exchanges = {}
        for exchange_id in SUPPORTED_EXCHANGES:
            if exchange_id == "uniswapv3":
                # Uniswap V3 on CCXT is complex, often requires provider
                # Using a dummy or specialized fetcher for common DEX pairs
                continue
            
            try:
                exchange_class = getattr(ccxt, exchange_id)
                
                # Get credentials
                config = EXCHANGE_CONFIG.get(exchange_id, {})
                # Filter out None values
                config = {k: v for k, v in config.items() if v}
                
                init_config = {
                    'enableRateLimit': True,
                    'options': {'defaultType': 'swap'}, # Focus on futures/swaps
                    **config
                }
                
                self.exchanges[exchange_id] = exchange_class(init_config)
                
                if config:
                    logger.info(f"Initialized {exchange_id} with API key.")
                else:
                    logger.warning(f"Initialized {exchange_id} without credentials (public only).")
            except Exception as e:
                logger.error(f"Failed to initialize exchange {exchange_id}: {e}")

    async def load_markets(self):
        tasks = [exchange.load_markets() for exchange in self.exchanges.values()]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def fetch_all_tickers(self, exchange_ids: list = None):
        if not exchange_ids:
            exchange_ids = list(self.exchanges.keys())
        
        tasks = {}
        for eid in exchange_ids:
            if eid in self.exchanges:
                tasks[eid] = self.exchanges[eid].fetch_tickers()
        
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        
        all_tickers = {}
        successful_eids = set()
        for eid, result in zip(tasks.keys(), results):
            if isinstance(result, Exception):
                logger.error(f"Error fetching tickers from {eid}: {result}")
                continue
            
            successful_eids.add(eid)
            # Filter for USDT-M Perpetuals or common pairs
            filtered = {}
            for symbol, ticker in result.items():
                # Get market safely
                market = self.exchanges[eid].markets.get(symbol)
                if not market:
                    continue
                
                # Strict filter for USDT-M Perpetuals
                # Must be active, linear (USDT-margined), and type must be 'swap' (perpetual)
                is_active = market.get('active')
                is_linear = market.get('linear')
                is_swap = market.get('swap') or (market.get('type') == 'swap')
                
                # Check quote/settle for USDT
                is_usdt = (market.get('settle') == 'USDT') or (market.get('quote') == 'USDT')
                
                if is_active and is_linear and is_swap and is_usdt:
                    # Extract max position size (cost in USDT)
                    limits = market.get('limits', {})
                    max_cost = limits.get('cost', {}).get('max')
                    if max_cost is None:
                        max_amount = limits.get('amount', {}).get('max')
                        contract_size = market.get('contractSize', 1.0)
                        if max_amount is not None:
                            max_cost = max_amount * contract_size * (ticker.get('last') or 0)
                    
                    filtered[symbol] = {
                        'symbol': symbol,
                        'last': ticker.get('last'),
                        'bid': ticker.get('bid'),
                        'ask': ticker.get('ask'),
                        'base': market.get('base'),
                        'quote': market.get('quote'),
                        'max_cost': max_cost or 0.0,
                        'contract_size': market.get('contractSize', 1.0),
                        'volume': ticker.get('quoteVolume') or 0.0,
                        'url': URL_PATTERNS.get(eid, "").format(base=market.get('base')) if eid in URL_PATTERNS else ""
                    }
            all_tickers[eid] = filtered
            
        return all_tickers, successful_eids

    async def fetch_funding_info(self, exchange_id: str, symbol: str):
        if exchange_id not in self.exchanges:
            return None
        
        try:
            exchange = self.exchanges[exchange_id]
            # fetchFundingRate is the standard unified method in CCXT
            funding = await exchange.fetch_funding_rate(symbol)
            return {
                'rate': (funding.get('fundingRate') or 0) * 100, # In %
                'next_time': funding.get('nextFundingTime'), # timestamp
                'interval': funding.get('info', {}).get('fundingInterval') or funding.get('info', {}).get('next_funding_interval') # info varies
            }
        except Exception as e:
            logger.debug(f"Could not fetch funding rate for {symbol} on {exchange_id}: {e}")
            return None

    async def fetch_liquidity(self, exchange_id: str, symbol: str, slippage_pct: float = 0.2):
        """Estimate volume available within slippage_pct from mid-price"""
        if exchange_id not in self.exchanges:
            return 0
        
        try:
            exchange = self.exchanges[exchange_id]
            # Fetch a small depth
            ob = await exchange.fetch_order_book(symbol, limit=20)
            contract_size = exchange.markets[symbol].get('contractSize', 1.0)
            
            # Sum asks (for buy)
            asks = ob.get('asks', [])
            total_ask_cost = 0
            if asks:
                best_ask = asks[0][0]
                limit_price = best_ask * (1 + slippage_pct / 100)
                for price, amount in asks:
                    if price > limit_price: break
                    total_ask_cost += price * amount * contract_size
            
            # Sum bids (for sell)
            bids = ob.get('bids', [])
            total_bid_cost = 0
            if bids:
                best_bid = bids[0][0]
                limit_price = best_bid * (1 - slippage_pct / 100)
                for price, amount in bids:
                    if price < limit_price: break
                    total_bid_cost += price * amount * contract_size
                    
            return min(total_ask_cost, total_bid_cost) if total_ask_cost and total_bid_cost else (total_ask_cost or total_bid_cost)
        except Exception as e:
            logger.debug(f"Error fetching liquidity for {symbol} on {exchange_id}: {e}")
            return 0

    async def close(self):
        for exchange in self.exchanges.values():
            await exchange.close()

# Singleton instance
exchange_manager = ExchangeManager()
