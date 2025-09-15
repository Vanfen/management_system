import logging
from typing import Optional

from sqlalchemy import inspect, create_engine
from sqlalchemy.orm import Session, sessionmaker
from datetime import datetime

from app.config import settings
from app.core.security import get_password_hash
from app.database import Base, engine, SessionLocal
from app.models.user import User, Role, RoleEnum
from app.models.customer import Customer
from app.models.invoice import Invoice
from app.models.telegram import TelegramMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_role(db: Session, name: str, description: Optional[str] = None) -> Role:
    """Create a role if it doesn't exist."""
    role = db.query(Role).filter(Role.name == name).first()
    if not role:
        role = Role(name=name, description=description)
        db.add(role)
        db.commit()
        db.refresh(role)
        logger.info(f"Created role: {name}")
    return role


def create_admin_user(db: Session) -> None:
    """Create admin user if it doesn't exist."""
    # Check if admin user exists
    admin = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
    if not admin:
        # Create admin role
        admin_role = create_role(
            db, 
            name=RoleEnum.ADMIN, 
            description="Administrator with full access"
        )
        
        # Create admin user
        current_time = datetime.utcnow()
        admin = User(
            username=settings.ADMIN_USERNAME,
            email=settings.ADMIN_EMAIL,
            hashed_password=get_password_hash(settings.ADMIN_PASSWORD),
            is_active=True,
            created_at=current_time,
            updated_at=current_time,
        )
        admin.roles.append(admin_role)
        
        db.add(admin)
        db.commit()
        db.refresh(admin)
        logger.info(f"Created admin user: {settings.ADMIN_USERNAME}")


def create_accountant_role(db: Session) -> None:
    """Create accountant role if it doesn't exist."""
    create_role(
        db, 
        name=RoleEnum.ACCOUNTANT, 
        description="Accountant with access to financial information"
    )


def init_db(force_recreate: bool = False) -> None:
    """Initialize the database with required data."""
    db = SessionLocal()
    try:
        # Check if tables exist
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        # Check for schema changes by looking for new columns in User model
        if "users" in tables and not force_recreate:
            # Check if the new columns exist
            columns = [col["name"] for col in inspector.get_columns("users")]
            if "first_name" not in columns or "last_name" not in columns:
                logger.info("Schema changes detected in User model. Dropping and recreating tables...")
                force_recreate = True
        
        # Check for new Customer table
        if "customers" not in tables and not force_recreate:
            logger.info("New Customer table detected. Recreating database...")
            force_recreate = True
        
        # Check for new TelegramMessage table
        if "telegram_messages" not in tables and not force_recreate:
            logger.info("New TelegramMessage table detected. Recreating database...")
            force_recreate = True
        
        # Check for new Company table
        if "company" not in tables and not force_recreate:
            logger.info("New Company table detected. Recreating database...")
            force_recreate = True
        
        # Check for schema changes in TelegramMessage model
        if "telegram_messages" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("telegram_messages")]
            if "is_invoice" not in columns or "invoice_id" not in columns:
                logger.info("Schema changes detected in TelegramMessage model. Dropping and recreating tables...")
                force_recreate = True
        
        # Check for new created_by columns
        if "customers" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("customers")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in Customer model. Recreating database...")
                force_recreate = True
        
        if "invoices" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("invoices")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in Invoice model. Recreating database...")
                force_recreate = True
        
        if "telegram_messages" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("telegram_messages")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in TelegramMessage model. Recreating database...")
                force_recreate = True
        
        # Check for schema changes that require recreation
        if "customers" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("customers")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in Customer model. Recreating database...")
                force_recreate = True
        
        if "invoices" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("invoices")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in Invoice model. Recreating database...")
                force_recreate = True
        
        if "telegram_messages" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("telegram_messages")]
            if "created_by" not in columns:
                logger.info("New created_by column detected in TelegramMessage model. Recreating database...")
                force_recreate = True
        
        if "users" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("users")]
            if "demo_session_id" not in columns:
                logger.info("New demo_session_id column detected in User model. Recreating database...")
                force_recreate = True
        
        if "company" in tables and not force_recreate:
            columns = [col["name"] for col in inspector.get_columns("company")]
            if "demo_session_id" not in columns:
                logger.info("New demo_session_id column detected in Company model. Recreating database...")
                force_recreate = True
        
        # Recreate tables if needed
        if force_recreate:
            logger.info("Dropping all tables...")
            Base.metadata.drop_all(bind=engine)
            tables = []
        
        # Create tables if not exist
        if not all(table in tables for table in ["users", "roles", "user_roles", "refresh_tokens", "customers", "customer_accountants", "telegram_messages", "invoices", "company"]):
            logger.info("Creating database tables...")
            Base.metadata.create_all(bind=engine)
        
        # Create roles
        create_accountant_role(db)
        create_role(db, name=RoleEnum.ADMIN, description="Administrator with full access")
        
        # Create admin user
        #create_admin_user(db)
        
        # Run migration to add created_by fields to existing data
        try:
            # Only run migration if there's existing data
            customer_count = db.query(Customer).count()
            if customer_count > 0:
                migrate_add_created_by_fields(db)
            else:
                logger.info("No existing data found, skipping migration")
        except Exception as e:
            logger.warning(f"Migration failed: {e}")
        
        logger.info("Database initialization complete")
    finally:
        db.close()


def migrate_add_created_by_fields(db: Session):
    """
    Migrate existing data to add created_by fields.
    This function should be called after the initial database setup.
    """
    from app.models.customer import Customer
    from app.models.invoice import Invoice
    from app.models.telegram import TelegramMessage
    
    # Get the first admin user (or create one if none exists)
    admin_user = db.query(User).join(User.roles).filter(Role.name == RoleEnum.ADMIN).first()
    if not admin_user:
        # Create a default admin user for migration
        current_time = datetime.utcnow()
        admin_user = User(
            username="migration_admin",
            email="migration@admin.com",
            hashed_password=get_password_hash("MigrationAdmin123!"),
            is_active=True,
            created_at=current_time,
            updated_at=current_time,
        )
        admin_role = db.query(Role).filter(Role.name == RoleEnum.ADMIN).first()
        if admin_role:
            admin_user.roles.append(admin_role)
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
    
    # Update existing customers without created_by
    customers_without_creator = db.query(Customer).filter(Customer.created_by.is_(None)).all()
    for customer in customers_without_creator:
        customer.created_by = admin_user.id
    
    # Update existing invoices without created_by
    invoices_without_creator = db.query(Invoice).filter(Invoice.created_by.is_(None)).all()
    for invoice in invoices_without_creator:
        invoice.created_by = admin_user.id
    
    # Update existing telegram messages without created_by
    messages_without_creator = db.query(TelegramMessage).filter(TelegramMessage.created_by.is_(None)).all()
    for message in messages_without_creator:
        message.created_by = admin_user.id
    
    db.commit()
    print(f"Migration completed: Updated {len(customers_without_creator)} customers, {len(invoices_without_creator)} invoices, {len(messages_without_creator)} messages")


if __name__ == "__main__":
    logger.info("Initializing database...")
    init_db(force_recreate=True) 