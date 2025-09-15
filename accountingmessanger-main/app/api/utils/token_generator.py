import secrets
import string
from sqlalchemy.orm import Session
from app.models.customer import Customer

def generate_telegram_token(length=24):
    """
    Generate a random token for telegram bot connection
    Format: xxxxxx-xxxxxx-xxxxxx (where x is a letter or digit)
    """
    chars = string.ascii_lowercase + string.digits
    # Generate three groups of 8 characters
    group1 = ''.join(secrets.choice(chars) for _ in range(6))
    group2 = ''.join(secrets.choice(chars) for _ in range(6))
    group3 = ''.join(secrets.choice(chars) for _ in range(6))
    
    # Join with dashes
    return f"{group1}-{group2}-{group3}"

def generate_unique_telegram_token(db: Session):
    """Generate a unique token that doesn't exist in the database"""
    while True:
        token = generate_telegram_token()
        # Check if token exists
        exists = db.query(Customer).filter(Customer.telegram_bot_token == token).first()
        if not exists:
            return token 