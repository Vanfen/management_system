from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, validator, root_validator

from app.core.security.password import validate_password_strength
from app.models.user import RoleEnum


# Base User Schema
class UserBase(BaseModel):
    """Base user schema with common attributes."""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    telegram_nickname: Optional[str] = Field(None, min_length=3, max_length=50)
    first_name: Optional[str] = Field(None, max_length=50)
    last_name: Optional[str] = Field(None, max_length=50)


# Schema for creating a new user
class UserCreate(UserBase):
    """Schema for user creation with password validation."""
    password: str = Field(..., min_length=8)
    is_active: bool = True
    role_names: List[str] = ["accountant"]  # Default role
    
    @validator("password")
    def validate_password(cls, v: str) -> str:
        """Validate password strength."""
        error = validate_password_strength(v)
        if error:
            raise ValueError(error)
        return v


# Schema for updating an existing user
class UserUpdate(BaseModel):
    """Schema for user updates with all fields optional."""
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    telegram_nickname: Optional[str] = Field(None, min_length=3, max_length=50)
    first_name: Optional[str] = Field(None, max_length=50)
    last_name: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    role_names: Optional[List[str]] = None


# Schema for changing a user's password
class UserPasswordChange(BaseModel):
    """Schema for password changes requiring current password."""
    current_password: str
    new_password: str = Field(..., min_length=8)
    
    @validator("new_password")
    def validate_new_password(cls, v: str) -> str:
        """Validate new password strength."""
        error = validate_password_strength(v)
        if error:
            raise ValueError(error)
        return v


# Schema for a role
class RoleSchema(BaseModel):
    """Schema for role data."""
    id: int
    name: str
    description: Optional[str] = None
    
    class Config:
        orm_mode = True


# Schema for user data returned from API
class User(UserBase):
    """Schema for complete user data returned from API."""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None
    roles: List[RoleSchema] = []

    @validator('created_at', 'updated_at', 'last_login', pre=True)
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


# Schema for user authentication
class UserLogin(BaseModel):
    """Schema for user login credentials."""
    username: str
    password: str


# Schema for token responses
class Token(BaseModel):
    """Schema for authentication token response."""
    access_token: str
    refresh_token: str
    token_type: str
    user: User


# Schema for refresh token requests
class TokenRefresh(BaseModel):
    """Schema for token refresh requests."""
    refresh_token: str 