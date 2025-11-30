import pytest
from core.monitor import calculate_spreads
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_calculate_spreads():
    mock_tickers = {
        'binance': {
            'BTC/USDT:USDT': {'base': 'BTC', 'last': 50000, 'symbol': 'BTC/USDT:USDT'},
            'ETH/USDT:USDT': {'base': 'ETH', 'last': 3000, 'symbol': 'ETH/USDT:USDT'}
        },
        'okx': {
            'BTC/USDT:USDT': {'base': 'BTC', 'last': 50500, 'symbol': 'BTC/USDT:USDT'},
            'ETH/USDT:USDT': {'base': 'ETH', 'last': 2950, 'symbol': 'ETH/USDT:USDT'}
        }
    }
    
    with patch('core.exchange_manager.exchange_manager.fetch_all_tickers', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_tickers
        
        spreads = await calculate_spreads()
        
        # We expect 2 spreads: BTC and ETH
        assert len(spreads) == 2
        
        # BTC spread: (50500 - 50000) / 50000 * 100 = 1%
        btc_spread = next(s for s in spreads if s['asset'] == 'BTC')
        assert btc_spread['spread_pct'] == 1.0
        assert btc_spread['exchanges'] == ('binance', 'okx')
        
        # ETH spread: (3000 - 2950) / 2950 * 100 = ~1.69%
        eth_spread = next(s for s in spreads if s['asset'] == 'ETH')
        assert eth_spread['spread_pct'] == pytest.approx(1.6949, abs=1e-3)
        assert eth_spread['exchanges'] == ('okx', 'binance')
