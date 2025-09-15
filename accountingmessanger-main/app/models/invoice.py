from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from app.database import Base

class InvoiceStatus(str, enum.Enum):
    DRAFT = "draft"
    SENT = "sent"
    PAID = "paid"
    CANCELLED = "cancelled"

class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    invoice_number = Column(String(255), index=True, nullable=False)
    issue_date = Column(DateTime(True), nullable=False)
    due_date = Column(DateTime(True), nullable=False)
    items = Column(JSON, nullable=False)  # Store items as JSON
    notes = Column(String(255), nullable=True)
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.DRAFT)
    currency = Column(String(255), default="USD")
    discount = Column(Float, default=0.0)
    total_amount = Column(Float, nullable=False)
    tax_amount = Column(Float, nullable=False)
    final_amount = Column(Float, nullable=False)
    attachments = Column(JSON, default=[])  # Store attachment paths as JSON
    created_at = Column(DateTime(True), server_default=func.now())
    updated_at = Column(DateTime(True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    customer = relationship("Customer", back_populates="invoices")
    creator = relationship("User", foreign_keys=[created_by])

    def calculate_totals(self):
        """Calculate total, tax, and final amounts based on items"""
        total = 0.0
        tax = 0.0
        
        for item in self.items:
            item_total = item['quantity'] * item['unit_price']
            total += item_total
            tax += item_total * (item.get('tax_rate', 0.0) / 100)
        
        self.total_amount = total
        self.tax_amount = tax
        self.final_amount = (total + tax) * (1 - self.discount / 100) 