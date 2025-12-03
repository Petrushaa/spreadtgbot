import asyncio
import logging
from core.exchange_manager import exchange_manager

async def test_max_size():
    await exchange_manager.load_markets()
    tickers = await exchange_manager.fetch_all_tickers()
    
    mexc_tickers = tickers.get('mexc', {})
    flow_ticker = mexc_tickers.get('FLOW/USDT:USDT')
    
    if flow_ticker:
        print("\n--- Current Bot Output for FLOW on MEXC ---")
        print(f"Symbol: {flow_ticker['symbol']}")
        print(f"Last Price: {flow_ticker['last']}")
        print(f"Max Cost (Bot's view): {flow_ticker['max_cost']}")
        
        # Verify component parts
        m = exchange_manager.exchanges['mexc'].market(flow_ticker['symbol'])
        max_amount = m['limits']['amount']['max']
        contract_size = m.get('contractSize', 1.0)
        manual_calc = max_amount * contract_size * flow_ticker['last']
        
        print(f"Max Amount (Contracts): {max_amount}")
        print(f"Contract Size: {contract_size}")
        print(f"Manual Calc (amount * size * last): {manual_calc}")
    else:
        print("FLOW ticker not found in Mexc filtered list.")
        # Print first 5 to see what symbols are there
        print(f"Available symbols (first 5): {list(mexc_tickers.keys())[:5]}")

if __name__ == "__main__":
    asyncio.run(test_max_size())
