import logging
from fastapi import FastAPI, Request, Depends, Cookie, Header, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from app.api import api_router
from app.websocket.routes import websocket_router
from app.core.security.tokens import verify_access_token
from app.db_init import init_db
from app.models import user, customer, telegram
from app.redis_client import redis_client

# Initialize FastAPI application
app = FastAPI(title="Accounting App")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set up CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Set up templates
templates = Jinja2Templates(directory="app/templates")

# Include API routes
app.include_router(api_router, prefix="/api")

# Include WebSocket routes
app.include_router(websocket_router)

# Authentication check for frontend routes
async def verify_auth_for_page(
    request: Request,
    access_token: Optional[str] = Cookie(None, alias="access_token"),
    authorization: Optional[str] = Header(None)
):
    """
    Verify user is authenticated for protected pages.
    Checks cookies first, then authorization header.
    Redirects to login page if not authenticated.
    """
    # Public paths that don't need authentication
    public_paths = ["/login", "/register", "/health"]
    if request.url.path in public_paths:
        return
    
    # Try to get token from cookie or authorization header
    token = None
    if access_token:
        token = access_token
    elif authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "")
    
    # Verify token
    if not token or not verify_access_token(token):
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the dashboard page."""
    return templates.TemplateResponse("dashboard.html", {"request": request, "title": "Dashboard"})

@app.get("/customers", response_class=HTMLResponse)
async def customers(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the customers page."""
    return templates.TemplateResponse("customers.html", {"request": request, "title": "Customers"})

@app.get("/customers/{customer_id}/chat", response_class=HTMLResponse)
async def customer_chat(request: Request, customer_id: int, auth: None = Depends(verify_auth_for_page)):
    """Render the customer chat page."""
    from sqlalchemy.orm import Session
    from app.api.deps import get_db
    from app.models.customer import Customer
    
    # Get database session
    db: Session = next(get_db())
    
    # Get customer by ID
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    return templates.TemplateResponse("customer_chat.html", {
        "request": request, 
        "title": f"Chat with {customer.name}",
        "customer": customer
    })

@app.get("/invoices", response_class=HTMLResponse)
async def invoices(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the invoices page."""
    return templates.TemplateResponse("invoices.html", {"request": request, "title": "Invoices"})

@app.get("/chats", response_class=HTMLResponse)
async def chats(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the chats page."""
    return templates.TemplateResponse("chats.html", {"request": request, "title": "Chats"})

@app.get("/chat/{chat_id}", response_class=HTMLResponse)
async def chat_detail(request: Request, chat_id: str, auth: None = Depends(verify_auth_for_page)):
    """Render the chat detail page."""
    return templates.TemplateResponse("chat_detail.html", {"request": request, "title": "Chat Details", "chat_id": chat_id})

@app.get("/users", response_class=HTMLResponse)
async def users(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the users page."""
    return templates.TemplateResponse("users.html", {"request": request, "title": "Users"})

@app.get("/company_settings", response_class=HTMLResponse)
async def company_settings(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the company settings page."""
    return templates.TemplateResponse("company_settings.html", {"request": request, "title": "Company Settings"})

@app.get("/profile", response_class=HTMLResponse)
async def profile(request: Request, auth: None = Depends(verify_auth_for_page)):
    """Render the user profile page."""
    return templates.TemplateResponse("profile.html", {"request": request, "title": "User Profile"})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Render the login page."""
    # Redirect to dashboard always for demo purposes
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    # return templates.TemplateResponse("login.html", {"request": request, "title": "Login"})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Render the registration page."""
    return templates.TemplateResponse("register.html", {"request": request, "title": "Register"})

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database and Redis on startup."""
    # Note: This will reset the database! Remove the parameter after first run
    init_db(force_recreate=False)
    try:
        await redis_client.connect()
        logger.info("Successfully connected to Redis.")
    except Exception as e:
        logger.error(f"Could not connect to Redis: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Disconnect from Redis on shutdown."""
    try:
        await redis_client.disconnect()
        logger.info("Successfully disconnected from Redis.")
    except Exception as e:
        logger.error(f"Could not disconnect from Redis: {e}")
