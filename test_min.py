import asyncio
import ccxt.async_support as ccxt
async def run():
    ex = ccxt.mexc()
    await ex.load_markets()
    m = ex.market("FLOW/USDT:USDT")
    print(f"CS: {m.get('contractSize')}")
    print(f"Lim: {m['limits']['amount']['max']}")
    await ex.close()
asyncio.run(run())
