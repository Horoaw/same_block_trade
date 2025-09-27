from pydantic import BaseSettings, Field
from typing import List, Optional
import os

class TradingConfig(BaseSettings):
    # API Configuration
    api_key: str = Field(..., env='API_KEY')
    api_secret: str = Field(..., env='API_SECRET')
    api_passphrase: Optional[str] = Field(None, env='API_PASSPHRASE')
    
    # Exchange Configuration
    exchange: str = Field('binance', env='EXCHANGE')
    testnet: bool = Field(True, env='TESTNET')
    
    # WebSocket Configuration
    ws_endpoint: str = Field('wss://stream.binance.com:9443/ws', env='WS_ENDPOINT')
    ws_reconnect_interval: int = Field(5, env='WS_RECONNECT_INTERVAL')
    ws_ping_interval: int = Field(30, env='WS_PING_INTERVAL')
    
    # Copy Trading Configuration
    master_account_id: str = Field(..., env='MASTER_ACCOUNT_ID')
    follow_ratio: float = Field(1.0, env='FOLLOW_RATIO')
    max_position_size: float = Field(10000, env='MAX_POSITION_SIZE')
    min_position_size: float = Field(10, env='MIN_POSITION_SIZE')
    
    # Risk Management
    max_open_positions: int = Field(5, env='MAX_OPEN_POSITIONS')
    stop_loss_percentage: float = Field(0.02, env='STOP_LOSS_PERCENTAGE')
    take_profit_percentage: float = Field(0.05, env='TAKE_PROFIT_PERCENTAGE')
    
    # Zero Block Configuration
    zero_block_timeout: int = Field(3, env='ZERO_BLOCK_TIMEOUT')
    zero_block_confirmation: bool = Field(True, env='ZERO_BLOCK_CONFIRMATION')
    
    # Redis Configuration
    redis_host: str = Field('localhost', env='REDIS_HOST')
    redis_port: int = Field(6379, env='REDIS_PORT')
    redis_db: int = Field(0, env='REDIS_DB')
    
    # Logging
    log_level: str = Field('INFO', env='LOG_LEVEL')
    log_file: str = Field('logs/trading.log', env='LOG_FILE')
    
    class Config:
        env_file = '.env'
        env_file_encoding = 'utf-8'

config = TradingConfig()