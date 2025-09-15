import asyncio
import logging
import os
import re
from typing import Dict, Union, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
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

from .api_client import api_client

logger = logging.getLogger(__name__)

# Conversation states
AWAITING_TOKEN, CONNECTED = range(2)

# Storage for telegram to customer mapping (in production, use a database)
telegram_to_customer_map = {}

# Callback constants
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
    
    # Store mapping for webhook message delivery
    telegram_to_customer_map[chat_id] = customer_id
    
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
        logger.info(f"Message sent. Id = {response.get('message_id')}")
    
    return CONNECTED

async def handle_invoice_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle invoice status button callbacks."""
    query = update.callback_query
    user = update.effective_user
    
    try:
        # Parse callback data
        action, invoice_id = query.data.split(":")
        status = "paid" if action == PAID_CALLBACK else "cancelled"
        
        # Extract invoice number from the message text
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

async def send_message_to_customer(
    bot: Bot, 
    telegram_id: int, 
    message_text: str = None, 
    invoice_data: dict = None
) -> bool:
    """
    Send a message from the web application to a customer via Telegram.
    This function is called by the webhook endpoint.
    """
    try:
        if invoice_data:
            # Handle invoice message with inline buttons
            invoice_number = invoice_data.get("number", "N/A")
            invoice_amount = invoice_data.get("amount", "0.00")
            invoice_due_date = invoice_data.get("due_date", "N/A")
            invoice_id = invoice_data.get("id")
            
            message = (
                f"📧 **New Invoice**\n\n"
                f"Invoice #{invoice_number}\n"
                f"Amount: ${invoice_amount}\n"
                f"Due Date: {invoice_due_date}\n\n"
                f"{message_text if message_text else ''}"
            )
            
            # Create inline keyboard for invoice actions
            keyboard = [
                [
                    InlineKeyboardButton("✅ Mark as Paid", callback_data=f"{PAID_CALLBACK}:{invoice_id}"),
                    InlineKeyboardButton("❌ Cancel", callback_data=f"{CANCELLED_CALLBACK}:{invoice_id}")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await bot.send_message(
                chat_id=telegram_id,
                text=message,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
        else:
            # Regular text message
            await bot.send_message(
                chat_id=telegram_id,
                text=message_text or "Message from your accountant",
                parse_mode=ParseMode.MARKDOWN
            )
        
        return True
        
    except Exception as e:
        logger.error(f"Error sending message to customer {telegram_id}: {e}")
        return False

def setup_handlers(application: Application) -> None:
    """Setup all bot handlers."""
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
    
    logger.info("Bot handlers setup complete")
