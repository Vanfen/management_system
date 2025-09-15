from datetime import datetime
from typing import Any, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_current_user
from app.core.security import get_password_hash, verify_password
from app.database import get_db
from app.models.user import User, Role, RoleEnum
from app.schemas.user import User as UserSchema, UserUpdate, UserPasswordChange, UserCreate

router = APIRouter()


@router.get("/me", response_model=UserSchema)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Get current user information.
    """
    return current_user


@router.put("/me", response_model=UserSchema)
def update_current_user(
    user_in: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Any:
    """
    Update current user information.
    """
    # Check if username is taken
    if user_in.username and user_in.username != current_user.username:
        if db.query(User).filter(User.username == user_in.username).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken",
            )
    
    # Check if email is taken
    if user_in.email and user_in.email != current_user.email:
        if db.query(User).filter(User.email == user_in.email).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )
    
    # Update attributes
    for field in user_in.dict(exclude_unset=True):
        setattr(current_user, field, getattr(user_in, field))
    
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    
    return current_user


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    password_data: UserPasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """
    Change current user's password.
    """
    # Verify current password
    if not verify_password(password_data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect password",
        )
    
    # Set new password
    current_user.hashed_password = get_password_hash(password_data.new_password)
    db.add(current_user)
    db.commit()


@router.post("", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: UserCreate,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Create a new user (admin only).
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
    
    # Create new user
    current_time = datetime.utcnow()
    user = User(
        username=user_in.username,
        email=user_in.email,
        first_name=user_in.first_name,
        last_name=user_in.last_name,
        telegram_nickname=user_in.telegram_nickname,
        hashed_password=get_password_hash(user_in.password),
        is_active=user_in.is_active,
        created_at=current_time,
        updated_at=current_time,
    )
    
    # Set demo session ID for demo users
    if current_user.is_demo_user:
        user.demo_session_id = current_user.demo_session_id
    
    # Assign roles based on input
    for role_name in user_in.role_names:
        role = db.query(Role).filter(Role.name == role_name).first()
        if role:
            user.roles.append(role)
    
    # If no valid roles were found, assign the default accountant role
    if not user.roles:
        accountant_role = db.query(Role).filter(Role.name == RoleEnum.ACCOUNTANT).first()
        if accountant_role:
            user.roles.append(accountant_role)
    
    # Save to database
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user


@router.get("", response_model=List[UserSchema])
def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Retrieve users (admin only).
    """
    query = db.query(User)
    
    # Filter by demo session for demo users
    if current_user.is_demo_user:
        query = query.filter(User.demo_session_id == current_user.demo_session_id)
    
    users = query.offset(skip).limit(limit).all()
    return users


@router.get("/{user_id}", response_model=UserSchema)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Get a specific user by ID (admin only).
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Demo users can only access users from their own session
    if current_user.is_demo_user and user.demo_session_id != current_user.demo_session_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to access this user"
        )
    
    return user


@router.put("/{user_id}", response_model=UserSchema)
def update_user(
    user_id: int,
    user_in: UserUpdate,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Update a user (admin only).
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Demo users can only update users from their own session
    if current_user.is_demo_user and user.demo_session_id != current_user.demo_session_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to update this user"
        )
    
    # Check if username is taken
    if user_in.username and user_in.username != user.username:
        if db.query(User).filter(User.username == user_in.username).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken",
            )
    
    # Check if email is taken
    if user_in.email and user_in.email != user.email:
        if db.query(User).filter(User.email == user_in.email).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )
    
    # Update user roles if provided
    if user_in.role_names is not None:
        # Clear current roles
        user.roles = []
        
        # Assign new roles
        for role_name in user_in.role_names:
            role = db.query(Role).filter(Role.name == role_name).first()
            if role:
                user.roles.append(role)
        
        # If no valid roles were found, assign the default accountant role
        if not user.roles:
            accountant_role = db.query(Role).filter(Role.name == RoleEnum.ACCOUNTANT).first()
            if accountant_role:
                user.roles.append(accountant_role)
    
    # Update other attributes
    update_data = user_in.dict(exclude={"role_names"}, exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> None:
    """
    Delete a user (admin only).
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Demo users can only delete users from their own session
    if current_user.is_demo_user and user.demo_session_id != current_user.demo_session_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to delete this user"
        )
    
    # Prevent deleting your own account
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete own user account",
        )
    
    db.delete(user)
    db.commit()


@router.get("/roles/all", response_model=List[str])
def list_available_roles(
    _: User = Depends(get_current_admin),
) -> Any:
    """
    List all available roles (admin only).
    """
    return [role.value for role in RoleEnum]


@router.put("/{user_id}/role/{role_name}", response_model=UserSchema)
def assign_role(
    user_id: int,
    role_name: RoleEnum,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Assign a role to a user (admin only).
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role {role_name} not found",
        )
    
    # Check if user already has this role
    if role in user.roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User already has role {role_name}",
        )
    
    user.roles.append(role)
    db.commit()
    db.refresh(user)
    
    return user


@router.delete("/{user_id}/role/{role_name}", response_model=UserSchema)
def remove_role(
    user_id: int,
    role_name: RoleEnum,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Any:
    """
    Remove a role from a user (admin only).
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role {role_name} not found",
        )
    
    # Check if user has this role
    if role not in user.roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User does not have role {role_name}",
        )
    
    user.roles.remove(role)
    db.commit()
    db.refresh(user)
    
    return user 