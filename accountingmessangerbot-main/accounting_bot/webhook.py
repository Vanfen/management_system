import asyncio
import json
import logging
import os
from typing import Dict, Union, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from telegram import Update
from telegram.ext import Application, ContextTypes
import uvicorn

from .api_client import api_client

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="Accounting Bot Webhook")

# Bot configuration
WEBHOOK_URL = os.getenv("WEBHOOK_URL")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

if not TELEGRAM_BOT_TOKEN:
    logger.error("TELEGRAM_BOT_TOKEN not set in environment variables")
    raise ValueError("TELEGRAM_BOT_TOKEN is required")

# Initialize telegram application
telegram_app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

# Import bot handlers and setup
from . import bot_handlers

# Setup bot handlers
bot_handlers.setup_handlers(telegram_app)

# Storage for telegram to customer mapping (in production, use a database)
telegram_to_customer_map = {}

@app.on_event("startup")
async def startup_event():
    """Initialize the bot when the server starts."""
    logger.info("Starting up webhook server...")
    
    # Initialize the telegram application
    await telegram_app.initialize()
    await telegram_app.start()
    
    # Set webhook if URL is provided
    if WEBHOOK_URL:
        webhook_url = f"{WEBHOOK_URL}/webhook"
        logger.info(f"Setting webhook URL to: {webhook_url}")
        try:
            await telegram_app.bot.set_webhook(
                url=webhook_url,
                secret_token=WEBHOOK_SECRET if WEBHOOK_SECRET else None
            )
            logger.info("Webhook set successfully")
        except Exception as e:
            logger.error(f"Failed to set webhook: {e}")
    else:
        logger.warning("WEBHOOK_URL not set - webhook will not be configured")

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up when the server shuts down."""
    logger.info("Shutting down webhook server...")
    await telegram_app.stop()
    await telegram_app.shutdown()

@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "message": "Accounting Bot Webhook is running"}

@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "healthy", "bot": "running"}

@app.post("/webhook")
async def webhook_handler(request: Request):
    """Handle incoming webhook updates from Telegram."""
    try:
        # Verify webhook secret if configured
        if WEBHOOK_SECRET:
            secret_header = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
            if secret_header != WEBHOOK_SECRET:
                logger.warning("Invalid webhook secret")
                raise HTTPException(status_code=401, detail="Invalid secret")
        
        # Get the update data
        update_data = await request.json()
        logger.debug(f"Received webhook update: {update_data}")
        
        # Create Update object
        update = Update.de_json(update_data, telegram_app.bot)
        
        if update:
            # Process the update
            await telegram_app.process_update(update)
            return {"status": "ok"}
        else:
            logger.warning("Failed to parse update")
            return {"status": "error", "message": "Invalid update format"}
            
    except json.JSONDecodeError:
        logger.error("Invalid JSON in webhook request")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/send_message")
async def send_message_to_customer(request: Request):
    """
    Endpoint for the web application to send messages to customers.
    This replaces the polling mechanism for receiving messages from accountants.
    """
    try:
        data = await request.json()
        
        # Extract required fields
        telegram_id = data.get("telegram_id")
        message_text = data.get("message")
        invoice_data = data.get("invoice_data")
        
        if not telegram_id:
            raise HTTPException(status_code=400, detail="telegram_id is required")
        
        if not message_text and not invoice_data:
            raise HTTPException(status_code=400, detail="message or invoice_data is required")
        
        # Send message to customer
        success = await bot_handlers.send_message_to_customer(
            telegram_app.bot,
            telegram_id,
            message_text,
            invoice_data
        )
        
        if success:
            return {"status": "success", "message": "Message sent"}
        else:
            raise HTTPException(status_code=500, detail="Failed to send message")
            
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Export the app for WSGI/ASGI servers
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
