from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
    verify_refresh_token,
    revoke_refresh_token,
    revoke_all_user_tokens,
)
from app.core.security.tokens import create_access_token, get_or_create_refresh_token, create_refresh_token
from app.database import get_db
from app.models.user import User, Role, RoleEnum
from app.schemas.user import Token, TokenRefresh, UserCreate, User as UserSchema

router = APIRouter()

# Demo user constants
DEMO_PASSWORD = "DemoAdmin123!"  # Strong password for demo users


@router.post("/register", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
def register_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
) -> Any:
    """
    Register a new user.
    """
    # Check if user with this username or email already exists
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered",
        )
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    
    # Create new user with hashed password
    current_time = datetime.utcnow()
    user = User(
        username=user_in.username,
        email=user_in.email,
        telegram_nickname=user_in.telegram_nickname,
        hashed_password=get_password_hash(user_in.password),
        created_at=current_time,
        updated_at=current_time,
    )
    
    # Assign default accountant role
    accountant_role = db.query(Role).filter(Role.name == RoleEnum.ACCOUNTANT).first()
    if accountant_role:
        user.roles.append(accountant_role)
    
    # Save to database
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user


@router.post("/login", response_model=Token)
def login(
    db: Session = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends(),
) -> Any:
    """
    Authenticate a user with username and password.
    Return JWT access token, refresh token, and user information.
    """
    # Find user by username
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify password
    if not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    
    # Update last login timestamp
    user.last_login = datetime.utcnow()
    db.commit()
    db.refresh(user)
    
    # Generate tokens - use existing refresh token if available
    access_token = create_access_token(subject=str(user.id))
    refresh_token = get_or_create_refresh_token(db=db, user_id=user.id)
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
    }


@router.post("/refresh-token", response_model=Token)
def refresh_access_token(
    token_data: TokenRefresh,
    db: Session = Depends(get_db),
) -> Any:
    """
    Refresh access token using a valid refresh token.
    """
    # Verify refresh token
    token = verify_refresh_token(db=db, token=token_data.refresh_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user exists and is active
    user = token.user
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User inactive or deleted",
        )
    
    # Generate new access token but keep the same refresh token
    access_token = create_access_token(subject=str(user.id))
    
    return {
        "access_token": access_token,
        "refresh_token": token_data.refresh_token,
        "token_type": "bearer",
        "user": user,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token_data: TokenRefresh,
    db: Session = Depends(get_db),
) -> None:
    """
    Logout user by revoking the refresh token.
    """
    revoke_refresh_token(db=db, token=token_data.refresh_token)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """
    Logout from all devices by revoking all refresh tokens for the user.
    """
    revoke_all_user_tokens(db=db, user_id=current_user.id) 


@router.post("/demo-login", response_model=Token)
def demo_login(request: Request, db: Session = Depends(get_db)) -> Any:
    try:
        data = request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    except Exception:
        data = {}
    import asyncio
    if asyncio.iscoroutine(data):
        data = asyncio.run(data)
    uuid = data.get("uuid") if isinstance(data, dict) else None
    if uuid:
        DEMO_USERNAME = f"demo_admin_{uuid}"
        DEMO_EMAIL = f"demo_{uuid}@demo.com"
    else:
        DEMO_USERNAME = "demo_admin"
        DEMO_EMAIL = "demo@demo.com"
    
    # Check if demo user already exists
    demo_user = db.query(User).filter(User.username == DEMO_USERNAME).first()
    
    if not demo_user:
        # Get admin role
        admin_role = db.query(Role).filter(Role.name == RoleEnum.ADMIN).first()
        if not admin_role:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Admin role not found. Please run database initialization."
            )
        
        # Create demo user
        current_time = datetime.utcnow()
        demo_user = User(
            username=DEMO_USERNAME,
            email=DEMO_EMAIL,
            first_name="Demo",
            last_name="Admin",
            hashed_password=get_password_hash(DEMO_PASSWORD),
            is_active=True,
            created_at=current_time,
            updated_at=current_time,
            demo_session_id=uuid  # Set the demo session ID
        )
        demo_user.roles.append(admin_role)
        db.add(demo_user)
        db.commit()
        db.refresh(demo_user)
        
        # Create session-specific company record
        from app.models.company import Company
        company = Company(
            name="Demo Company",
            address="Demo Address",
            phone="+1234567890",
            email="demo@company.com",
            tax_id="DEMO123456",
            registration_number="DEMO789",
            bank_account="1234567890",
            bank_name="Demo Bank",
            swift="DEMOBBXX",
            is_active=True,
            created_at=current_time,
            updated_at=current_time,
            demo_session_id=uuid  # Set the demo session ID
        )
        db.add(company)
        db.commit()
    else:
        # Ensure existing demo user has admin role
        admin_role = db.query(Role).filter(Role.name == RoleEnum.ADMIN).first()
        if admin_role and admin_role not in demo_user.roles:
            demo_user.roles.append(admin_role)
            db.commit()
            db.refresh(demo_user)
    
    # Generate tokens
    access_token = create_access_token(subject=demo_user.id)
    refresh_token = create_refresh_token(db, demo_user.id)
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": demo_user
    } 