from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TokenVerification(BaseModel):
    """Schema for token verification request."""
    token: str = Field(..., description="Customer's bot token")


class TokenVerificationResponse(BaseModel):
    """Schema for token verification response."""
    valid: bool = Field(..., description="Whether the token is valid")
    customer_id: Optional[int] = Field(None, description="Customer ID if token is valid")
    customer_name: Optional[str] = Field(None, description="Customer name if token is valid")
    customer_email: Optional[str] = Field(None, description="Customer email if token is valid")
    message: str = Field(..., description="Status message")


class CustomerRegistration(BaseModel):
    """Schema for customer registration with Telegram."""
    token: str = Field(..., description="Customer's bot token")
    telegram_id: str = Field(..., description="Chat ID for the customer")
    customer_username: str = Field(..., description="Customer username")


class CustomerRegistrationResponse(BaseModel):
    """Schema for customer registration response."""
    success: bool = Field(..., description="Whether the registration was successful")
    customer_id: Optional[int] = Field(None, description="ID of the registered customer")
    message: str = Field(..., description="Status message")


class MessageSend(BaseModel):
    """Schema for sending a message."""
    telegram_id: str = Field(..., description="Chat ID for the customer")
    message: str = Field(..., description="Message content")
    attachments: Optional[List[str]] = Field(None, description="List of attachment URLs")


class MessageSendResponse(BaseModel):
    """Schema for message send response."""
    success: bool = Field(..., description="Whether the message was sent successfully")
    message_id: str = Field(..., description="Generated message ID")
    timestamp: str = Field(..., description="Timestamp when the message was sent")
    attachments: Optional[List[str]] = Field(None, description="List of attachment file paths")

class Message(BaseModel):
    """Schema for a message."""
    id: str = Field(..., description="Message ID")
    from_customer: bool = Field(..., description="Whether the message is from the customer")
    from_accountant_id: Optional[int] = Field(None, description="ID of the accountant who sent the message")
    from_accountant_name: Optional[str] = Field(None, description="Name of the accountant who sent the message")
    content: str = Field(..., description="Message content")
    timestamp: str = Field(..., description="Timestamp when the message was sent")
    delivered: bool = Field(..., description="Whether the message has been delivered")
    delivered_at: Optional[str] = Field(None, description="Timestamp when the message was delivered")
    attachments: Optional[List[str]] = Field(None, description="List of attachment file paths")
    is_invoice: bool = Field(..., description="Whether the message is an invoice")
    invoice_id: Optional[int] = Field(None, description="ID of the linked invoice")
    invoice_status: Optional[str] = Field(None, description="Status of the linked invoice")
    invoice_number: Optional[str] = Field(None, description="Number of the linked invoice")
    invoice_amount: Optional[float] = Field(None, description="Final amount of the linked invoice")

class MessagesResponse(BaseModel):
    """Schema for messages response."""
    success: bool = Field(..., description="Whether the messages were retrieved successfully")
    messages: List[Message] = Field(..., description="List of messages")


class MessageDelivery(BaseModel):
    """Schema for marking a message as delivered."""
    message_id: str = Field(..., description="ID of the message to mark as delivered")


class MessageDeliveryResponse(BaseModel):
    """Schema for message delivery response."""
    success: bool = Field(..., description="Whether the message was marked as delivered")
    message_id: str = Field(..., description="ID of the delivered message")
    delivered: bool = Field(..., description="Whether the message is now marked as delivered") 

class InvoiceStatusUpdate(BaseModel):
    """Schema for updating the status of an invoice."""
    invoice_id: str = Field(..., description="ID of the invoice to update")
    status: str = Field(..., description="New status of the invoice")
    telegram_id: str = Field(..., description="Chat ID of the customer")

