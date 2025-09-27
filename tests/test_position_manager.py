import pytest
from decimal import Decimal
from src.position_manager import PositionManager

@pytest.fixture
def position_manager():
    risk_config = {
        'max_open_positions': 3,
        'stop_loss_percentage': 0.02,
        'take_profit_percentage': 0.05,
        'max_position_value': 10000,
        'max_daily_loss': 500
    }
    return PositionManager(risk_config)

def test_add_position(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 0.1,
        'entry_price': 50000
    }
    
    result = position_manager.add_position('pos1', position_data)
    assert result == True
    assert len(position_manager.positions) == 1
    assert 'pos1' in position_manager.positions

def test_max_positions_limit(position_manager):
    for i in range(3):
        position_data = {
            'symbol': f'COIN{i}USDT',
            'side': 'long',
            'amount': 1,
            'entry_price': 100
        }
        position_manager.add_position(f'pos{i}', position_data)
    
    # Try to add 4th position
    position_data = {
        'symbol': 'COIN4USDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 100
    }
    result = position_manager.add_position('pos4', position_data)
    assert result == False
    assert len(position_manager.positions) == 3

def test_stop_loss_calculation(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 1000
    }
    
    position_manager.add_position('pos1', position_data)
    position = position_manager.positions['pos1']
    
    # For long position, stop loss should be 2% below entry
    expected_stop_loss = Decimal('980')
    assert position['stop_loss'] == expected_stop_loss

def test_take_profit_calculation(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 1000
    }
    
    position_manager.add_position('pos1', position_data)
    position = position_manager.positions['pos1']
    
    # For long position, take profit should be 5% above entry
    expected_take_profit = Decimal('1050')
    assert position['take_profit'] == expected_take_profit

def test_update_position_pnl(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 1000
    }
    
    position_manager.add_position('pos1', position_data)
    
    # Update with price above entry
    result = position_manager.update_position('pos1', Decimal('1020'))
    
    assert result['unrealized_pnl'] == 20.0
    assert result['action'] is None

def test_stop_loss_trigger(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 1000
    }
    
    position_manager.add_position('pos1', position_data)
    
    # Update with price below stop loss
    result = position_manager.update_position('pos1', Decimal('970'))
    
    assert result['action'] == 'stop_loss'

def test_close_position(position_manager):
    position_data = {
        'symbol': 'BTCUSDT',
        'side': 'long',
        'amount': 1,
        'entry_price': 1000
    }
    
    position_manager.add_position('pos1', position_data)
    
    # Close with profit
    result = position_manager.close_position('pos1', Decimal('1050'), 'manual')
    
    assert result is not None
    assert result['realized_pnl'] == 50.0
    assert 'pos1' not in position_manager.positions
    assert len(position_manager.closed_positions) == 1

def test_get_statistics(position_manager):
    # Add and close some positions
    for i in range(3):
        position_data = {
            'symbol': f'COIN{i}USDT',
            'side': 'long',
            'amount': 1,
            'entry_price': 100
        }
        position_manager.add_position(f'pos{i}', position_data)
    
    # Close one with profit
    position_manager.close_position('pos0', Decimal('110'), 'manual')
    
    # Close one with loss
    position_manager.close_position('pos1', Decimal('95'), 'manual')
    
    stats = position_manager.get_statistics()
    
    assert stats['open_positions'] == 1
    assert stats['closed_positions'] == 2
    assert stats['winning_trades'] == 1
    assert stats['losing_trades'] == 1
    assert stats['win_rate'] == 50.0