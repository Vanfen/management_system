from typing import Optional

from passlib.context import CryptContext

# Create password context with bcrypt scheme
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against a hashed password.
    
    Args:
        plain_password: The plain text password
        hashed_password: The hashed password to compare against
        
    Returns:
        bool: True if the password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password to hash
        
    Returns:
        str: Hashed password
    """
    return pwd_context.hash(password)


def validate_password_strength(password: str) -> Optional[str]:
    """
    Validate password strength with common rules.
    
    Args:
        password: Password to validate
        
    Returns:
        Optional[str]: Error message if validation fails, None if valid
    """
    # Check minimum length
    if len(password) < 8:
        return "Password must be at least 8 characters long"
    
    # Check for at least one uppercase letter
    if not any(c.isupper() for c in password):
        return "Password must contain at least one uppercase letter"
    
    # Check for at least one lowercase letter
    if not any(c.islower() for c in password):
        return "Password must contain at least one lowercase letter"
    
    # Check for at least one digit
    if not any(c.isdigit() for c in password):
        return "Password must contain at least one digit"
    
    # Check for at least one special character
    special_chars = "!@#$%^&*()-_=+[]{}|;:'\",.<>/?"
    if not any(c in special_chars for c in password):
        return "Password must contain at least one special character"
    
    return None 