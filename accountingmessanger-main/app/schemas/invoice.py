from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class InvoiceItem(BaseModel):
    description: str = Field(..., description="Description of the item")
    quantity: float = Field(..., description="Quantity of the item")
    unit_price: float = Field(..., description="Price per unit")
    tax_rate: Optional[float] = Field(0.0, description="Tax rate for the item (0-100)")

class InvoiceCreate(BaseModel):
    customer_id: int = Field(..., description="ID of the customer")
    invoice_number: str = Field(..., description="Unique invoice number")
    issue_date: datetime = Field(..., description="Date when the invoice was issued")
    due_date: datetime = Field(..., description="Due date for payment")
    items: List[InvoiceItem] = Field(..., description="List of items in the invoice")
    notes: Optional[str] = Field(None, description="Additional notes for the invoice")
    status: str = Field("draft", description="Status of the invoice (draft, sent, paid, cancelled)")
    currency: str = Field("USD", description="Currency code for the invoice")
    discount: Optional[float] = Field(0.0, description="Discount percentage (0-100)")
    attachments: Optional[List[str]] = Field([], description="List of attachment file paths")

class InvoiceSendToCustomer(BaseModel):
    invoice_id: int = Field(..., description="ID of the invoice")
    customer_id: int = Field(..., description="ID of the customer")

