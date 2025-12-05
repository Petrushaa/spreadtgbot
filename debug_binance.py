import ccxt.async_support as ccxt
import asyncio

async def inspect_binance():
    exchange = ccxt.binance({
        'enableRateLimit': True,
        'options': {'defaultType': 'swap'}
    })
    try:
        print("Loading markets...")
        await exchange.load_markets()
        
        # Check BTC/USDT related markets
        print("\nChecking BTC markets:")
        for symbol, market in exchange.markets.items():
            if 'BTC' in symbol and 'USDT' in symbol:
                # Print relevant fields to distinguish
                print(f"Symbol: {symbol}, Type: {market.get('type')}, Linear: {market.get('linear')}, Inverse: {market.get('inverse')}, Expiry: {market.get('expiry')}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        await exchange.close()

if __name__ == "__main__":
    asyncio.run(inspect_binance())
