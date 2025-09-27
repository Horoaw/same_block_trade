import asyncio
import json
import websockets
from typing import Optional, Callable, Dict, Any
from loguru import logger
from datetime import datetime

class WebSocketClient:
    def __init__(self, endpoint: str, on_message: Optional[Callable] = None):
        self.endpoint = endpoint
        self.on_message = on_message
        self.websocket = None
        self.running = False
        self.reconnect_interval = 5
        self.ping_interval = 30
        self.subscriptions = set()
        
    async def connect(self):
        try:
            self.websocket = await websockets.connect(self.endpoint)
            self.running = True
            logger.info(f"Connected to WebSocket: {self.endpoint}")
            
            # Resubscribe to previous subscriptions after reconnect
            for subscription in self.subscriptions:
                await self.send(subscription)
                
        except Exception as e:
            logger.error(f"WebSocket connection failed: {e}")
            await self.reconnect()
            
    async def disconnect(self):
        self.running = False
        if self.websocket:
            await self.websocket.close()
            logger.info("WebSocket disconnected")
            
    async def reconnect(self):
        logger.info(f"Attempting to reconnect in {self.reconnect_interval} seconds...")
        await asyncio.sleep(self.reconnect_interval)
        await self.connect()
        
    async def send(self, message: Dict[str, Any]):
        if self.websocket:
            try:
                await self.websocket.send(json.dumps(message))
                logger.debug(f"Sent message: {message}")
            except Exception as e:
                logger.error(f"Failed to send message: {e}")
                await self.reconnect()
                
    async def subscribe_to_stream(self, symbol: str, stream_type: str):
        subscription = {
            "method": "SUBSCRIBE",
            "params": [f"{symbol.lower()}@{stream_type}"],
            "id": int(datetime.now().timestamp())
        }
        self.subscriptions.add(json.dumps(subscription))
        await self.send(subscription)
        logger.info(f"Subscribed to {symbol}@{stream_type}")
        
    async def unsubscribe_from_stream(self, symbol: str, stream_type: str):
        unsubscription = {
            "method": "UNSUBSCRIBE",
            "params": [f"{symbol.lower()}@{stream_type}"],
            "id": int(datetime.now().timestamp())
        }
        await self.send(unsubscription)
        logger.info(f"Unsubscribed from {symbol}@{stream_type}")
        
    async def listen(self):
        while self.running:
            try:
                if self.websocket:
                    message = await asyncio.wait_for(
                        self.websocket.recv(),
                        timeout=self.ping_interval
                    )
                    data = json.loads(message)
                    
                    if self.on_message:
                        await self.on_message(data)
                    
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await self.send({"ping": int(datetime.now().timestamp())})
                
            except websockets.exceptions.ConnectionClosed:
                logger.warning("WebSocket connection closed")
                await self.reconnect()
                
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
                await self.reconnect()
                
    async def run(self):
        await self.connect()
        await self.listen()