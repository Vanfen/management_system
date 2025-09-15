import json
import logging
from fastapi import WebSocket, WebSocketDisconnect, Depends, Query, HTTPException, status
from fastapi.routing import APIRouter
from sqlalchemy.orm import Session
from typing import Optional

from app.websocket.manager import manager, authenticate_websocket_connection
from app.models.customer import Customer
from app.api.deps import get_db

logger = logging.getLogger(__name__)

# Create WebSocket router
websocket_router = APIRouter()

@websocket_router.websocket("/ws/chat/{customer_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    customer_id: int,
    token: str = Query(..., description="JWT access token for authentication")
):
    """
    WebSocket endpoint for real-time chat with a specific customer.
    
    Messages are automatically broadcasted to all connected users who have access to this customer.
    Authentication is required via JWT token passed as query parameter.
    
    Message format:
    {
        "type": "new_message",
        "data": {
            "message_id": "uuid",
            "content": "message content",
            "from_customer": true/false,
            "timestamp": "2024-01-01T00:00:00Z",
            "attachments": [...],
            "from_accountant_name": "username",
            "delivered": true/false
        }
    }
    
    Other message types:
    - "connection_status": Connection established/lost
    - "invoice_status_update": Invoice status changed
    - "typing_indicator": User is typing (future feature)
    """
    logger.info("Websocket endpoint called.")
    logger.info(f"WebSocket headers: {dict(websocket.headers)}")
    logger.info(f"WebSocket scope: {websocket.scope}")
    
    # Authenticate the connection
    try:
        user = await authenticate_websocket_connection(websocket, token)
        logger.info("Websocket connection authenticated.")
    except WebSocketDisconnect:
        logger.error("Could not authenticate websocket connection. Returning.")
        return
    
    # Verify user has access to this customer
    db: Session = next(get_db())
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        await websocket.close(code=4004, reason="Customer not found")
        logger.error("Customer not found. Returning.")
        return
    logger.info("Customer found.")
    
    # Check permissions
    has_access = False
    if user.is_admin:
        has_access = True
    elif user.username.startswith('demo_admin_'):
        # Demo users can only access customers they created
        has_access = (customer.created_by == user.id)
    else:
        # Regular accountants can only access assigned customers
        has_access = (user.id in [a.id for a in customer.accountants])
    logger.info(f"Has access: {has_access}")
    if not has_access:
        await websocket.close(code=4003, reason="Access denied to this customer")
        logger.error("Access denied to this customer. Websocket connection closed.")
        return
    
    # Connect the user
    try:
        logger.info("Connecting to manager.")
        await manager.connect(websocket, user.id, customer_id)
        logger.info("Connected to manager.")
        # Send connection confirmation
        await manager.send_personal_message({
            "type": "connection_status",
            "data": {
                "status": "connected",
                "customer_id": customer_id,
                "customer_name": customer.name,
                "message": "Connected to chat"
            }
        }, websocket)
        
        # Keep the connection alive and handle incoming messages
        while True:
            try:
                # Wait for messages from the client
                data = await websocket.receive_text()
                
                # Parse the message
                try:
                    message_data = json.loads(data)
                    await handle_websocket_message(websocket, user, customer_id, message_data, db)
                except json.JSONDecodeError:
                    await manager.send_personal_message({
                        "type": "error",
                        "data": {"message": "Invalid JSON format"}
                    }, websocket)
                    logger.error("Invalid JSON format. Sending error message.")
                except Exception as e:
                    logger.error(f"Error handling WebSocket message: {e}")
                    await manager.send_personal_message({
                        "type": "error",
                        "data": {"message": "Error processing message"}
                    }, websocket)
                    logger.error("Error processing message. Sending error message.")
            except WebSocketDisconnect:
                logger.error("WebSocket disconnected. Returning.")
                break
            except Exception as e:
                logger.error(f"Unexpected error in WebSocket connection: {e}")
                logger.error("Unexpected error in WebSocket connection. Returning.")
                break
                
    except Exception as e:
        logger.error(f"Error in WebSocket endpoint: {e}")
        logger.error("Error in WebSocket endpoint. Returning.")
    finally:
        # Disconnect the user
        if user and customer_id:
            await manager.disconnect(websocket, customer_id)
        logger.info("Websocket disconnected in finally block.")


