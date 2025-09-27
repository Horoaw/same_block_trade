import asyncio
import signal
import sys
from typing import Dict, Any
from loguru import logger
import redis
from dotenv import load_dotenv
import os

from src.websocket_client import WebSocketClient
from src.zero_block_monitor import ZeroBlockMonitor
from src.copy_trading_engine import CopyTradingEngine
from src.position_manager import PositionManager

class ZeroBlockCopyTrader:
    def __init__(self):
        load_dotenv()
        
        # Initialize components
        self.redis_client = None
        self.ws_client = None
        self.zero_block_monitor = None
        self.trading_engine = None
        self.position_manager = None
        self.running = False
        
        # Setup logging
        self._setup_logging()
        
    def _setup_logging(self):
        log_level = os.getenv('LOG_LEVEL', 'INFO')
        log_file = os.getenv('LOG_FILE', 'logs/trading.log')
        
        logger.remove()
        logger.add(
            sys.stdout,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
            level=log_level,
            colorize=True
        )
        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {module}:{function}:{line} | {message}",
            level=log_level,
            rotation="1 day",
            retention="30 days"
        )
        
    async def initialize(self):
        try:
            # Initialize Redis
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                db=int(os.getenv('REDIS_DB', 0)),
                decode_responses=True
            )
            
            # Test Redis connection
            self.redis_client.ping()
            logger.info("Redis connected successfully")
            
            # Initialize Zero Block Monitor
            zero_block_timeout = int(os.getenv('ZERO_BLOCK_TIMEOUT', 3))
            self.zero_block_monitor = ZeroBlockMonitor(
                self.redis_client,
                timeout=zero_block_timeout
            )
            
            # Initialize Trading Engine
            exchange_config = {
                'exchange': os.getenv('EXCHANGE', 'binance'),
                'api_key': os.getenv('API_KEY'),
                'api_secret': os.getenv('API_SECRET'),
                'testnet': os.getenv('TESTNET', 'true').lower() == 'true'
            }
            
            follow_config = {
                'master_account_id': os.getenv('MASTER_ACCOUNT_ID'),
                'follow_ratio': float(os.getenv('FOLLOW_RATIO', 1.0)),
                'max_position_size': float(os.getenv('MAX_POSITION_SIZE', 10000)),
                'min_position_size': float(os.getenv('MIN_POSITION_SIZE', 10))
            }
            
            self.trading_engine = CopyTradingEngine(exchange_config, follow_config)
            await self.trading_engine.initialize()
            
            # Initialize Position Manager
            risk_config = {
                'max_open_positions': int(os.getenv('MAX_OPEN_POSITIONS', 5)),
                'stop_loss_percentage': float(os.getenv('STOP_LOSS_PERCENTAGE', 0.02)),
                'take_profit_percentage': float(os.getenv('TAKE_PROFIT_PERCENTAGE', 0.05)),
                'max_position_value': float(os.getenv('MAX_POSITION_VALUE', 10000)),
                'max_daily_loss': float(os.getenv('MAX_DAILY_LOSS', 500))
            }
            
            self.position_manager = PositionManager(risk_config)
            
            # Initialize WebSocket Client
            ws_endpoint = os.getenv('WS_ENDPOINT', 'wss://stream.binance.com:9443/ws')
            self.ws_client = WebSocketClient(
                endpoint=ws_endpoint,
                on_message=self.handle_ws_message
            )
            
            logger.info("All components initialized successfully")
            
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            raise
            
    async def handle_ws_message(self, message: Dict[str, Any]):
        try:
            # Check if this is a trade signal from master account
            if self._is_master_signal(message):
                logger.info(f"Received master signal: {message.get('e', 'unknown')}")
                
                # Add to zero-block monitor
                await self.zero_block_monitor.add_transaction(message)
                
                # Process the signal
                signal = self._parse_signal(message)
                
                if signal:
                    # Check risk limits before processing
                    risk_check = self.position_manager.check_risk_limits()
                    
                    if all(risk_check.values()):
                        order = await self.trading_engine.process_master_signal(signal)
                        
                        if order:
                            # Add position to manager
                            position_data = {
                                'symbol': order['symbol'],
                                'side': 'long' if order['side'] == 'buy' else 'short',
                                'amount': order['amount'],
                                'entry_price': order['price'] or order['average']
                            }
                            
                            self.position_manager.add_position(order['id'], position_data)
                    else:
                        logger.warning(f"Risk limits exceeded: {risk_check}")
                        
            # Handle price updates for position monitoring
            elif message.get('e') == 'aggTrade':
                await self._update_positions(message)
                
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
            
    def _is_master_signal(self, message: Dict[str, Any]) -> bool:
        # Check if message is from master account
        # This would need to be customized based on your data source
        return message.get('account_id') == os.getenv('MASTER_ACCOUNT_ID')
        
    def _parse_signal(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        event_type = message.get('e')
        
        if event_type == 'executionReport':
            # Parse order execution
            return {
                'type': 'order',
                'symbol': message.get('s'),
                'side': message.get('S').lower(),
                'order_type': message.get('o').lower(),
                'amount': float(message.get('q', 0)),
                'price': float(message.get('p', 0)) if message.get('p') else None,
                'order_id': message.get('i')
            }
        elif event_type == 'balanceUpdate':
            # Parse balance update
            return {
                'type': 'balance_update',
                'asset': message.get('a'),
                'balance_delta': float(message.get('d', 0))
            }
        
        return None
        
    async def _update_positions(self, message: Dict[str, Any]):
        symbol = message.get('s')
        price = float(message.get('p', 0))
        
        if not symbol or not price:
            return
            
        # Update positions with current price
        position = self.position_manager.get_position_by_symbol(symbol)
        
        if position:
            from decimal import Decimal
            result = self.position_manager.update_position(
                position['id'],
                Decimal(str(price))
            )
            
            # Check if we need to close position
            if result.get('action') in ['stop_loss', 'take_profit']:
                close_order = await self.trading_engine._close_position(
                    symbol,
                    position
                )
                
                if close_order:
                    self.position_manager.close_position(
                        position['id'],
                        Decimal(str(price)),
                        result['action']
                    )
                    
    async def start_trading(self):
        self.running = True
        
        # Subscribe to required streams
        symbols = os.getenv('TRADING_SYMBOLS', 'BTCUSDT,ETHUSDT').split(',')
        
        for symbol in symbols:
            await self.ws_client.subscribe_to_stream(symbol, 'aggTrade')
            await self.ws_client.subscribe_to_stream(symbol, 'trade')
            
        # Start WebSocket client
        ws_task = asyncio.create_task(self.ws_client.run())
        
        # Start periodic tasks
        cleanup_task = asyncio.create_task(self._periodic_cleanup())
        stats_task = asyncio.create_task(self._periodic_stats())
        
        logger.info("Trading system started")
        
        try:
            await asyncio.gather(ws_task, cleanup_task, stats_task)
        except asyncio.CancelledError:
            logger.info("Trading tasks cancelled")
            
    async def _periodic_cleanup(self):
        while self.running:
            await asyncio.sleep(300)  # Every 5 minutes
            await self.zero_block_monitor.cleanup_old_transactions()
            
    async def _periodic_stats(self):
        while self.running:
            await asyncio.sleep(60)  # Every minute
            stats = self.position_manager.get_statistics()
            logger.info(f"Trading statistics: {stats}")
            
    async def stop(self):
        logger.info("Stopping trading system...")
        self.running = False
        
        # Close all positions
        self.position_manager.emergency_close_all()
        
        # Disconnect WebSocket
        if self.ws_client:
            await self.ws_client.disconnect()
            
        # Close exchange connection
        if self.trading_engine:
            await self.trading_engine.close()
            
        logger.info("Trading system stopped")
        
    def handle_shutdown(self, sig, frame):
        logger.info(f"Received signal {sig}")
        asyncio.create_task(self.stop())
        sys.exit(0)

async def main():
    trader = ZeroBlockCopyTrader()
    
    # Setup signal handlers
    signal.signal(signal.SIGINT, trader.handle_shutdown)
    signal.signal(signal.SIGTERM, trader.handle_shutdown)
    
    try:
        await trader.initialize()
        await trader.start_trading()
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        await trader.stop()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())