import shutil
from typing import Any
import uuid

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import List
from datetime import datetime
from fastapi.responses import FileResponse, HTMLResponse
import os
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from jinja2 import Environment, FileSystemLoader

from app.api.deps import get_current_accountant
from app.api.telegram import send_accountant_message
from app.api.utils.invoice_generator import generate_invoice
from app.database import get_db
from app.models.user import User
from app.schemas.invoice import InvoiceCreate, InvoiceItem, InvoiceSendToCustomer
from app.api.deps import get_current_user
from app.models.invoice import Invoice, InvoiceStatus
from app.models.company import Company
from app.models.customer import Customer
from app.models.telegram import TelegramMessage

router = APIRouter()


@router.post("/create_invoice", status_code=status.HTTP_201_CREATED)
async def create_invoice(
    invoice: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new invoice.
    
    - **customer_id**: ID of the customer
    - **invoice_number**: Unique invoice number
    - **issue_date**: Date when the invoice was issued
    - **due_date**: Due date for payment
    - **items**: List of items in the invoice
    - **notes**: Additional notes (optional)
    - **status**: Status of the invoice (default: draft)
    - **currency**: Currency code (default: USD)
    - **discount**: Discount percentage (optional)
    - **attachments**: List of attachment file paths (optional)
    """
    try:
        # Check if customer exists and if user has permission to create invoice for this customer
        customer = db.query(Customer).filter(Customer.id == invoice.customer_id).first()
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found"
            )
        
        # Check permissions for non-admin users
        if not current_user.is_admin:
            # Check if the current user is assigned to this customer
            customer_accountant_ids = [a.id for a in customer.accountants]
            if current_user.id not in customer_accountant_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions to create invoice for this customer"
                )

        # Check if invoice number already exists
        existing_invoice = db.query(Invoice).filter(
            Invoice.invoice_number == invoice.invoice_number
        ).first()

        # TODO: Uncomment this when we want to disallow duplicate invoice numbers
        # if existing_invoice:
        #     raise HTTPException(
        #         status_code=status.HTTP_400_BAD_REQUEST,
        #         detail="Invoice number already exists"
        #     )

        # Create new invoice
        current_time = datetime.utcnow()
        new_invoice = Invoice(
            customer_id=invoice.customer_id,
            invoice_number=invoice.invoice_number,
            issue_date=invoice.issue_date,
            due_date=invoice.due_date,
            items=[item.dict() for item in invoice.items],
            notes=invoice.notes,
            status=InvoiceStatus(invoice.status),
            currency=invoice.currency,
            discount=invoice.discount,
            attachments=invoice.attachments,
            created_by=current_user.id,
            created_at=current_time,
            updated_at=current_time
        )

        # Calculate totals
        new_invoice.calculate_totals()

        # Save to database
        db.add(new_invoice)
        db.commit()
        db.refresh(new_invoice)

        return {
            "message": "Invoice created successfully",
            "invoice_id": new_invoice.id,
            "invoice_number": new_invoice.invoice_number,
            "status": new_invoice.status
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating invoice: {str(e)}"
        )


@router.post("/all_invoices", status_code=status.HTTP_201_CREATED)
async def get_all_invoices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Invoice).options(joinedload(Invoice.customer))
    
    # Filter by access level
    if current_user.username.startswith('demo_admin_'):
        # Demo users see only invoices they created
        query = query.filter(Invoice.created_by == current_user.id)
    elif not current_user.is_admin:
        # Regular accountants see only invoices for customers they are assigned to
        query = query.join(Customer).filter(Customer.accountants.any(User.id == current_user.id))
    # Admins see all invoices (no additional filter)
    
    invoices = query.order_by(Invoice.created_at.desc()).limit(25).all()
    return invoices

@router.post("/get_invoice/{invoice_id}", status_code=status.HTTP_200_OK)
async def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    
    # Check permissions
    if current_user.username.startswith('demo_admin_'):
        # Demo users can only see invoices they created
        if invoice.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this invoice"
            )
    elif not current_user.is_admin:
        # Regular accountants can only see invoices for customers they are assigned to
        customer_accountant_ids = [a.id for a in invoice.customer.accountants]
        if current_user.id not in customer_accountant_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to access this invoice"
            )
    
    return invoice

@router.put("/update_invoice/{invoice_id}", status_code=status.HTTP_200_OK)
async def update_invoice(
    invoice_id: int,
    invoice: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update an existing invoice.
    
    - **customer_id**: ID of the customer
    - **invoice_number**: Unique invoice number
    - **issue_date**: Date when the invoice was issued
    - **due_date**: Due date for payment
    - **items**: List of items in the invoice
    - **notes**: Additional notes (optional)
    - **status**: Status of the invoice (default: draft)
    - **currency**: Currency code (default: USD)
    - **discount**: Discount percentage (optional)
    - **attachments**: List of attachment file paths (optional)
    """
    try:
        # Get existing invoice
        existing_invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
        if not existing_invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )

        # Check permissions for non-admin users
        if not current_user.is_admin:
            # Check if the current user is assigned to the customer of this invoice
            customer_accountant_ids = [a.id for a in existing_invoice.customer.accountants]
            if current_user.id not in customer_accountant_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions to update this invoice"
                )

        # Check if invoice number is being changed and if it already exists
        if invoice.invoice_number != existing_invoice.invoice_number:
            duplicate_invoice = db.query(Invoice).filter(
                Invoice.invoice_number == invoice.invoice_number,
                Invoice.id != invoice_id
            ).first()

            # TODO: Uncomment this when we want to disallow duplicate invoice numbers
            # if duplicate_invoice:
            #     raise HTTPException(
            #         status_code=status.HTTP_400_BAD_REQUEST,
            #         detail="Invoice number already exists"
            #     )
            

        # Update invoice fields
        existing_invoice.customer_id = invoice.customer_id
        existing_invoice.invoice_number = invoice.invoice_number
        existing_invoice.issue_date = invoice.issue_date
        existing_invoice.due_date = invoice.due_date
        existing_invoice.items = [item.dict() for item in invoice.items]
        existing_invoice.notes = invoice.notes
        existing_invoice.currency = invoice.currency
        existing_invoice.discount = invoice.discount
        existing_invoice.attachments = invoice.attachments

        # Recalculate totals
        existing_invoice.calculate_totals()

        # Save changes
        db.commit()
        db.refresh(existing_invoice)

        return {
            "message": "Invoice updated successfully",
            "invoice_id": existing_invoice.id,
            "invoice_number": existing_invoice.invoice_number,
            "status": existing_invoice.status
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating invoice: {str(e)}"
        )

