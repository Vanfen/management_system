from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, validator

# Base Customer Schema
class CustomerBase(BaseModel):
    """Base Customer schema with shared attributes."""
    name: str = Field(..., min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    company_name: Optional[str] = Field(None, max_length=100)
    telegram_username: Optional[str] = Field(None, max_length=50)
    telegram_linked: bool = False
    tax_id: Optional[str] = Field(None, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=200)
    notes: Optional[str] = Field(None, max_length=1000)
    is_active: bool = True


# Schema for creating a new customer
class CustomerCreate(CustomerBase):
    """Schema for customer creation."""
    accountant_ids: Optional[List[int]] = []


# Schema for updating a customer
class CustomerUpdate(BaseModel):
    """Schema for customer updates with all fields optional."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    company_name: Optional[str] = Field(None, max_length=100)
    telegram_username: Optional[str] = Field(None, max_length=50)
    telegram_linked: Optional[bool] = None
    telegram_chat_id: Optional[str] = Field(None, max_length=100)
    tax_id: Optional[str] = Field(None, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=200)
    notes: Optional[str] = Field(None, max_length=1000)
    is_active: Optional[bool] = None
    accountant_ids: Optional[List[int]] = None


# Schema for accountant response in customer data
class AccountantInfo(BaseModel):
    """Schema for accountant information in customer responses."""
    id: int
    username: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: str

    class Config:
        orm_mode = True


# Schema for customer data returned from API
class Customer(CustomerBase):
    """Schema for complete customer data returned from API."""
    id: int
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    accountants: List[AccountantInfo] = []

    @validator('created_at', 'updated_at', pre=True)
    def validate_datetime(cls, v):
        """Validate datetime fields and handle invalid MySQL datetime values."""
        if v is None:
            return v
        if isinstance(v, str):
            # Handle invalid MySQL datetime values
            if v in ('0000-00-00 00:00:00', '0000-00-00'):
                return datetime.now()
        return v

    class Config:
        orm_mode = True 