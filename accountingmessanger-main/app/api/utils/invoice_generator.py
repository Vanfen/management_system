from typing import Any
import uuid

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from datetime import datetime
import os
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from app.database import get_db
from app.models.invoice import Invoice
from app.models.company import Company


def generate_invoice(invoice_id: int, db: Session):
    invoice = db.query(Invoice).options(joinedload(Invoice.customer)).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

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
        "status": invoice.status.value,
        "items": invoice.items,
        "currency": invoice.currency,
        "total_amount": invoice.total_amount,
        "tax_amount": invoice.tax_amount,
        "discount": invoice.discount,
        "discount_amount": (invoice.total_amount + invoice.tax_amount) * (invoice.discount / 100),
        "final_amount": invoice.final_amount,
        "notes": invoice.notes
    }

    # Create a BytesIO buffer for the PDF
    buffer = BytesIO()

    # Create the PDF object with smaller margins for a cleaner look
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30
    )

    # Container for the 'Flowable' objects
    elements = []

    # Get styles
    styles = getSampleStyleSheet()
    
    # Custom styles
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=10,
        alignment=2,  # Right aligned
        spaceAfter=20
    )
    
    title_style = ParagraphStyle(
        'Title',
        parent=styles['Heading1'],
        fontSize=24,
        alignment=1,  # Center aligned
        spaceAfter=30
    )
    
    info_style = ParagraphStyle(
        'Info',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=2
    )
    
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.gray
    )

    # Company header (right-aligned)
    company_info = [
        [Paragraph(f"{company.name}", header_style)],
        [Paragraph(f"{company.address}", header_style)],
        [Paragraph(f"{company.phone}", header_style)],
        [Paragraph(f"{company.email}", header_style)],
        [Paragraph(f"{company.tax_id}", header_style)]
    ]
    company_table = Table(company_info, colWidths=[doc.width])
    company_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    elements.append(company_table)
    elements.append(Spacer(1, 20))

    # Invoice title
    elements.append(Paragraph(invoice.invoice_number, title_style))

    # Invoice and customer info in two columns
    data = [
        # Headers
        [Paragraph("Bill To:", label_style), "", Paragraph("Invoice Details:", label_style), ""],
        # Data rows
        [
            Paragraph(invoice.customer.name, info_style),
            "",
            Paragraph("Invoice Number:", label_style),
            Paragraph(invoice.invoice_number, info_style)
        ],
        [
            Paragraph(invoice.customer.company_name or "", info_style),
            "",
            Paragraph("Issue Date:", label_style),
            Paragraph(invoice.issue_date.strftime("%Y-%m-%d"), info_style)
        ],
        [
            Paragraph(invoice.customer.address or "", info_style),
            "",
            Paragraph("Due Date:", label_style),
            Paragraph(invoice.due_date.strftime("%Y-%m-%d"), info_style)
        ],
        [
            Paragraph(f"Phone: {invoice.customer.phone or 'N/A'}", info_style),
            "",
            Paragraph("Status:", label_style),
            Paragraph(invoice.status.value, info_style)
        ],
        [
            Paragraph(f"Email: {invoice.customer.email}", info_style),
            "",
            "",
            ""
        ],
        [
            Paragraph(f"Tax ID: {invoice.customer.tax_id or 'N/A'}", info_style),
            "",
            "",
            ""
        ]
    ]

    # Create table for invoice and customer info
    info_table = Table(data, colWidths=[doc.width/3, 100, doc.width/6, doc.width/6])
    info_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 20))

    # Items table with improved styling
    items_data = [["Description", "Quantity", "Unit Price", "Tax Rate", "Total"]]
    for item in invoice.items:
        items_data.append([
            item['description'],
            str(item['quantity']),
            f"{invoice.currency} {item['unit_price']:.2f}",
            f"{item['tax_rate']}%",
            f"{invoice.currency} {item['quantity'] * item['unit_price']:.2f}"
        ])
    
    items_table = Table(items_data, colWidths=[doc.width*0.4, doc.width*0.15, doc.width*0.15, doc.width*0.15, doc.width*0.15])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 20))

    # Totals table with right alignment
    totals_data = [
        ["Subtotal:", f"{invoice.currency} {invoice.total_amount:.2f}"],
        ["Tax:", f"{invoice.currency} {invoice.tax_amount:.2f}"]
    ]
    
    if invoice.discount and invoice.discount > 0:
        discount_amount = (invoice.total_amount + invoice.tax_amount) * (invoice.discount / 100)
        totals_data.append([f"Discount ({invoice.discount}%):", f"{invoice.currency} {discount_amount:.2f}"])
    
    totals_data.append(["Total:", f"{invoice.currency} {invoice.final_amount:.2f}"])
    
    totals_table = Table(totals_data, colWidths=[doc.width*0.7, doc.width*0.3])
    totals_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (-1, -1), (-1, -1), 'Helvetica-Bold'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LINEABOVE', (0, -1), (-1, -1), 1, colors.grey),
        ('LINEBELOW', (0, -1), (-1, -1), 1, colors.grey),
    ]))
    elements.append(totals_table)

    # Notes section if present
    if invoice.notes:
        elements.append(Spacer(1, 20))
        elements.append(Paragraph("Notes:", label_style))
        elements.append(Paragraph(invoice.notes, info_style))

    # Footer
    elements.append(Spacer(1, 40))
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.grey,
        alignment=1  # Center aligned
    )
    elements.append(Paragraph("This is a computer-generated invoice. No signature is required.", footer_style))

    # Build the PDF
    doc.build(elements)

    # Get the value of the BytesIO buffer
    pdf = buffer.getvalue()
    buffer.close()

    # Create temp directory if it doesn't exist
    temp_dir = "temp"
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)

    # Generate unique filename
    filename = f"invoice_{invoice.invoice_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(temp_dir, filename)

    # Write the PDF to a file
    with open(filepath, 'wb') as f:
        f.write(pdf)
    
    return filepath, filename