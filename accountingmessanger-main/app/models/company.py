from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.sql import func

from app.database import Base

class Company(Base):
    __tablename__ = "company"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    address = Column(String(255))
    phone = Column(String(255))
    email = Column(String(255))
    tax_id = Column(String(255))
    registration_number = Column(String(255))
    bank_account = Column(String(255))
    bank_name = Column(String(255))
    swift = Column(String(255))
    logo_path = Column(String(255))
    created_at = Column(DateTime(True), server_default=func.now())
    updated_at = Column(DateTime(True), onupdate=func.now())
    is_active = Column(Boolean, default=True)
    demo_session_id = Column(String(255), nullable=True, index=True)  # For demo session isolation 