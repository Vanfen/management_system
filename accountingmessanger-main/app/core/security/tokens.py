import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from jose import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User, RefreshToken


def create_access_token(subject: str, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a new JWT access token.
    
    Args:
        subject: Subject for the token (typically user ID)
        expires_delta: Optional custom expiration time
        
    Returns:
        str: Encoded JWT token
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {"exp": expire, "sub": str(subject), "type": "access"}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def get_or_create_refresh_token(db: Session, user_id: int) -> str:
    """
    Get an existing valid refresh token or create a new one.
    
    Args:
        db: Database session
        user_id: User ID for whom to create/get the token
        
    Returns:
        str: The refresh token string
    """
    # Check for existing unexpired tokens
    now = datetime.utcnow()
    valid_token = db.query(RefreshToken).filter(
        RefreshToken.user_id == user_id,
        RefreshToken.expires_at > now,
        RefreshToken.revoked == False
    ).first()
    
    # If there's a valid token, return it
    if valid_token:
        return valid_token.token
        
    # Otherwise, create a new one
    return create_refresh_token(db, user_id)


def create_refresh_token(db: Session, user_id: int) -> str:
    """
    Create a new refresh token and store it in the database.
    
    Args:
        db: Database session
        user_id: User ID for whom to create the token
        
    Returns:
        str: The refresh token string
    """
    # Clean up old expired tokens
    cleanup_expired_tokens(db, user_id)
    
    # Generate a unique token
    token_str = str(uuid.uuid4())
    
    # Set expiration date
    expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    expires_at = datetime.utcnow() + expires_delta
    
    # Create token model
    current_time = datetime.utcnow()
    db_token = RefreshToken(
        token=token_str,
        expires_at=expires_at,
        user_id=user_id,
        created_at=current_time
    )
    
    # Save to database
    db.add(db_token)
    db.commit()
    db.refresh(db_token)
    
    return token_str


def cleanup_expired_tokens(db: Session, user_id: int) -> None:
    """
    Delete expired refresh tokens for a user.
    
    Args:
        db: Database session
        user_id: User ID whose tokens should be cleaned up
    """
    now = datetime.utcnow()
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user_id,
        (RefreshToken.expires_at < now) | (RefreshToken.revoked == True)
    ).delete(synchronize_session=False)
    db.commit()


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Verify and decode a JWT access token.
    
    Args:
        token: Access token to verify
        
    Returns:
        Optional[Dict[str, Any]]: Decoded payload if valid, None otherwise
    """
    try:
        payload = jwt.decode(
            token, 
            settings.SECRET_KEY, 
            algorithms=[settings.ALGORITHM]
        )
        
        # Check token type to prevent using refresh tokens as access tokens
        if payload.get("type") != "access":
            return None
            
        return payload
    except Exception as e:
        print(e)
        return None


def verify_refresh_token(db: Session, token: str) -> Optional[RefreshToken]:
    """
    Verify a refresh token against the database.
    
    Args:
        db: Database session
        token: Refresh token string
        
    Returns:
        Optional[RefreshToken]: Token model if valid, None otherwise
    """
    db_token = db.query(RefreshToken).filter(RefreshToken.token == token).first()
    
    if not db_token or db_token.is_expired:
        return None
        
    return db_token


def revoke_refresh_token(db: Session, token: str) -> bool:
    """
    Revoke a refresh token.
    
    Args:
        db: Database session
        token: Refresh token string
        
    Returns:
        bool: True if successful, False if token not found
    """
    db_token = db.query(RefreshToken).filter(RefreshToken.token == token).first()
    
    if not db_token:
        return False
        
    db_token.revoked = True
    db.commit()
    return True


def revoke_all_user_tokens(db: Session, user_id: int) -> None:
    """
    Revoke all refresh tokens for a user.
    
    Args:
        db: Database session
        user_id: User ID whose tokens should be revoked
    """
    db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update(
        {"revoked": True}
    )
    db.commit()


def get_user_from_token(token: str, db: Session) -> Optional[User]:
    """
    Get a user from an access token.
    
    Args:
        token: JWT access token
        db: Database session
        
    Returns:
        Optional[User]: User if token is valid, None otherwise
    """
    payload = verify_access_token(token)
    if not payload:
        return None
    
    user_id = payload.get("sub")
    if not user_id:
        return None
    
    user = db.query(User).filter(User.id == user_id).first()
    return user 