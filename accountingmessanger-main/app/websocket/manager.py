import json
import logging
import asyncio
from typing import Dict, List
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session, selectinload
from app.core.security.tokens import verify_access_token
from app.models.user import User
from app.database import get_db
from app.redis_client import get_redis

logger = logging.getLogger(__name__)

class ConnectionManager:
    """
    WebSocket connection manager for handling real-time communication.
    Manages user connections and message broadcasting for chat functionality
    using a single, centralized Redis listener.
    """
    
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}
        self.redis = None
        self.pubsub = None
        self._listener_task = None
        self._listener_lock = asyncio.Lock()

    async def _get_redis(self):
        if not self.redis:
            self.redis = await get_redis()
            self.pubsub = self.redis.pubsub()
        return self.redis, self.pubsub

    async def _start_listener(self):
        """Starts the single Redis listener task if it's not already running."""
        async with self._listener_lock:
            if self._listener_task is None or self._listener_task.done():
                self._listener_task = asyncio.create_task(self._redis_listener())
                logger.info("Started Redis listener task.")

    async def connect(self, websocket: WebSocket, user_id: int, customer_id: int):
        """Accept a new WebSocket connection and subscribe to Redis channel."""
        await websocket.accept()
        _, pubsub = await self._get_redis()

        # If this is the first connection for this customer on this worker, subscribe.
        if customer_id not in self.active_connections or not self.active_connections[customer_id]:
            self.active_connections[customer_id] = []
            channel = f"chat:{customer_id}"
            await pubsub.subscribe(channel)
            logger.info(f"Subscribed to Redis channel: {channel}")
        
        self.active_connections[customer_id].append(websocket)
        await self._start_listener()  # Ensure the single listener is running.
        logger.info(f"User {user_id} connected to WebSocket for customer {customer_id}")

    async def disconnect(self, websocket: WebSocket, customer_id: int):
        """Remove a WebSocket connection."""
        if customer_id in self.active_connections and websocket in self.active_connections[customer_id]:
            self.active_connections[customer_id].remove(websocket)
            logger.info(f"WebSocket disconnected from customer {customer_id}")

            # If it's the last connection for this customer on this worker, unsubscribe.
            if not self.active_connections[customer_id]:
                del self.active_connections[customer_id]
                _, pubsub = await self._get_redis()
                channel = f"chat:{customer_id}"
                try:
                    await pubsub.unsubscribe(channel)
                    logger.info(f"Unsubscribed from Redis channel {channel}")
                except Exception as e:
                    logger.error(f"Error unsubscribing from Redis channel {channel}: {e}")

    async def _redis_listener(self):
        """
        The single, central listener for all Redis pub/sub messages.
        Dispatches messages to the appropriate WebSocket clients connected to this worker.
        """
        try:
            _, pubsub = await self._get_redis()
            logger.info("Redis listener is running...")
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=None)
                if not message or message.get("type") != "message":
                    continue
                
                channel = message['channel']
                try:
                    customer_id = int(channel.split(':')[-1])
                except (ValueError, IndexError):
                    logger.warning(f"Could not parse customer_id from channel: {channel}")
                    continue

                if customer_id in self.active_connections:
                    message_data = message["data"]
                    # Iterate over a copy to safely remove disconnected clients
                    for websocket in list(self.active_connections.get(customer_id, [])):
                        try:
                            await websocket.send_text(message_data)
                        except Exception:
                            # This client has disconnected, remove them.
                            if websocket in self.active_connections.get(customer_id, []):
                                await self.disconnect(websocket, customer_id)
        except asyncio.CancelledError:
            logger.info("Redis listener task cancelled.")
        except Exception as e:
            logger.error(f"Exception in Redis listener: {e}", exc_info=True)
        finally:
            logger.info("Redis listener task finished.")
            self._listener_task = None # Allow it to be restarted

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send a message to a specific WebSocket connection"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            # Attempt to find and disconnect the websocket cleanly
            for customer_id, connections in self.active_connections.items():
                if websocket in connections:
                    await self.disconnect(websocket, customer_id)
                    break
    
    async def broadcast_to_customer_chat(self, customer_id: int, message: dict, exclude_user_id: int = None):
        """
        Publish a message to the Redis channel for a specific customer chat.
        """
        redis, _ = await self._get_redis()
        channel = f"chat:{customer_id}"
        message_json = json.dumps(message)
        
        try:
            await redis.publish(channel, message_json)
            logger.info(f"Published message to Redis channel {channel}")
        except Exception as e:
            logger.error(f"Error publishing message to Redis: {e}")

# Global connection manager instance
manager = ConnectionManager()

async def authenticate_websocket_connection(websocket: WebSocket, token: str) -> User:
    """
    Authenticate a WebSocket connection using JWT token.
    Returns the authenticated user or raises WebSocketDisconnect.
    """
    logger.info("Authenticating websocket connection")
    try:
        # Verify the token
        payload = verify_access_token(token)
        if not payload:
            logger.error("Invalid or expired token")
            await websocket.close(code=4001, reason="Invalid or expired token")
            raise WebSocketDisconnect(code=4001, reason="Invalid or expired token")
        
        # Extract user ID from token
        user_id = payload.get("sub")
        if not user_id:
            logger.error("Invalid token payload")
            await websocket.close(code=4001, reason="Invalid token payload")
            raise WebSocketDisconnect(code=4001, reason="Invalid token payload")
        
        # Get user from database
        db: Session = next(get_db())
        user = (
            db.query(User)
            .options(selectinload(User.roles))
            .filter(User.id == user_id)
            .first()
        )
        if not user:
            logger.error("User not found")
            await websocket.close(code=4001, reason="User not found")
            raise WebSocketDisconnect(code=4001, reason="User not found")
        
        # Check if user is active
        if not user.is_active:
            logger.error("User inactive")
            await websocket.close(code=4001, reason="User inactive")
            raise WebSocketDisconnect(code=4001, reason="User inactive")
        
        return user
        
    except Exception as e:
        logger.error(f"WebSocket authentication error: {e}")
        await websocket.close(code=4001, reason="Authentication failed")
        raise WebSocketDisconnect(code=4001, reason="Authentication failed")
