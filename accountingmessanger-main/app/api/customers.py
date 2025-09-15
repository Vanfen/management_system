from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_current_accountant, get_current_user
from app.database import get_db
from app.models.customer import Customer
from app.models.user import User
from app.schemas.customer import Customer as CustomerSchema, CustomerCreate, CustomerUpdate
from app.api.utils.token_generator import generate_unique_telegram_token

router = APIRouter()


@router.post("", response_model=CustomerSchema, status_code=status.HTTP_201_CREATED)
def create_customer(
    customer_in: CustomerCreate,
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Create a new customer.
    Both admin and accountant can create customers.
    Demo users are restricted to creating only one customer to prevent DDoS attacks.
    """
    # Check if demo user is trying to create more than one customer
    if current_user.is_demo_user:
        existing_customer_count = db.query(Customer).filter(
            Customer.created_by == current_user.id
        ).count()
        
        if existing_customer_count >= 1:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo users are limited to creating only one customer profile to prevent database storage abuse. Please contact support for additional customers."
            )
    
    # Create new customer
    current_time = datetime.utcnow()
    customer = Customer(
        name=customer_in.name,
        email=customer_in.email,
        phone=customer_in.phone,
        company_name=customer_in.company_name,
        telegram_username=customer_in.telegram_username,
        tax_id=customer_in.tax_id,
        registration_number=customer_in.registration_number,
        address=customer_in.address,
        notes=customer_in.notes,
        created_at=current_time,
        updated_at=current_time,
        is_active=customer_in.is_active,
        created_by=current_user.id,
    )
    
    # Generate a unique telegram token for this customer
    customer.telegram_bot_token = generate_unique_telegram_token(db)
    
    # If user is admin and accountant IDs are provided, assign those accountants
    if current_user.is_admin and customer_in.accountant_ids:
        for accountant_id in customer_in.accountant_ids:
            accountant = db.query(User).filter(User.id == accountant_id).first()
            if accountant and accountant.is_accountant:
                customer.accountants.append(accountant)
    
    # If no accountants assigned and user is an accountant (or admin), assign self
    if not customer.accountants:
        customer.accountants.append(current_user)
    
    # Save to database
    db.add(customer)
    db.commit()
    db.refresh(customer)
    
    return customer


@router.get("", response_model=List[CustomerSchema])
def list_customers(
    skip: int = 0,
    limit: int = 100,
    name: Optional[str] = None,
    company: Optional[str] = None,
    is_active: Optional[bool] = Query(None),
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Retrieve customers with filtering.
    Admin sees all customers, accountants see only assigned customers.
    Demo users see only their own created customers.
    """
    query = db.query(Customer)
    
    # Apply filters
    if name:
        query = query.filter(Customer.name.ilike(f"%{name}%"))
    if company:
        query = query.filter(Customer.company_name.ilike(f"%{company}%"))
    if is_active is not None:
        query = query.filter(Customer.is_active == is_active)
    
    # Filter by access level
    if current_user.username.startswith('demo_admin_'):
        # Demo users see only their own created customers
        query = query.filter(Customer.created_by == current_user.id)
    elif not current_user.is_admin:
        # Regular accountants see only their assigned customers
        query = query.filter(Customer.accountants.any(User.id == current_user.id))
    # Admins see all customers (no additional filter)
    
    # Apply pagination
    customers = query.order_by(Customer.name).offset(skip).limit(limit).all()
    return customers


@router.get("/{customer_id}", response_model=CustomerSchema)
def get_customer(
    customer_id: int,
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Get a specific customer by ID.
    Admin can see any customer, accountant can see only assigned customers.
    Demo users can see only customers they created.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )
    
    # Check permissions
    if current_user.username.startswith('demo_admin_'):
        # Demo users can only see customers they created
        if customer.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this customer",
            )
    elif not current_user.is_admin and current_user.id not in [a.id for a in customer.accountants]:
        # Regular accountants can only see assigned customers
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to access this customer",
        )
    
    return customer


