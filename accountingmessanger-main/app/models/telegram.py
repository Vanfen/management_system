from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class TelegramMessage(Base):
    """Model for storing Telegram messages."""
    __tablename__ = "telegram_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(String(255), unique=True, index=True)
    content = Column(Text, nullable=False)
    from_customer = Column(Boolean, default=False)  # True if sent by customer, False if sent by accountant
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"))
    accountant_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    delivered = Column(Boolean, default=False)
    created_at = Column(DateTime(True), server_default=func.now())
    delivered_at = Column(DateTime(True), nullable=True)
    attachments = Column(JSON, nullable=True)  # Store file paths as JSON array
    is_invoice = Column(Boolean, default=False)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True)  # Link to invoice for payment status
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Relationships
    customer = relationship("Customer", back_populates="telegram_messages")
    accountant = relationship("User", foreign_keys=[accountant_id], back_populates="telegram_messages")
    invoice = relationship("Invoice")  # Link to invoice
    creator = relationship("User", foreign_keys=[created_by]) 