async def handle_websocket_message(websocket: WebSocket, user, customer_id: int, message_data: dict, db: Session):
    """
    Handle incoming WebSocket messages from the client.
    Currently supports:
    - ping: Keep-alive messages
    - typing_start/typing_stop: Typing indicators (future feature)
    """
    
    message_type = message_data.get("type")
    
    if message_type == "ping":
        # Respond to ping with pong
        await manager.send_personal_message({
            "type": "pong",
            "data": {"timestamp": message_data.get("data", {}).get("timestamp")}
        }, websocket)
        
    elif message_type == "typing_start":
        # Broadcast typing indicator to other users in the chat
        await manager.broadcast_to_customer_chat(
            customer_id,
            {
                "type": "user_typing",
                "data": {
                    "user_id": user.id,
                    "username": user.username,
                    "is_typing": True
                }
            },
            exclude_user_id=user.id
        )
        
    elif message_type == "typing_stop":
        # Broadcast stop typing indicator to other users in the chat
        await manager.broadcast_to_customer_chat(
            customer_id,
            {
                "type": "user_typing",
                "data": {
                    "user_id": user.id,
                    "username": user.username,
                    "is_typing": False
                }
            },
            exclude_user_id=user.id
        )
        
    else:
        logger.warning(f"Unknown WebSocket message type: {message_type}")
        await manager.send_personal_message({
            "type": "error",
            "data": {"message": f"Unknown message type: {message_type}"}
        }, websocket)


@websocket_router.websocket("/ws/notifications")
async def notifications_websocket(
    websocket: WebSocket,
    token: str = Query(..., description="JWT access token for authentication")
):
    """
    WebSocket endpoint for general notifications (not tied to a specific customer).
    
    This can be used for:
    - Global notifications
    - System alerts
    - New message indicators across all chats
    """
    logger.info("Notifications WebSocket endpoint called.")
    # Authenticate the connection
    try:
        user = await authenticate_websocket_connection(websocket, token)
    except WebSocketDisconnect:
        logger.error("Could not authenticate notifications websocket connection. Returning.")
        return
    
    # Connect the user (without specific customer_id)
    try:
        await manager.connect(websocket, user.id, None)
        logger.info("Notifications websocket connection connected.")
        # Send connection confirmation
        await manager.send_personal_message({
            "type": "connection_status",
            "data": {
                "status": "connected",
                "message": "Connected to notifications"
            }
        }, websocket)
        logger.info("Notifications websocket connection authenticated.")
        # Keep the connection alive
        while True:
            try:
                # Handle ping/pong for keep-alive
                data = await websocket.receive_text()
                try:
                    message_data = json.loads(data)
                    if message_data.get("type") == "ping":
                        await manager.send_personal_message({
                            "type": "pong",
                            "data": {"timestamp": message_data.get("data", {}).get("timestamp")}
                        }, websocket)
                except json.JSONDecodeError:
                    pass  # Ignore invalid JSON for notifications endpoint
                    
            except WebSocketDisconnect:
                logger.error("Notifications websocket disconnected. Returning.")
                break
            except Exception as e:
                logger.error(f"Error in notifications WebSocket: {e}")
                logger.error("Error in notifications WebSocket. Returning.")
                break
                
    except Exception as e:
        logger.error(f"Error in notifications WebSocket endpoint: {e}")
    finally:
        # Disconnect the user (no customer_id for notifications)
        # This part needs review as disconnect now requires customer_id.
        # For now, we can't disconnect cleanly without it.
        # A possible solution is to store the connected customer_id on the websocket object itself.
        # manager.disconnect(websocket) 
        logger.info("Notifications websocket disconnected in finally block.")
