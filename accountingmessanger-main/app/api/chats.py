from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.chat import Chat
from app.models.customer import Customer

router = APIRouter()

@router.get("/check/{customer_id}")
async def check_chat_exists(customer_id: int, db: Session = Depends(get_db)):
    # Check if customer exists
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    # Check if chat exists for this customer
    chat = db.query(Chat).filter(Chat.customer_id == customer_id).first()
    
    return {"exists": chat is not None} 