@router.get("/{invoice_id}/download", response_class=FileResponse)
async def download_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Download invoice as PDF using ReportLab.
    """
    try:
        # Get invoice and check permissions
        invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
        
        # Check permissions for non-admin users
        if not current_user.is_admin:
            customer_accountant_ids = [a.id for a in invoice.customer.accountants]
            if current_user.id not in customer_accountant_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions to download this invoice"
                )

        filepath, filename = generate_invoice(invoice_id, db)
        print(filepath, filename)

        # Return the file
        return FileResponse(
            path=filepath,
            filename=filename,
            media_type='application/pdf'
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating PDF: {str(e)}"
        )

@router.get("/{invoice_id}/preview", response_class=HTMLResponse)
async def preview_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Preview invoice template in browser.
    """
    try:
        # Get invoice with customer data
        invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise HTTPException(status_code=404, detail="Invoice not found")

        # Check permissions for non-admin users
        if not current_user.is_admin:
            customer_accountant_ids = [a.id for a in invoice.customer.accountants]
            if current_user.id not in customer_accountant_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions to preview this invoice"
                )

        # Get company information from the database
        company = db.query(Company).first()
        if not company:
            raise HTTPException(status_code=404, detail="Company information not found")

        # Prepare template data
        template_data = {
            "company_name": company.name,
            "company_address": company.address or "",
            "company_phone": company.phone or "",
            "company_email": company.email or "",
            "company_tax_id": company.tax_id or "",
            "customer_name": invoice.customer.name,
            "customer_company": invoice.customer.company_name or "",
            "customer_address": invoice.customer.address or "",
            "customer_phone": invoice.customer.phone or "",
            "customer_email": invoice.customer.email or "",
            "customer_tax_id": invoice.customer.tax_id or "",
            "invoice_number": invoice.invoice_number,
            "issue_date": invoice.issue_date.strftime("%Y-%m-%d"),
            "due_date": invoice.due_date.strftime("%Y-%m-%d"),
            "status": invoice.status.value.upper(),
            "items": invoice.items,
            "currency": invoice.currency,
            "total_amount": invoice.total_amount,
            "tax_amount": invoice.tax_amount,
            "discount": invoice.discount,
            "discount_amount": (invoice.total_amount + invoice.tax_amount) * (invoice.discount / 100),
            "final_amount": invoice.final_amount,
            "notes": invoice.notes
        }

        # Render HTML template
        template_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
        env = Environment(loader=FileSystemLoader(template_dir))
        template = env.get_template("invoice_template.html")
        html_content = template.render(**template_data)

        return HTMLResponse(content=html_content)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error rendering preview: {str(e)}"
        )

