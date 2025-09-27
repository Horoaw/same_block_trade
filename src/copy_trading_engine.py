import asyncio
import ccxt.async_support as ccxt
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger
from decimal import Decimal

class CopyTradingEngine:
    def __init__(self, exchange_config: Dict[str, Any], follow_config: Dict[str, Any]):
        self.exchange_name = exchange_config.get('exchange', 'binance')
        self.api_key = exchange_config.get('api_key')
        self.api_secret = exchange_config.get('api_secret')
        self.testnet = exchange_config.get('testnet', True)
        
        self.master_account_id = follow_config.get('master_account_id')
        self.follow_ratio = follow_config.get('follow_ratio', 1.0)
        self.max_position_size = follow_config.get('max_position_size', 10000)
        self.min_position_size = follow_config.get('min_position_size', 10)
        
        self.exchange = None
        self.active_orders = {}
        self.positions = {}
        
    async def initialize(self):
        exchange_class = getattr(ccxt, self.exchange_name)
        
        self.exchange = exchange_class({
            'apiKey': self.api_key,
            'secret': self.api_secret,
            'enableRateLimit': True,
            'options': {
                'defaultType': 'future',
                'testnet': self.testnet
            }
        })
        
        if self.testnet:
            self.exchange.set_sandbox_mode(True)
            
        await self.exchange.load_markets()
        logger.info(f"Initialized {self.exchange_name} exchange")
        
    async def process_master_signal(self, signal: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            signal_type = signal.get('type')
            
            if signal_type == 'order':
                return await self._process_order_signal(signal)
            elif signal_type == 'position_update':
                return await self._process_position_update(signal)
            elif signal_type == 'close_position':
                return await self._process_close_signal(signal)
            else:
                logger.warning(f"Unknown signal type: {signal_type}")
                return None
                
        except Exception as e:
            logger.error(f"Error processing master signal: {e}")
            return None
            
    async def _process_order_signal(self, signal: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        symbol = signal.get('symbol')
        side = signal.get('side')
        order_type = signal.get('order_type', 'market')
        price = signal.get('price')
        amount = signal.get('amount')
        
        if not all([symbol, side, amount]):
            logger.error("Missing required order parameters")
            return None
            
        # Calculate follow amount based on ratio
        follow_amount = self._calculate_follow_amount(amount)
        
        if not follow_amount:
            logger.warning(f"Follow amount too small for {symbol}")
            return None
            
        # Place the order
        order = await self._place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            amount=follow_amount,
            price=price
        )
        
        if order:
            self.active_orders[order['id']] = order
            logger.info(f"Placed follow order: {order['id']} for {symbol}")
            
        return order
        
    async def _place_order(self, symbol: str, side: str, order_type: str, 
                          amount: float, price: Optional[float] = None) -> Optional[Dict[str, Any]]:
        try:
            params = {}
            
            if order_type == 'market':
                order = await self.exchange.create_market_order(
                    symbol=symbol,
                    side=side,
                    amount=amount,
                    params=params
                )
            elif order_type == 'limit' and price:
                order = await self.exchange.create_limit_order(
                    symbol=symbol,
                    side=side,
                    amount=amount,
                    price=price,
                    params=params
                )
            else:
                logger.error(f"Invalid order type or missing price for limit order")
                return None
                
            logger.info(f"Order placed successfully: {order['id']}")
            return order
            
        except Exception as e:
            logger.error(f"Failed to place order: {e}")
            return None
            
    async def _process_position_update(self, signal: Dict[str, Any]) -> None:
        symbol = signal.get('symbol')
        position_data = signal.get('position')
        
        if not symbol or not position_data:
            return
            
        # Update local position tracking
        self.positions[symbol] = {
            'side': position_data.get('side'),
            'amount': position_data.get('amount'),
            'entry_price': position_data.get('entry_price'),
            'unrealized_pnl': position_data.get('unrealized_pnl'),
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"Updated position for {symbol}: {self.positions[symbol]}")
        
    async def _process_close_signal(self, signal: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        symbol = signal.get('symbol')
        
        if symbol not in self.positions:
            logger.warning(f"No position found for {symbol}")
            return None
            
        position = self.positions[symbol]
        
        # Close the position
        close_order = await self._close_position(symbol, position)
        
        if close_order:
            del self.positions[symbol]
            logger.info(f"Closed position for {symbol}")
            
        return close_order
        
    async def _close_position(self, symbol: str, position: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            side = 'sell' if position['side'] == 'long' else 'buy'
            amount = position['amount']
            
            order = await self.exchange.create_market_order(
                symbol=symbol,
                side=side,
                amount=amount
            )
            
            return order
            
        except Exception as e:
            logger.error(f"Failed to close position: {e}")
            return None
            
    def _calculate_follow_amount(self, master_amount: float) -> Optional[float]:
        follow_amount = master_amount * self.follow_ratio
        
        if follow_amount < self.min_position_size:
            return None
            
        if follow_amount > self.max_position_size:
            follow_amount = self.max_position_size
            
        return follow_amount
        
    async def get_account_balance(self) -> Dict[str, Any]:
        try:
            balance = await self.exchange.fetch_balance()
            return balance
        except Exception as e:
            logger.error(f"Failed to fetch balance: {e}")
            return {}
            
    async def get_open_positions(self) -> List[Dict[str, Any]]:
        try:
            positions = await self.exchange.fetch_positions()
            return positions
        except Exception as e:
            logger.error(f"Failed to fetch positions: {e}")
            return []
            
    async def get_order_status(self, order_id: str, symbol: str) -> Optional[Dict[str, Any]]:
        try:
            order = await self.exchange.fetch_order(order_id, symbol)
            return order
        except Exception as e:
            logger.error(f"Failed to fetch order status: {e}")
            return None
            
    async def cancel_order(self, order_id: str, symbol: str) -> bool:
        try:
            await self.exchange.cancel_order(order_id, symbol)
            if order_id in self.active_orders:
                del self.active_orders[order_id]
            logger.info(f"Cancelled order: {order_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False
            
    async def close(self):
        if self.exchange:
            await self.exchange.close()
            logger.info("Exchange connection closed")