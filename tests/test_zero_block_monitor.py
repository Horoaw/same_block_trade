import pytest
import asyncio
from unittest.mock import MagicMock, patch
import redis
from src.zero_block_monitor import ZeroBlockMonitor

@pytest.fixture
def mock_redis():
    mock = MagicMock(spec=redis.Redis)
    mock.get.return_value = None
    mock.setex.return_value = True
    return mock

@pytest.fixture
def zero_block_monitor(mock_redis):
    return ZeroBlockMonitor(mock_redis, timeout=1)

@pytest.mark.asyncio
async def test_add_transaction(zero_block_monitor):
    tx_data = {
        'tx_id': 'tx123',
        'symbol': 'BTCUSDT',
        'amount': 0.1,
        'price': 50000
    }
    
    await zero_block_monitor.add_transaction(tx_data)
    
    assert 'tx123' in zero_block_monitor.pending_transactions
    assert zero_block_monitor.pending_transactions['tx123']['data']['status'] == 'pending'

@pytest.mark.asyncio
async def test_add_transaction_without_id(zero_block_monitor):
    tx_data = {
        'symbol': 'BTCUSDT',
        'amount': 0.1,
        'price': 50000
    }
    
    await zero_block_monitor.add_transaction(tx_data)
    
    assert len(zero_block_monitor.pending_transactions) == 0

@pytest.mark.asyncio
async def test_confirm_transaction_after_timeout(zero_block_monitor):
    tx_data = {
        'tx_id': 'tx123',
        'symbol': 'BTCUSDT',
        'amount': 0.1,
        'price': 50000
    }
    
    await zero_block_monitor.add_transaction(tx_data)
    
    # Wait for timeout
    await asyncio.sleep(1.5)
    
    # Transaction should be confirmed
    assert 'tx123' not in zero_block_monitor.pending_transactions
    assert 'tx123' in zero_block_monitor.confirmed_transactions

@pytest.mark.asyncio
async def test_get_pending_transactions(zero_block_monitor):
    tx_data1 = {
        'tx_id': 'tx123',
        'symbol': 'BTCUSDT',
        'amount': 0.1
    }
    
    tx_data2 = {
        'tx_id': 'tx456',
        'symbol': 'ETHUSDT',
        'amount': 1
    }
    
    await zero_block_monitor.add_transaction(tx_data1)
    await zero_block_monitor.add_transaction(tx_data2)
    
    pending = zero_block_monitor.get_pending_transactions()
    
    assert len(pending) == 2
    assert any(tx['tx_id'] == 'tx123' for tx in pending)
    assert any(tx['tx_id'] == 'tx456' for tx in pending)

def test_get_transaction_status_pending(zero_block_monitor):
    zero_block_monitor.pending_transactions['tx123'] = {
        'data': {'tx_id': 'tx123'},
        'timestamp': None,
        'confirmations': 0
    }
    
    status = zero_block_monitor.get_transaction_status('tx123')
    assert status == 'pending'

def test_get_transaction_status_confirmed(zero_block_monitor):
    zero_block_monitor.confirmed_transactions.add('tx123')
    
    status = zero_block_monitor.get_transaction_status('tx123')
    assert status == 'confirmed'

def test_get_transaction_status_unknown(zero_block_monitor):
    status = zero_block_monitor.get_transaction_status('unknown_tx')
    assert status is None

@pytest.mark.asyncio
async def test_cleanup_old_transactions(zero_block_monitor):
    from datetime import datetime, timedelta
    
    # Add an old transaction
    old_tx = {
        'data': {'tx_id': 'old_tx'},
        'timestamp': datetime.now() - timedelta(minutes=40),
        'confirmations': 0
    }
    
    # Add a recent transaction
    recent_tx = {
        'data': {'tx_id': 'recent_tx'},
        'timestamp': datetime.now(),
        'confirmations': 0
    }
    
    zero_block_monitor.pending_transactions['old_tx'] = old_tx
    zero_block_monitor.pending_transactions['recent_tx'] = recent_tx
    
    await zero_block_monitor.cleanup_old_transactions(max_age_minutes=30)
    
    assert 'old_tx' not in zero_block_monitor.pending_transactions
    assert 'recent_tx' in zero_block_monitor.pending_transactions