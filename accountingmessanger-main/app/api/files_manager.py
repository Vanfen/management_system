from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, Form, Header
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import os
import re
from typing import Optional

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.models.customer import Customer
from app.models.telegram import TelegramMessage
from app.core.security.tokens import verify_access_token, get_user_from_token
from app.schemas.file import FileRequest

router = APIRouter()

@router.post("/download", status_code=200)
async def download_file(
    file_path: str = Form(...),
    token: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """
    Download a file attachment.
    
    Args:
        file_path: Path to the file to download, relative to the uploads directory
        token: Optional access token for authentication via form
        authorization: Authorization header for JWT token
    
    Returns:
        A file response with the requested file
    """
    # Try to authenticate with token from form or authorization header
    user = None
    print("file_path: " + file_path)
    print("token: " + token)
    print("authorization: " + authorization)
    # First try the form token
    if token:
        try:
            user = get_user_from_token(token, db)
            print(f"Authenticated with form token, user ID: {user.id}")
        except Exception as e:
            print(f"Form token auth error: {e}")
            # Continue to try other auth methods
    
    # If form token failed, try authorization header
    if not user and authorization and authorization.startswith("Bearer "):
        try:
            header_token = authorization.replace("Bearer ", "")
            user = get_user_from_token(header_token, db)
            print(f"Authenticated with header token, user ID: {user.id}")
        except Exception as e:
            print(f"Header token auth error: {e}")
            # Continue with null user
    
    print(f"Requested file path: {file_path}")
    
    # Check if we have an authenticated user with proper permissions
    if not user or not (user.is_admin or user.is_accountant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    # Validate the path - ensure it's within the uploads directory
    print("file_path: " + file_path)
    if ".." in file_path or file_path.startswith('/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path"
        )
    
    # Make sure the path points to a file in uploads directory
    # Extract customer_id from the path to check permission
    try:
        path_parts = file_path.split('/')
        if path_parts[0] != "uploads":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file path"
            )
        
        # Extract customer info from the path
        # Paths are of form uploads/customer_XXX or uploads/accountant_YYY_to_customer_XXX
        customer_id = None
        print(f"Path parts: {path_parts}")
        
        # Try different parsing strategies
        for part in path_parts:
            print(f"Analyzing part: {part}")
            if part.startswith('customer_'):
                # Extract just the numeric part after "customer_"
                customer_part = part.replace('customer_', '')
                print(f"Customer part: {customer_part}")
                
                # First try a simple regex to get the numeric part
                customer_id_match = re.match(r'(\d+)', customer_part)
                if customer_id_match:
                    customer_id = int(customer_id_match.group(1))
                    print(f"Found customer ID: {customer_id}")
                    break
        
        # If primary strategy failed, try alternative approach
        if not customer_id and len(path_parts) >= 2:
            # Try to see if it's in the format uploads/customer_1/file.jpg
            # In this case, the second part should be like "customer_1"
            if path_parts[1].startswith('customer_'):
                try:
                    customer_part = path_parts[1].replace('customer_', '')
                    customer_id_match = re.match(r'(\d+)', customer_part)
                    if customer_id_match:
                        customer_id = int(customer_id_match.group(1))
                        print(f"Found customer ID using alternative approach: {customer_id}")
                except Exception as e:
                    print(f"Alternative parsing failed: {e}")
        
        if not customer_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not determine customer ID from path"
            )
        
        # Check if the current user has access to this customer
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found"
            )
        
        # Non-admin accountants can only access their assigned customers
        if not user.is_admin and customer not in user.assigned_customers:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this customer's files"
            )
    except (ValueError, IndexError) as e:
        print(f"Path parsing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path"
        )
    
    # Full path to the file
    full_path = file_path
    
    # Check if file exists
    if not os.path.exists(full_path) or not os.path.isfile(full_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found"
        )
    
    # Get file name from the path
    file_name = os.path.basename(full_path)
    
    # Return the file
    return FileResponse(
        path=full_path,
        filename=file_name,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename={file_name}"
        }
    )

@router.post("/get_file", status_code=200)
async def get_file(
    file_request: FileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Display a file attachment.
    
    Args:
        file_path: Path to the file to display, relative to the uploads directory
    
    Returns:
        A file response with the requested file
    """
    file_path = file_request.file_path
    # Validate the path - ensure it's within the uploads directory
    if ".." in file_path or file_path.startswith('/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path"
        )
    
    # Make sure the path points to a file in uploads directory
    if not file_path.startswith('uploads/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path"
        )
    
    # Check if file exists
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found"
        )
    
    # Get file name from the path
    file_name = os.path.basename(file_path) 
    
    # Return the file
    return FileResponse(
        path=file_path,
        filename=file_name,
        media_type="application/octet-stream"
    )

