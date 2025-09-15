from datetime import datetime
from typing import List

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Table
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base

# Many-to-many relationship table between customers and accountants
customer_accountants = Table(
    "customer_accountants",
    Base.metadata,
    Column("customer_id", Integer, ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class Customer(Base):
    """Customer model for storing client information."""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), index=True, nullable=False)
    email = Column(String(255), index=True, nullable=True)
    phone = Column(String(255), nullable=True)
    company_name = Column(String(255), nullable=True)
    telegram_username = Column(String(255), nullable=True)
    telegram_bot_token = Column(String(255), unique=True, index=True, nullable=True)
    telegram_linked = Column(Boolean, default=False)
    telegram_chat_id = Column(String(255), nullable=True)
    tax_id = Column(String(255), nullable=True)
    registration_number = Column(String(255), nullable=True)
    address = Column(String(255), nullable=True)
    notes = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Relationships
    accountants = relationship("User", secondary=customer_accountants, back_populates="assigned_customers")
    telegram_messages = relationship("TelegramMessage", back_populates="customer")
    invoices = relationship("Invoice", back_populates="customer", cascade="all, delete-orphan")
    creator = relationship("User", foreign_keys=[created_by])
    
    def __str__(self) -> str:
        return f"{self.name} ({self.company_name or 'Individual'})" 