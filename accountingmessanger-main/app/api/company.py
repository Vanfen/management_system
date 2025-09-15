from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.database import get_db
from app.models.company import Company
from app.schemas.company import Company as CompanySchema, CompanyCreate, CompanyUpdate

router = APIRouter()

@router.get("/info", response_model=CompanySchema)
def get_company_info(
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_admin)  # Only admin can access
) -> Any:
    """
    Get company information.
    """
    query = db.query(Company)
    
    # Filter by demo session for demo users
    if hasattr(current_user, 'is_demo_user') and current_user.is_demo_user:
        query = query.filter(Company.demo_session_id == current_user.demo_session_id)
    
    company = query.first()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company information not found"
        )
    return company

@router.post("", response_model=CompanySchema, status_code=status.HTTP_201_CREATED)
def create_company(
    company_in: CompanyCreate,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_admin)  # Only admin can access
) -> Any:
    """
    Create company information.
    """
    # Check if company info already exists for this session
    query = db.query(Company)
    if hasattr(current_user, 'is_demo_user') and current_user.is_demo_user:
        query = query.filter(Company.demo_session_id == current_user.demo_session_id)
    else:
        query = query.filter(Company.demo_session_id.is_(None))
    
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Company information already exists"
        )
    
    company_data = company_in.dict()
    
    # Set timestamps
    current_time = datetime.utcnow()
    company_data['created_at'] = current_time
    company_data['updated_at'] = current_time
    
    # Set demo session ID for demo users
    if hasattr(current_user, 'is_demo_user') and current_user.is_demo_user:
        company_data['demo_session_id'] = current_user.demo_session_id
    
    company = Company(**company_data)
    db.add(company)
    db.commit()
    db.refresh(company)
    return company

@router.put("", response_model=CompanySchema)
def update_company(
    company_in: CompanyUpdate,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_admin)  # Only admin can access
) -> Any:
    """
    Update company information.
    """
    query = db.query(Company)
    
    # Filter by demo session for demo users
    if hasattr(current_user, 'is_demo_user') and current_user.is_demo_user:
        query = query.filter(Company.demo_session_id == current_user.demo_session_id)
    else:
        query = query.filter(Company.demo_session_id.is_(None))
    
    company = query.first()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company information not found"
        )
    
    for field, value in company_in.dict(exclude_unset=True).items():
        setattr(company, field, value)
    
    db.add(company)
    db.commit()
    db.refresh(company)
    return company 