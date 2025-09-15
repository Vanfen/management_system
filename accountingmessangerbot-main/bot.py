import asyncio
import logging
import os
from typing import Dict, Union, Optional, BinaryIO
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
)
from telegram.constants import ParseMode
from telegram.helpers import escape_markdown

from accounting_bot.api_client import api_client

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
)
logger = logging.getLogger(__name__)

# Conversation states
AWAITING_TOKEN, CONNECTED = range(2)

# You can use a simple dictionary for in-memory storage
# Or implement persistent storage for production
telegram_to_customer_map = {}

# Add these constants at the top of the file, after the existing ones
PAID_CALLBACK = "paid"
CANCELLED_CALLBACK = "cancelled"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Start the conversation and check if the chat already exists."""
    user = update.effective_user
    chat_id = update.effective_chat.id
    logger.info(f"User {user.id} started the bot")
    
    # Check if chat already exists
    logger.info(f"Checking chat status for chat_id {chat_id}")
    chat_status = await api_client.check_chat_status(chat_id)
    logger.info(f"Chat status response: {chat_status}")
    
    if chat_status.get("success", False) and chat_status.get("is_active", False):
        # Chat already exists, continue conversation
        customer_id = chat_status.get("customer_id")
        logger.info(f"Found existing customer_id: {customer_id}")
        if customer_id:
            # Store the customer ID in the context and the map
            context.user_data["customer_id"] = customer_id
            telegram_to_customer_map[chat_id] = customer_id
            
            # Start the background task to check for new messages
            context.application.create_task(check_for_new_messages(user.id, context))
            
            await update.message.reply_text(
                f"👋 Welcome back, {user.first_name}! You're already connected to your accountant.\n\n"
                "You can continue sending messages and files.\n\n"
                "Type /help for more information."
            )
            return CONNECTED
    
    # No active chat or error, ask for token
    logger.info("No existing chat found, asking for token")
    await update.message.reply_text(
        f"👋 Hello, {user.first_name}! Welcome to the Accounting Bot.\n\n"
        "To connect with your accountant, please enter the token "
        "that was provided to you in the web application."
    )
    
    return AWAITING_TOKEN


async def process_token(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Process the token and connect the customer with their accountant."""
    user = update.effective_user
    token = update.message.text.strip()
    chat_id = update.effective_chat.id
    
    logger.info(f"User {user.id} submitted token: {token[:4]}***")
    
    # Verify the token with the web application
    response = await api_client.verify_token(token)
    if not response.get("valid", False):
        await update.message.reply_text(
            "❌ Invalid or expired token. Please check your token and try again, "
            "or contact your accountant for a new token."
        )
        return AWAITING_TOKEN
    
    # Register the customer with the web application
    register_response = await api_client.register_customer(
        token=token,
        telegram_id=chat_id,
        customer_username=user.username if user.username else user.first_name,
    )
    
    if not register_response.get("success", False):
        await update.message.reply_text(
            "❌ There was an error connecting your account. Please try again later "
            "or contact your accountant."
        )
        return AWAITING_TOKEN
    
    accountant_name = response.get("accountant_name", "Your accountant")
    
    # Store the conversation data
    context.user_data["accountant_id"] = response.get("accountant_id")
    customer_id = register_response.get("customer_id")
    context.user_data["customer_id"] = customer_id
    
    # After registration:
    telegram_to_customer_map[chat_id] = customer_id
    
    # Start the background task to check for new messages
    context.application.create_task(check_for_new_messages(user.id, context))
    
    await update.message.reply_text(
        f"✅ Successfully connected with {accountant_name}!\n\n"
        "You can now send messages and files to your accountant through this chat. "
        "Any messages from your accountant will be delivered here as well.\n\n"
        "Type /help for more information."
    )
    
    return CONNECTED


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle incoming messages from the customer and forward them to the accountant."""
    user = update.effective_user
    message = update.message
    
    if not message.text and not message.document and not message.photo:
        await message.reply_text(
            "Sorry, I can only handle text messages, documents, and photos."
        )
        return CONNECTED
    
    # Handle text message
    if message.text and not message.document and not message.photo:
        response = await api_client.send_message_to_accountant(
            telegram_id=user.id,
            message_text=message.text,
        )
    # Handle document
    elif message.document:
        # Download the file to disk
        file = await message.document.get_file()
        file_name = message.document.file_name
        temp_dir = os.path.join(os.getcwd(), "temp_files")
        os.makedirs(temp_dir, exist_ok=True)
        file_path = os.path.join(temp_dir, file_name)
        
        await file.download_to_drive(custom_path=file_path)
        
        file_data = {
            "file_name": file_name,
            "mime_type": message.document.mime_type,
            "file_size": message.document.file_size,
            "file_type": "document",
        }
        
        # Ensure caption is never None or empty
        caption = message.caption if message.caption else "File attachment"
        
        response = await api_client.send_message_to_accountant(
            telegram_id=user.id,
            message_text=caption,
            file_data=file_data,
            file_path=file_path,
        )
        
        # Clean up temp file after sending
        try:
            os.remove(file_path)
        except Exception as e:
            logger.error(f"Error removing temp file: {str(e)}")
            
    # Handle photo
    elif message.photo:
        # Get the largest photo
        photo = message.photo[-1]
        file = await photo.get_file()
        
        # Create a temporary file for the photo
        temp_dir = os.path.join(os.getcwd(), "temp_files")
        os.makedirs(temp_dir, exist_ok=True)
        file_path = os.path.join(temp_dir, f"{file.file_unique_id}.jpg")
        
        await file.download_to_drive(custom_path=file_path)
        
        file_data = {
            "file_type": "photo",
            "file_size": photo.file_size,
        }
        
        # Ensure caption is never None or empty
        caption = message.caption if message.caption else "Photo attachment"
        
        response = await api_client.send_message_to_accountant(
            telegram_id=user.id,
            message_text=caption,
            file_data=file_data,
            file_path=file_path,
        )
        
        # Clean up temp file after sending
        try:
            os.remove(file_path)
        except Exception as e:
            logger.error(f"Error removing temp file: {str(e)}")
            
    if not response.get("success", False):
        await message.reply_text(
            "❌ Failed to send your message. Please try again later."
        )
        logger.error(f"Failed to send message: {response.get('error')}")
    else:
        # Optional: show delivery confirmation
        # await message.reply_text("✓ Message sent", quote=True)
        logger.info(f"Message sent. Id = {response.get('message_id')}")
    
    return CONNECTED


async def check_for_new_messages(telegram_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Background task to check for new messages from the accountant."""
    # Get the customer_id for this telegram_id
    customer_id = telegram_to_customer_map.get(telegram_id)
    if not customer_id:
        logger.error(f"No customer_id found for telegram_id {telegram_id}")
        return
        
    while True:
        try:
            # Use customer_id instead of telegram_id
            response = await api_client.get_messages_for_customer(
                customer_id=customer_id,
                limit=10,
            )

            if response.get("success", False):
                messages = response.get("messages", [])
                
                for message in messages:
                    # Update the last message ID
                    message_id = message.get("id")
                    
                    # Mark the message as delivered
                    await api_client.mark_message_delivered(
                        message_id=message_id,
                        delivered_to="customer",
                    )
            
            # Wait for some time before checking again
            await asyncio.sleep(5)
        
        except Exception as e:
            logger.error(f"Error in background task: {str(e)}")
            await asyncio.sleep(10)  # Wait longer after an error