@router.put("/{customer_id}", response_model=CustomerSchema)
def update_customer(
    customer_id: int,
    customer_in: CustomerUpdate,
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Update a customer.
    Admin can update any customer, accountant can update only assigned customers.
    Only admin can change accountant assignments.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )
    
    # Check permissions
    if not current_user.is_admin and current_user.id not in [a.id for a in customer.accountants]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to update this customer",
        )
    
    # Update accountant assignments (admin only)
    if current_user.is_admin and customer_in.accountant_ids is not None:
        # Clear current accountants
        customer.accountants = []
        
        # Assign new accountants
        for accountant_id in customer_in.accountant_ids:
            accountant = db.query(User).filter(User.id == accountant_id).first()
            if accountant and (accountant.is_accountant or accountant.is_admin):
                customer.accountants.append(accountant)
        
        # Ensure at least one accountant is assigned
        if not customer.accountants:
            customer.accountants.append(current_user)
    
    # Update other attributes
    update_data = customer_in.dict(exclude={"accountant_ids"}, exclude_unset=True)
    for field, value in update_data.items():
        setattr(customer, field, value)
    
    db.add(customer)
    db.commit()
    db.refresh(customer)
    
    return customer


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(
    customer_id: int,
    current_user: User = Depends(get_current_admin),  # Only admin can delete
    db: Session = Depends(get_db),
) -> None:
    """
    Delete a customer (admin only).
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )
    
    db.delete(customer)
    db.commit()


@router.get("/accountants/list", response_model=List[dict])
def list_accountants(
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Get a list of accountants for assigning to customers.
    """
    query = db.query(User).filter(User.is_active == True)
    
    # Filter by demo session for demo users
    if current_user.is_demo_user:
        query = query.filter(User.demo_session_id == current_user.demo_session_id)
    
    # Filter users who are accountants (or admins, they can be assigned too)
    accountants = []
    for user in query.all():
        if user.is_accountant or user.is_admin:
            display_name = f"{user.first_name} {user.last_name}" if user.first_name and user.last_name else user.username
            accountants.append({
                "id": user.id,
                "username": user.username,
                "display_name": display_name, 
                "email": user.email
            })
    
    return accountants


@router.post("/{customer_id}/regenerate-token", response_model=CustomerSchema)
def regenerate_telegram_token(
    customer_id: int,
    current_user: User = Depends(get_current_accountant),
    db: Session = Depends(get_db),
) -> Any:
    """
    Regenerate telegram bot token for a customer.
    Only accessible to admin and accountant roles.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )
    
    # Check permissions
    if not current_user.is_admin and current_user.id not in [a.id for a in customer.accountants]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to update this customer",
        )
    
    # Generate new unique token
    customer.telegram_bot_token = generate_unique_telegram_token(db)
    
    db.add(customer)
    db.commit()
    db.refresh(customer)
    
    return customer


@router.post("/available", response_model=List[dict])
async def get_available_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get list of customers available to the current user.
    Admin sees all customers, accountants see only assigned customers.
    """
    print(current_user)
    if not current_user.is_accountant and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only accountants can access this endpoint"
        )
    
    # Base query for active customers
    query = db.query(Customer).filter(Customer.is_active == True)
    
    # Filter by demo session for demo users
    if current_user.is_demo_user:
        query = query.filter(Customer.created_by == current_user.id)
    # Filter by access level for regular users
    elif not current_user.is_admin:
        # Accountant sees only their assigned customers
        query = query.join(Customer.accountants).filter(User.id == current_user.id)
    
    customers = query.all()

    return [
        {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "phone": customer.phone,
            "company_name": customer.company_name,
            "tax_id": customer.tax_id,
            "registration_number": customer.registration_number,
            "address": customer.address
        }
        for customer in customers
    ] 