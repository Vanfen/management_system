import enum
from datetime import datetime
from time import timezone
from typing import Optional, List

from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Enum, Table
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


# Many-to-many relationship table between users and roles
user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)


class RoleEnum(str, enum.Enum):
    """Predefined role types."""
    ADMIN = "admin"
    ACCOUNTANT = "accountant"


class Role(Base):
    """Role model for RBAC."""
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(String(255), nullable=True)
    
    # Relationships
    users = relationship("User", secondary=user_roles, back_populates="roles")

    def __str__(self) -> str:
        return self.name


class User(Base):
    """User model with authentication and profile information."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    telegram_nickname = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_login = Column(DateTime(True), nullable=True)
    demo_session_id = Column(String(255), nullable=True, index=True)  # For demo session isolation
    
    # Relationships
    roles = relationship("Role", secondary=user_roles, back_populates="users")
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    assigned_customers = relationship("Customer", secondary="customer_accountants", back_populates="accountants")
    telegram_messages = relationship("TelegramMessage", foreign_keys="[TelegramMessage.accountant_id]", back_populates="accountant")

    def __str__(self) -> str:
        return f"{self.username} ({self.email})"
    
    @property
    def is_admin(self) -> bool:
        """Check if user has admin role."""
        return any(role.name == RoleEnum.ADMIN for role in self.roles)
    
    @property
    def is_accountant(self) -> bool:
        """Check if user has accountant role."""
        return any(role.name == RoleEnum.ACCOUNTANT for role in self.roles)
    
    @property
    def is_demo_user(self) -> bool:
        """Check if user is a demo user."""
        return self.demo_session_id is not None


class RefreshToken(Base):
    """Storage for refresh tokens with expiration management."""
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(255), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(True), nullable=False)
    created_at = Column(DateTime(True), server_default=func.now(), nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="refresh_tokens")

    @property
    def is_expired(self) -> bool:
        """Check if token is expired."""
        return self.expires_at < datetime.now(timezone.utc) or self.revoked
    
    def __str__(self) -> str:
        return f"Token for {self.user.username} (expires: {self.expires_at})" 