import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from loguru import logger
import redis
import json

class ZeroBlockMonitor:
    def __init__(self, redis_client: redis.Redis, timeout: int = 3):
        self.redis_client = redis_client
        self.timeout = timeout
        self.pending_transactions = {}
        self.confirmed_transactions = set()
        
    async def add_transaction(self, tx_data: Dict[str, Any]):
        tx_id = tx_data.get('tx_id') or tx_data.get('orderId')
        if not tx_id:
            logger.error("Transaction ID not found in data")
            return
            
        timestamp = datetime.now()
        tx_data['timestamp'] = timestamp.isoformat()
        tx_data['status'] = 'pending'
        
        # Store in memory
        self.pending_transactions[tx_id] = {
            'data': tx_data,
            'timestamp': timestamp,
            'confirmations': 0
        }
        
        # Store in Redis for persistence
        await self._store_in_redis(tx_id, tx_data)
        
        logger.info(f"Added zero-block transaction: {tx_id}")
        
        # Start confirmation monitoring
        asyncio.create_task(self._monitor_confirmation(tx_id))
        
    async def _store_in_redis(self, tx_id: str, tx_data: Dict[str, Any]):
        try:
            key = f"zero_block:tx:{tx_id}"
            self.redis_client.setex(
                key,
                timedelta(minutes=10),
                json.dumps(tx_data)
            )
        except Exception as e:
            logger.error(f"Failed to store transaction in Redis: {e}")
            
    async def _monitor_confirmation(self, tx_id: str):
        start_time = datetime.now()
        
        while tx_id in self.pending_transactions:
            elapsed = (datetime.now() - start_time).total_seconds()
            
            if elapsed > self.timeout:
                # Zero-block timeout reached, consider transaction confirmed
                await self._confirm_transaction(tx_id)
                break
                
            # Check for confirmations (this would typically check blockchain)
            confirmations = await self._check_confirmations(tx_id)
            
            if confirmations > 0:
                self.pending_transactions[tx_id]['confirmations'] = confirmations
                logger.debug(f"Transaction {tx_id} has {confirmations} confirmations")
                
                if confirmations >= 1:
                    await self._confirm_transaction(tx_id)
                    break
                    
            await asyncio.sleep(0.5)
            
    async def _check_confirmations(self, tx_id: str) -> int:
        # In real implementation, this would check actual blockchain confirmations
        # For now, we'll simulate with Redis or external API
        try:
            key = f"confirmations:{tx_id}"
            confirmations = self.redis_client.get(key)
            return int(confirmations) if confirmations else 0
        except Exception:
            return 0
            
    async def _confirm_transaction(self, tx_id: str):
        if tx_id not in self.pending_transactions:
            return
            
        tx_info = self.pending_transactions[tx_id]
        tx_info['data']['status'] = 'confirmed'
        tx_info['data']['confirmed_at'] = datetime.now().isoformat()
        
        # Move to confirmed set
        self.confirmed_transactions.add(tx_id)
        del self.pending_transactions[tx_id]
        
        # Update Redis
        await self._update_redis_status(tx_id, 'confirmed')
        
        logger.info(f"Transaction confirmed: {tx_id}")
        
        return tx_info['data']
        
    async def _update_redis_status(self, tx_id: str, status: str):
        try:
            key = f"zero_block:tx:{tx_id}"
            data = self.redis_client.get(key)
            if data:
                tx_data = json.loads(data)
                tx_data['status'] = status
                self.redis_client.setex(
                    key,
                    timedelta(minutes=10),
                    json.dumps(tx_data)
                )
        except Exception as e:
            logger.error(f"Failed to update transaction status in Redis: {e}")
            
    def get_pending_transactions(self) -> List[Dict[str, Any]]:
        return [
            tx['data'] for tx in self.pending_transactions.values()
        ]
        
    def get_transaction_status(self, tx_id: str) -> Optional[str]:
        if tx_id in self.pending_transactions:
            return 'pending'
        elif tx_id in self.confirmed_transactions:
            return 'confirmed'
        else:
            # Check Redis
            try:
                key = f"zero_block:tx:{tx_id}"
                data = self.redis_client.get(key)
                if data:
                    tx_data = json.loads(data)
                    return tx_data.get('status')
            except Exception:
                pass
        return None
        
    async def cleanup_old_transactions(self, max_age_minutes: int = 30):
        cutoff_time = datetime.now() - timedelta(minutes=max_age_minutes)
        
        tx_ids_to_remove = []
        for tx_id, tx_info in self.pending_transactions.items():
            if tx_info['timestamp'] < cutoff_time:
                tx_ids_to_remove.append(tx_id)
                
        for tx_id in tx_ids_to_remove:
            del self.pending_transactions[tx_id]
            logger.info(f"Cleaned up old pending transaction: {tx_id}")
            
        logger.debug(f"Cleaned up {len(tx_ids_to_remove)} old transactions")