@router.post("/send-to-customer")
async def send_invoice_to_customer(
    invoice_send_to_customer: InvoiceSendToCustomer,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Get the invoice
    invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_send_to_customer.invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    # Check permissions for non-admin users
    if not current_user.is_admin:
        customer_accountant_ids = [a.id for a in invoice.customer.accountants]
        if current_user.id not in customer_accountant_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to send this invoice"
            )
    
    # Check if chat exists for this customer
    customer_data = db.query(Customer).filter(Customer.id == invoice_send_to_customer.customer_id).where(Customer.telegram_chat_id != None).first()
    if not customer_data:
        raise HTTPException(status_code=404, detail="No chat exists for this customer")
    
    # Generate invoice PDF
    filepath, filename = generate_invoice(invoice_send_to_customer.invoice_id, db)
    
    # Create target directory if it doesn't exist
    target_dir = f"uploads/customer_{customer_data.id}"
    os.makedirs(target_dir, exist_ok=True)
    
    shutil.move(filepath, f"{target_dir}/{filename}")
    filepath = f"{target_dir}/{filename}"
    if not filepath:
        raise HTTPException(status_code=404, detail="Invoice PDF not found")

    # Create a message with the invoice details
    message_content = f"\nInvoice #{invoice.invoice_number}\n"
    message_content += f"Amount: {invoice.currency} {invoice.final_amount}\n"
    message_content += f"Due Date: {invoice.due_date.strftime('%Y-%m-%d')}\n"
    
    # Need to properly call the send_accountant_message endpoint with the correct parameters
    # Create a Form data structure and call the endpoint
    from fastapi import Form, File, UploadFile
    from typing import List
    import requests
    
    # Create a file object from the filepath
    file = open(filepath, "rb")
    upload_file = UploadFile(filename=os.path.basename(filepath), file=file)
    
    # Call the endpoint using the router function
    from app.api.telegram import send_accountant_message
    
    # We need to pass the required parameters as expected by the function
    result = await send_accountant_message(
        telegram_id=customer_data.telegram_chat_id,
        message=message_content,
        attachments=[upload_file],
        db=db,
        current_user=current_user,
        is_invoice="true",
        invoice_id=str(invoice.id)
    )

    invoice.status = InvoiceStatus.SENT
    db.commit()
    db.refresh(invoice)
    
    # Close the file after sending
    file.close()

    return result

@router.delete("/delete_invoice/{invoice_id}", status_code=status.HTTP_200_OK)
async def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete an invoice.
    
    - **invoice_id**: ID of the invoice to delete
    """
    try:
        # Get the invoice
        invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )

        # Check permissions for non-admin users
        if not current_user.is_admin:
            customer_accountant_ids = [a.id for a in invoice.customer.accountants]
            if current_user.id not in customer_accountant_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions to delete this invoice"
                )

        # Delete the invoice
        db.delete(invoice)
        db.commit()

        return {
            "message": "Invoice deleted successfully",
            "invoice_id": invoice_id
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting invoice: {str(e)}"
        )