async def handle_invoice_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle invoice status button callbacks."""
    query = update.callback_query
    user = update.effective_user
    
    try:
        # Parse callback data
        action, invoice_id = query.data.split(":")
        status = "paid" if action == PAID_CALLBACK else "cancelled"
        
        # Extract invoice number from the message text
        # Example format: "Invoice #3123ASd12344"
        import re
        print(query.message.text)
        invoice_match = re.search(r"Invoice #([A-Za-z0-9]+)", query.message.text)
        invoice_number = invoice_match.group(1) if invoice_match else None
        
        # Update invoice status through API
        response = await api_client.update_invoice_status(
            invoice_id=invoice_id,
            status=status,
            telegram_id=user.id
        )
        
        if response.get("success", False):
            # Send confirmation message
            status_emoji = "✅" if status == "paid" else "❌"
            await query.message.reply_text(
                f"{status_emoji} Invoice #{invoice_number} has been marked as {status.capitalize()}"
            )
            
            # Remove the inline keyboard
            await query.edit_message_reply_markup(reply_markup=None)
        else:
            await query.message.reply_text(
                "❌ Failed to update invoice status. Please try again later."
            )
            logger.error(f"Failed to update invoice status: {response.get('error')}")
        
        # Answer the callback query to remove the loading state
        await query.answer()
        
    except Exception as e:
        logger.error(f"Error handling invoice status: {str(e)}")
        await query.answer("Failed to process the request")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a help message with available commands."""
    help_text = (
        "*Accounting Bot Help*\n\n"
        "This bot connects you with your accountant. Here are the available commands:\n\n"
        "🔹 /start - Start the bot and connect with your accountant\n"
        "🔹 /help - Show this help message\n"
        "🔹 /status - Check your connection status\n\n"
        "You can send text messages, documents, and photos to your accountant. "
        "All messages from your accountant will be delivered to you through this chat."
    )
    
    await update.message.reply_text(
        help_text,
        parse_mode=ParseMode.MARKDOWN,
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Check the user's connection status."""
    user = update.effective_user
    
    if context.user_data.get("accountant_id"):
        await update.message.reply_text(
            "✅ You are connected to your accountant. You can send messages and files."
        )
    else:
        await update.message.reply_text(
            "❌ You are not connected to an accountant. Please use /start to connect."
        )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel the conversation."""
    await update.message.reply_text(
        "Operation cancelled. Type /start to begin again."
    )
    return ConversationHandler.END


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle errors."""
    logger.error(f"Exception while handling an update: {context.error}")
    
    # Send message to developer
    if update and isinstance(update, Update) and update.effective_chat:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="An error occurred while processing your request. Please try again later.",
        )


def main() -> None:
    """Start the bot in polling mode (for local development)."""
    # Get telegram token from env
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not telegram_token:
        logger.error("TELEGRAM_BOT_TOKEN not set in environment variables")
        return
        
    # Create the Application
    application = Application.builder().token(telegram_token).build()
    
    # Add conversation handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            AWAITING_TOKEN: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_token)],
            CONNECTED: [MessageHandler(
                filters.TEXT | filters.PHOTO | filters.Document.ALL & ~filters.COMMAND,
                handle_message
            )],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        name="main_conversation",
    )
    
    application.add_handler(conv_handler)
    
    # Add command handlers
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))
    
    # Add callback query handler for invoice status buttons
    application.add_handler(CallbackQueryHandler(
        handle_invoice_status,
        pattern=f"^({PAID_CALLBACK}|{CANCELLED_CALLBACK}):.*"
    ))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Start the Bot in polling mode (for local development)
    logger.info("Starting bot in polling mode...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main() 