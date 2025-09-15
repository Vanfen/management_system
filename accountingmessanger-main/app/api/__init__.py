from fastapi import APIRouter

from app.api import auth, files_manager, users, customers, telegram, invoices, company

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(customers.router, prefix="/customers", tags=["customers"])
api_router.include_router(telegram.router, prefix="/telegram", tags=["telegram"])
api_router.include_router(files_manager.router, prefix="/files", tags=["files"])
api_router.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
api_router.include_router(company.router, prefix="/company", tags=["company"])