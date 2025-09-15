import uuid
import os
from datetime import datetime
from typing import List, Union

from fastapi import APIRouter, Depends, HTTPException, status, File, Form, UploadFile
from sqlalchemy.orm import Session
import requests

from app.api.deps import get_db, get_current_user
from app.models.invoice import Invoice
from app.models.user import User
from app.models.customer import Customer
from app.models.telegram import TelegramMessage
from app.websocket.manager import manager
from app.schemas.telegram import (
    InvoiceStatusUpdate,
    TokenVerification, 
    TokenVerificationResponse,
    CustomerRegistration, 
    CustomerRegistrationResponse,
    MessageSend, 
    MessageSendResponse,
    MessagesResponse,
    MessageDelivery, 
    MessageDeliveryResponse
)
from app.config import settings
from app.api.deps import verify_api_key

router = APIRouter()


@router.post("/verify-token", response_model=TokenVerificationResponse)
async def verify_token(
    data: TokenVerification,
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    """
    Verify customer's bot token.
    
    This endpoint is called by the Telegram bot to verify if the token belongs to a registered customer.
    """
    customer = db.query(Customer).filter(Customer.telegram_bot_token == data.token).first()
    
    if not customer:
        return TokenVerificationResponse(
            valid=False,
            message="Invalid token"
        )
    
    return TokenVerificationResponse(
        valid=True,
        customer_id=customer.id,
        customer_name=customer.name,
        customer_email=customer.email,
        message="Token is valid"
    )


@router.post("/register-customer", response_model=CustomerRegistrationResponse)
async def register_customer(
    data: CustomerRegistration,
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    """
    Register customer with Telegram bot.
    
    This endpoint is called by the Telegram bot when a customer starts using the bot.
    It links the customer's telegram account with their profile in the system.
    """
    customer = db.query(Customer).filter(Customer.telegram_bot_token == data.token).first()
    
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid token"
        )
    
    # Update customer with Chat ID
    customer.telegram_chat_id = data.telegram_id
    customer.telegram_linked = True
    customer.telegram_username = data.customer_username
    print(customer)
    db.commit()
    
    return CustomerRegistrationResponse(
        success=True,
        customer_id=customer.id,
        message="Customer successfully linked to Telegram"
    )


@router.post("/customer/send-message", response_model=MessageSendResponse)
async def send_customer_message(
    telegram_id: str = Form(...),
    message: str = Form(...),
    attachments: List[UploadFile] = File(None),
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    """
    Send message from customer to accountant via Telegram bot.
    
    This endpoint is called by the customer when they send a message
    to the accountant. The message will be forwarded to the accountant via the Telegram bot to the web app.
    
    Supports file uploads as multipart/form-data.
    """
    
    customer = db.query(Customer).filter(Customer.telegram_chat_id == telegram_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    
    # Check if customer has Telegram account linked
    if not customer.telegram_linked or not customer.telegram_chat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer has not linked Telegram account"
        )
    
    # Process and save attachments if any
    saved_attachments = []
    if attachments:
        # Create directory for attachments if it doesn't exist
        upload_dir = f"uploads/customer_{customer.id}"
        os.makedirs(upload_dir, exist_ok=True)
        
        for attachment in attachments:
            if attachment is not None:
                # Generate a unique filename
                unique_filename = attachment.filename
                #check if filename already exists
                if os.path.exists(f"{upload_dir}/{unique_filename}"):
                    file_name_split = os.path.splitext(attachment.filename)
                    for i in range(1, 1000):
                        unique_filename = f"{file_name_split[0]}_{i}{file_name_split[1]}"
                        if not os.path.exists(f"{upload_dir}/{unique_filename}"):
                            break
                file_path = f"{upload_dir}/{unique_filename}"
                
                # Save the file
                with open(file_path, "wb") as buffer:
                    buffer.write(await attachment.read())
                
                saved_attachments.append(file_path)
    
    # Create message record
    current_time = datetime.utcnow()
    telegram_message = TelegramMessage(
        message_id=str(uuid.uuid4()),
        content=message,
        from_customer=True,
        customer_id=customer.id,
        accountant_id=customer.accountants[0].id if customer.accountants else None,
        attachments=saved_attachments if saved_attachments else None,
        created_at=current_time
    )
    
    db.add(telegram_message)
    db.commit()
    db.refresh(telegram_message)
    
    # Broadcast new message via WebSocket to all connected users for this customer
    message_data = {
        "type": "new_message",
        "data": {
            "id": telegram_message.message_id,
            "content": telegram_message.content,
            "from_customer": True,
            "from_accountant_id": None,
            "from_accountant_name": None,
            "timestamp": telegram_message.created_at.isoformat(),
            "delivered": False,
            "attachments": telegram_message.attachments,
            "is_invoice": telegram_message.is_invoice,
            "invoice_id": telegram_message.invoice_id,
            "invoice_status": None,
            "invoice_number": None,
            "invoice_amount": None
        }
    }
    
    # Broadcast new message via WebSocket to all connected users for this customer
    try:
        print(f"📡 Broadcasting customer message to WebSocket connections for customer {customer.id}")
        await manager.broadcast_to_customer_chat(customer.id, message_data)
        print(f"✅ Successfully broadcasted customer message via WebSocket")
    except Exception as e:
        # Log the error but don't fail the API call
        print(f"❌ Error broadcasting message via WebSocket: {e}")
        import traceback
        traceback.print_exc()
    
    # In production, you would actually send the message via Telegram API here
    
    return MessageSendResponse(
        success=True,
        message_id=telegram_message.message_id,
        timestamp=telegram_message.created_at.isoformat()
    )

@router.post("/accountant/send-message", response_model=MessageSendResponse)
async def send_accountant_message(
    telegram_id: str = Form(...),
    message: str = Form(...),
    attachments: List[UploadFile] = File(None),
    is_invoice: str = Form("false"),
    invoice_id: str = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Send message from accountant to customer via Telegram bot.
    
    Supports file uploads as multipart/form-data.
    """
    if not (current_user.is_admin or current_user.is_accountant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    customer = db.query(Customer).filter(Customer.telegram_chat_id == telegram_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    
    # Check if customer is assigned to this accountant
    if not current_user.is_admin and customer not in current_user.assigned_customers:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this customer"
        )
    
    # Check if customer has Telegram account linked
    if not customer.telegram_linked or not customer.telegram_chat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer has not linked Telegram account"
        )
    
    # Process and save attachments if any
    saved_attachments = []
    if attachments:
        # Create directory for attachments if it doesn't exist
        upload_dir = f"uploads/customer_{customer.id}"
        os.makedirs(upload_dir, exist_ok=True)
        
        for attachment in attachments:
            if attachment is not None:
                # Generate a unique filename
                unique_filename = attachment.filename
                #check if filename already exists
                if os.path.exists(f"{upload_dir}/{unique_filename}"):
                    file_name_split = os.path.splitext(attachment.filename)
                    for i in range(1, 1000):
                        unique_filename = f"{file_name_split[0]}_{i}{file_name_split[1]}"
                        if not os.path.exists(f"{upload_dir}/{unique_filename}"):
                            break
                file_path = f"{upload_dir}/{unique_filename}"
                
                # Save the file
                with open(file_path, "wb") as buffer:
                    buffer.write(await attachment.read())
                
                saved_attachments.append(file_path)
    
    # Convert is_invoice string to boolean
    is_invoice_bool = str(is_invoice).lower() == "true"
    
    # Parse invoice_id to int if provided
    invoice_id_int = None
    if invoice_id and invoice_id.strip() and invoice_id.strip() != "null":
        try:
            invoice_id_int = int(invoice_id.strip())
        except ValueError:
            pass
    
    # Create message record
    current_time = datetime.utcnow()
    telegram_message = TelegramMessage(
        message_id=str(uuid.uuid4()),
        content=message,
        from_customer=False,
        customer_id=customer.id,
        accountant_id=current_user.id,
        attachments=saved_attachments if saved_attachments else None,
        is_invoice=is_invoice_bool,
        invoice_id=invoice_id_int,
        created_by=current_user.id,
        created_at=current_time
    )
    
    db.add(telegram_message)
    db.commit()
    db.refresh(telegram_message)
    
    # Send message to customer via Telegram Bot API
    telegram_api_token = settings.TELEGRAM_BOT_TOKEN
    chat_id = customer.telegram_chat_id
    
    # Send message to Telegram
    telegram_url = f"https://api.telegram.org/bot{telegram_api_token}/sendMessage"
    telegram_payload = {
        "chat_id": chat_id,
        "text": f"{current_user.first_name}: {message}",
        "is_invoice": is_invoice_bool,
        "invoice_id": invoice_id_int,
    }

    # Add inline keyboard for invoice messages
    if is_invoice_bool:
        telegram_payload["reply_markup"] = {
            "inline_keyboard": [
                [
                    {"text": "✅ Paid", "callback_data": f"paid:{invoice_id_int}"},
                    {"text": "❌ Cancel", "callback_data": f"cancelled:{invoice_id_int}"}
                ]
            ]
        }
    
    try:
        response = requests.post(telegram_url, json=telegram_payload)
        response.raise_for_status()  # Raise exception for non-200 responses
        
        # If there are attachments, send them one by one
        if saved_attachments:
            for file_path in saved_attachments:
                # Determine file type for Telegram API method
                with open(file_path, "rb") as file:
                    file_data = file.read()
                
                method = "sendDocument"  # Default method
                files = {"document": (os.path.basename(file_path), file_data)}
                
                telegram_file_url = f"https://api.telegram.org/bot{telegram_api_token}/{method}"
                file_payload = {"chat_id": chat_id}
                
                file_response = requests.post(telegram_file_url, data=file_payload, files=files)
                file_response.raise_for_status()
        
        # Mark as delivered after successful sending
        telegram_message.delivered = True
        telegram_message.delivered_at = datetime.utcnow()
        db.commit()
        
    except Exception as e:
        # Note: We don't delete the message from our database if delivery fails
        # This allows for retry logic later if needed
        print(f"Error sending message to customer: {e}")
    
    # Broadcast new message via WebSocket to all connected users for this customer
    message_data = {
        "type": "new_message",
        "data": {
            "id": telegram_message.message_id,
            "content": telegram_message.content,
            "from_customer": False,
            "from_accountant_id": current_user.id,
            "from_accountant_name": current_user.username,
            "timestamp": telegram_message.created_at.isoformat(),
            "delivered": telegram_message.delivered,
            "delivered_at": telegram_message.delivered_at.isoformat() if telegram_message.delivered_at else None,
            "attachments": telegram_message.attachments,
            "is_invoice": telegram_message.is_invoice,
            "invoice_id": telegram_message.invoice_id,
            "invoice_status": telegram_message.invoice.status.value if telegram_message.invoice else None,
            "invoice_number": telegram_message.invoice.invoice_number if telegram_message.invoice else None,
            "invoice_amount": telegram_message.invoice.final_amount if telegram_message.invoice else None
        }
    }
    
    # Broadcast to all connected users for this customer (excluding the sender)
    try:
        await manager.broadcast_to_customer_chat(customer.id, message_data, exclude_user_id=current_user.id)
    except Exception as e:
        # Log the error but don't fail the API call
        print(f"Error broadcasting message via WebSocket: {e}")
    
    print("Attachments:", telegram_message.attachments)
    return MessageSendResponse(
        success=True,
        message_id=telegram_message.message_id,
        timestamp=telegram_message.created_at.isoformat(),
        attachments=telegram_message.attachments
    )

@router.get("/customer/messages/{customer_id}", response_model=MessagesResponse)
async def get_customer_messages(
    customer_id: int,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get messages for a specific customer.
    
    This endpoint returns messages exchanged between the accountant and the customer.
    """
    
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    
    # Check permissions
    if current_user.username.startswith('demo_admin_'):
        # Demo users can only see messages for customers they created
        if customer.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's messages"
            )
    elif not current_user.is_admin:
        # Regular accountants can only see messages for assigned customers
        if current_user.id not in [a.id for a in customer.accountants]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's messages"
            )
    # Admins can see all messages (no additional check)
    
    # Get messages
    messages = (
        db.query(TelegramMessage)
        .filter(TelegramMessage.customer_id == customer_id)
        .order_by(TelegramMessage.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    res = MessagesResponse(
        success=True,
        messages=[
            {
                "id": message.message_id,
                "from_customer": message.from_customer,
                "from_accountant_id": message.accountant_id if not message.from_customer else None,
                "from_accountant_name": message.accountant.username if not message.from_customer and message.accountant else None,
                "content": message.content,
                "timestamp": message.created_at.isoformat(),
                "delivered": message.delivered,
                "delivered_at": message.delivered_at.isoformat() if message.delivered_at else None,
                "attachments": message.attachments,
                "is_invoice": message.is_invoice,
                "invoice_id": message.invoice_id,
                "invoice_status": message.invoice.status.value if message.invoice else None,
                "invoice_number": message.invoice.invoice_number if message.invoice else None,
                "invoice_amount": message.invoice.final_amount if message.invoice else None
            }
            for message in messages
        ]
    )
    return res


@router.post("/mark-delivered", response_model=MessageDeliveryResponse)
async def mark_delivered(
    data: MessageDelivery,
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    """
    Mark message as delivered.
    
    This endpoint is called by the Telegram bot when a message is delivered to a customer.
    """
    message = db.query(TelegramMessage).filter(TelegramMessage.message_id == data.message_id).first()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )
    
    message.delivered = True
    message.delivered_at = datetime.utcnow()
    db.commit()
    
    return MessageDeliveryResponse(
        success=True,
        message_id=message.message_id,
        delivered=True
    )


@router.get("/conversations")
async def get_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all chat conversations for the current user.
    
    This endpoint returns a list of customers with whom the current user has exchanged messages,
    along with the last message for each conversation.
    """
    if not (current_user.is_admin or current_user.is_accountant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    # Get all customers with messages for the current user
    # For admins, get all customers with messages
    # For accountants, get only assigned customers with messages
    # For demo users, get only customers they created with messages
    query = db.query(Customer).join(
        TelegramMessage, TelegramMessage.customer_id == Customer.id
    )
    
    if current_user.username.startswith('demo_admin_'):
        # Demo users see only conversations with customers they created
        query = query.filter(Customer.created_by == current_user.id)
    elif not current_user.is_admin:
        # Regular accountants see only conversations with assigned customers
        query = query.filter(Customer.accountants.any(User.id == current_user.id))
    # Admins see all conversations (no additional filter)
    
    # Get unique customers with messages
    customers_with_messages = query.distinct().all()
    
    # For each customer, get the most recent message
    result = []
    for customer in customers_with_messages:
        # Get the most recent message for this customer
        latest_message = (
            db.query(TelegramMessage)
            .filter(TelegramMessage.customer_id == customer.id)
            .order_by(TelegramMessage.created_at.desc())
            .first()
        )
        
        if latest_message:
            # Get unread message count
            unread_count = 0
            if latest_message.from_customer and not latest_message.delivered:
                unread_count = (
                    db.query(TelegramMessage)
                    .filter(
                        TelegramMessage.customer_id == customer.id,
                        TelegramMessage.from_customer == True,
                        TelegramMessage.delivered == False
                    )
                    .count()
                )
            
            result.append({
                "customer_id": customer.id,
                "customer_name": customer.name,
                "company_name": customer.company_name,
                "telegram_linked": customer.telegram_linked,
                "last_message": {
                    "id": latest_message.message_id,
                    "content": latest_message.content[:50] + "..." if len(latest_message.content) > 50 else latest_message.content,
                    "timestamp": latest_message.created_at.isoformat(),
                    "from_customer": latest_message.from_customer,
                    "delivered": latest_message.delivered
                },
                "unread_count": unread_count
            })
    
    # Sort by latest message timestamp
    result.sort(key=lambda x: x["last_message"]["timestamp"], reverse=True)
    
    return result

@router.post("/check-chat-status")
async def check_chat_status(
    chat_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    """
    Check if a chat is active.
    """
    customer = db.query(Customer).filter(Customer.telegram_chat_id == chat_id).first()
    if not customer:
        return {"success": False, "is_active": False}
    return {"success": True, "is_active": customer.telegram_linked, "customer_id": customer.id}

@router.post("/update-invoice-status")
async def update_invoice_status(
    data: InvoiceStatusUpdate,
    db: Session = Depends(get_db),
    _: None = Depends(verify_api_key)
):
    invoice = db.query(Invoice).filter(Invoice.id == data.invoice_id).first()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found"
        )
    
    # Store old status for comparison
    old_status = invoice.status.value
    
    # Update invoice status
    invoice.status = data.status
    db.commit()
    db.refresh(invoice)
    
    # Find any telegram messages related to this invoice to broadcast the update
    invoice_messages = db.query(TelegramMessage).filter(
        TelegramMessage.invoice_id == invoice.id,
        TelegramMessage.is_invoice == True
    ).all()
    
    # Broadcast invoice status update via WebSocket
    for message in invoice_messages:
        if message.customer_id:
            status_update_data = {
                "type": "invoice_status_update",
                "data": {
                    "message_id": message.message_id,
                    "invoice_id": invoice.id,
                    "invoice_number": invoice.invoice_number,
                    "invoice_amount": invoice.final_amount,
                    "old_status": old_status,
                    "new_status": invoice.status.value,
                    "timestamp": invoice.updated_at.isoformat() if invoice.updated_at else datetime.utcnow().isoformat()
                }
            }
            
            try:
                await manager.broadcast_to_customer_chat(message.customer_id, status_update_data)
            except Exception as e:
                # Log the error but don't fail the API call
                print(f"Error broadcasting invoice status update via WebSocket: {e}")
    
    return {"success": True, "invoice_id": invoice.id}

@router.get("/websocket/status")
async def get_websocket_status(
    current_user: User = Depends(get_current_user)
):
    """
    Get current WebSocket connection status for debugging.
    Shows active connections and connection statistics.
    """
    from app.websocket.manager import manager
    
    connection_stats = manager.get_connection_count()
    active_connections = {}
    
    # Get detailed connection info (without exposing sensitive data)
    for user_id, customer_connections in manager.user_connections.items():
        active_connections[f"user_{user_id}"] = {}
        for customer_id, websockets in customer_connections.items():
            active_connections[f"user_{user_id}"][f"customer_{customer_id}"] = len(websockets)
    
    return {
        "success": True,
        "connection_stats": connection_stats,
        "active_connections": active_connections,
        "requesting_user_id": current_user.id
    }

@router.get("/customer/{customer_id}/status")
async def get_customer_telegram_status(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get customer's Telegram connection status.
    
    This endpoint returns the current Telegram connection status for a customer.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    
    # Check permissions
    if current_user.username.startswith('demo_admin_'):
        # Demo users can only see status for customers they created
        if customer.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's status"
            )
    elif not current_user.is_admin:
        # Regular accountants can only see status for assigned customers
        if current_user.id not in [a.id for a in customer.accountants]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's status"
            )
    
    return {
        "success": True,
        "telegram_linked": customer.telegram_linked,
        "telegram_chat_id": customer.telegram_chat_id,
        "telegram_username": customer.telegram_username,
        "telegram_bot_token": customer.telegram_bot_token
    }

@router.get("/customer/{customer_id}/invoice-updates")
async def get_invoice_status_updates(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get invoice status updates for a customer.
    
    DEPRECATED: This endpoint returns recent invoice status changes for real-time updates.
    Real-time updates are now handled via WebSocket connections instead of polling.
    This endpoint is kept for backward compatibility.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    
    # Check permissions
    if current_user.username.startswith('demo_admin_'):
        # Demo users can only see updates for customers they created
        if customer.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's invoice updates"
            )
    elif not current_user.is_admin:
        # Regular accountants can only see updates for assigned customers
        if current_user.id not in [a.id for a in customer.accountants]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer's invoice updates"
            )
    
    # Get recent invoice messages with status updates
    recent_invoice_messages = (
        db.query(TelegramMessage)
        .filter(
            TelegramMessage.customer_id == customer_id,
            TelegramMessage.is_invoice == True,
            TelegramMessage.invoice_id.isnot(None)
        )
        .order_by(TelegramMessage.created_at.desc())
        .limit(10)
        .all()
    )
    
    # Get the corresponding invoices to check for status changes
    invoice_updates = []
    for message in recent_invoice_messages:
        if message.invoice:
            invoice_updates.append({
                "message_id": message.message_id,
                "invoice_id": message.invoice_id,
                "invoice_number": message.invoice.invoice_number,
                "invoice_amount": message.invoice.final_amount,
                "current_status": message.invoice.status.value,
                "last_updated": message.invoice.updated_at.isoformat() if message.invoice.updated_at else None,
                "message_created": message.created_at.isoformat()
            })
    
    return {
        "success": True,
        "invoice_updates": invoice_updates
    }