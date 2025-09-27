from typing import Dict, List, Optional, Any
from datetime import datetime
from decimal import Decimal
from loguru import logger
import asyncio

class PositionManager:
    def __init__(self, risk_config: Dict[str, Any]):
        self.max_open_positions = risk_config.get('max_open_positions', 5)
        self.stop_loss_percentage = risk_config.get('stop_loss_percentage', 0.02)
        self.take_profit_percentage = risk_config.get('take_profit_percentage', 0.05)
        self.max_position_value = risk_config.get('max_position_value', 10000)
        self.max_daily_loss = risk_config.get('max_daily_loss', 500)
        
        self.positions = {}
        self.closed_positions = []
        self.daily_pnl = Decimal('0')
        self.total_pnl = Decimal('0')
        
    def add_position(self, position_id: str, position_data: Dict[str, Any]) -> bool:
        if len(self.positions) >= self.max_open_positions:
            logger.warning(f"Maximum open positions ({self.max_open_positions}) reached")
            return False
            
        symbol = position_data.get('symbol')
        side = position_data.get('side')
        amount = Decimal(str(position_data.get('amount', 0)))
        entry_price = Decimal(str(position_data.get('entry_price', 0)))
        
        if not all([symbol, side, amount, entry_price]):
            logger.error("Missing required position data")
            return False
            
        position_value = amount * entry_price
        
        if position_value > self.max_position_value:
            logger.warning(f"Position value {position_value} exceeds maximum {self.max_position_value}")
            return False
            
        # Calculate stop loss and take profit levels
        if side == 'long':
            stop_loss = entry_price * (1 - Decimal(str(self.stop_loss_percentage)))
            take_profit = entry_price * (1 + Decimal(str(self.take_profit_percentage)))
        else:
            stop_loss = entry_price * (1 + Decimal(str(self.stop_loss_percentage)))
            take_profit = entry_price * (1 - Decimal(str(self.take_profit_percentage)))
            
        self.positions[position_id] = {
            'symbol': symbol,
            'side': side,
            'amount': amount,
            'entry_price': entry_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'position_value': position_value,
            'unrealized_pnl': Decimal('0'),
            'opened_at': datetime.now(),
            'status': 'open'
        }
        
        logger.info(f"Added position {position_id}: {symbol} {side} {amount} @ {entry_price}")
        return True
        
    def update_position(self, position_id: str, current_price: Decimal) -> Dict[str, Any]:
        if position_id not in self.positions:
            logger.error(f"Position {position_id} not found")
            return {}
            
        position = self.positions[position_id]
        amount = position['amount']
        entry_price = position['entry_price']
        side = position['side']
        
        # Calculate unrealized PnL
        if side == 'long':
            unrealized_pnl = (current_price - entry_price) * amount
        else:
            unrealized_pnl = (entry_price - current_price) * amount
            
        position['unrealized_pnl'] = unrealized_pnl
        position['current_price'] = current_price
        
        # Check stop loss and take profit
        action = self._check_exit_conditions(position_id, current_price)
        
        return {
            'position_id': position_id,
            'unrealized_pnl': float(unrealized_pnl),
            'action': action
        }
        
    def _check_exit_conditions(self, position_id: str, current_price: Decimal) -> Optional[str]:
        position = self.positions[position_id]
        side = position['side']
        stop_loss = position['stop_loss']
        take_profit = position['take_profit']
        
        if side == 'long':
            if current_price <= stop_loss:
                logger.warning(f"Stop loss triggered for position {position_id}")
                return 'stop_loss'
            elif current_price >= take_profit:
                logger.info(f"Take profit triggered for position {position_id}")
                return 'take_profit'
        else:
            if current_price >= stop_loss:
                logger.warning(f"Stop loss triggered for position {position_id}")
                return 'stop_loss'
            elif current_price <= take_profit:
                logger.info(f"Take profit triggered for position {position_id}")
                return 'take_profit'
                
        return None
        
    def close_position(self, position_id: str, exit_price: Decimal, 
                       reason: str = 'manual') -> Optional[Dict[str, Any]]:
        if position_id not in self.positions:
            logger.error(f"Position {position_id} not found")
            return None
            
        position = self.positions[position_id]
        amount = position['amount']
        entry_price = position['entry_price']
        side = position['side']
        
        # Calculate realized PnL
        if side == 'long':
            realized_pnl = (exit_price - entry_price) * amount
        else:
            realized_pnl = (entry_price - exit_price) * amount
            
        position['exit_price'] = exit_price
        position['realized_pnl'] = realized_pnl
        position['closed_at'] = datetime.now()
        position['close_reason'] = reason
        position['status'] = 'closed'
        
        # Update PnL tracking
        self.daily_pnl += realized_pnl
        self.total_pnl += realized_pnl
        
        # Move to closed positions
        self.closed_positions.append(position)
        del self.positions[position_id]
        
        logger.info(f"Closed position {position_id}: PnL {realized_pnl:.2f}, Reason: {reason}")
        
        return {
            'position_id': position_id,
            'realized_pnl': float(realized_pnl),
            'total_pnl': float(self.total_pnl)
        }
        
    def get_open_positions(self) -> List[Dict[str, Any]]:
        return [
            {
                'id': pid,
                **{k: float(v) if isinstance(v, Decimal) else v 
                   for k, v in pos.items()}
            }
            for pid, pos in self.positions.items()
        ]
        
    def get_position_by_symbol(self, symbol: str) -> Optional[Dict[str, Any]]:
        for pid, pos in self.positions.items():
            if pos['symbol'] == symbol:
                return {'id': pid, **pos}
        return None
        
    def check_risk_limits(self) -> Dict[str, bool]:
        checks = {
            'max_positions': len(self.positions) < self.max_open_positions,
            'daily_loss': abs(self.daily_pnl) < self.max_daily_loss,
            'positions_healthy': True
        }
        
        # Check if any position has excessive loss
        for pos in self.positions.values():
            if pos['unrealized_pnl'] < -self.max_position_value * Decimal('0.1'):
                checks['positions_healthy'] = False
                break
                
        return checks
        
    def get_statistics(self) -> Dict[str, Any]:
        open_positions = len(self.positions)
        closed_positions = len(self.closed_positions)
        
        winning_trades = sum(1 for p in self.closed_positions 
                           if p.get('realized_pnl', 0) > 0)
        losing_trades = sum(1 for p in self.closed_positions 
                          if p.get('realized_pnl', 0) < 0)
        
        win_rate = (winning_trades / closed_positions * 100) if closed_positions > 0 else 0
        
        total_unrealized_pnl = sum(
            pos.get('unrealized_pnl', 0) for pos in self.positions.values()
        )
        
        return {
            'open_positions': open_positions,
            'closed_positions': closed_positions,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'daily_pnl': float(self.daily_pnl),
            'total_pnl': float(self.total_pnl),
            'unrealized_pnl': float(total_unrealized_pnl)
        }
        
    def reset_daily_stats(self):
        self.daily_pnl = Decimal('0')
        logger.info("Daily statistics reset")
        
    def emergency_close_all(self) -> List[Dict[str, Any]]:
        closed = []
        position_ids = list(self.positions.keys())
        
        for pid in position_ids:
            position = self.positions[pid]
            current_price = position.get('current_price', position['entry_price'])
            result = self.close_position(pid, current_price, 'emergency')
            if result:
                closed.append(result)
                
        logger.warning(f"Emergency closed {len(closed)} positions")
        return closed