import os
from typing import Generator, Optional

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import verify_access_token
from app.database import get_db
from app.models.user import User, RoleEnum


load_dotenv()
# Define the OAuth2 password bearer scheme for token extraction
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme)
) -> User:
    """
    Get the current authenticated user from the access token.
    
    Args:
        db: Database session dependency
        token: JWT token from Authorization header
        
    Returns:
        User: Current authenticated user
        
    Raises:
        HTTPException: If authentication fails
    """
    # Verify and decode the token
    payload = verify_access_token(token)
    print("get current user token: " + token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Extract user ID from token
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user from database
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    print("get current user user: " + str(user.id))
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current user and verify they are active.
    This is a wrapper around get_current_user for explicitness.
    
    Args:
        current_user: User from get_current_user dependency
        
    Returns:
        User: Current active user
    """
    return current_user


def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current user and verify they have admin role.
    
    Args:
        current_user: User from get_current_user dependency
        
    Returns:
        User: Current admin user
        
    Raises:
        HTTPException: If user is not an admin
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return current_user


def get_current_accountant(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current user and verify they have accountant role.
    
    Args:
        current_user: User from get_current_user dependency
        
    Returns:
        User: Current accountant user
        
    Raises:
        HTTPException: If user is not an accountant
    """
    if not current_user.is_accountant and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return current_user


def get_optional_current_user(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
) -> Optional[User]:
    """
    Get the current user if authenticated, otherwise return None.
    
    Args:
        db: Database session dependency
        token: Optional JWT token from Authorization header
        
    Returns:
        Optional[User]: Current user if authenticated, None otherwise
    """
    if not token:
        return None
        
    try:
        return get_current_user(db=db, token=token)
    except HTTPException:
        return None

# Dependency to validate API Key
def verify_api_key(request: Request):
    api_key = request.headers.get("Authorization")
    if api_key != f"Bearer {os.getenv('API_KEY', '')}":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid API Key")