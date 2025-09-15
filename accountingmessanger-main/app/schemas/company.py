from datetime import datetime
from typing import Optional
from pydantic import BaseModel, validator

class CompanyBase(BaseModel):
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    tax_id: Optional[str] = None
    registration_number: Optional[str] = None
    bank_account: Optional[str] = None
    bank_name: Optional[str] = None
    swift: Optional[str] = None
    logo_path: Optional[str] = None

class CompanyCreate(CompanyBase):
    pass

class CompanyUpdate(CompanyBase):
    pass

class Company(CompanyBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_active: bool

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
        from_attributes = True 