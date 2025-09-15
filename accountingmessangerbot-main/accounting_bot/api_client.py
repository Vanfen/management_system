import json
from typing import Dict, List, Optional, Any, Union
import logging
import os
import aiohttp
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class WebAppAPIClient:
    """Client for interacting with the web application API."""

    def __init__(self, base_url: str = None, api_key: str = None):
        self.base_url = base_url or os.getenv("API_BASE_URL", "http://0.0.0.0:8003/api/telegram")
        self.api_key = api_key or os.getenv("API_KEY", "")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}" if self.api_key else "",
        }

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Union[Dict[str, Any], aiohttp.FormData]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make a request to the API."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        async with aiohttp.ClientSession() as session:
            try:
                # Create the request kwargs based on the type of data
                kwargs = {
                    "method": method,
                    "url": url,
                    "params": params,
                    "headers": self.headers,
                    "ssl": False,  # In production, this should be True
                }
                
                # Use data for FormData and json for dict
                if isinstance(data, aiohttp.FormData):
                    kwargs["data"] = data
                elif data is not None:
                    kwargs["json"] = data
                
                async with session.request(**kwargs) as response:
                    response_text = await response.text()
                    
                    if not response.ok:
                        logger.error(
                            f"API request failed: {response.status} - {response_text}"
                        )
                        return {"success": False, "error": response_text}
                    
                    try:
                        return json.loads(response_text)
                    except json.JSONDecodeError:
                        logger.error(f"Failed to decode API response: {response_text}")
                        return {"success": False, "error": "Invalid JSON response"}
            
            except aiohttp.ClientError as e:
                logger.error(f"API request error: {str(e)}")
                return {"success": False, "error": str(e)}

    async def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify a customer token and get associated accountant info."""
        return await self._make_request(
            method="POST",
            endpoint="/verify-token",
            data={"token": token},
        )

    async def register_customer(
        self, token: str, telegram_id: int, customer_username: Optional[str]
    ) -> Dict[str, Any]:
        """Register a new customer with the web app."""
        return await self._make_request(
            method="POST",
            endpoint="/register-customer",
            data={
                "token": token,
                "telegram_id": str(telegram_id),
                "customer_username": customer_username,
            },
        )

    async def send_message_to_accountant(
        self,
        telegram_id: int,
        message_text: Optional[str] = None,
        file_data: Optional[Dict[str, Any]] = None,
        file_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send a message from a customer to their accountant."""
        url = f"{self.base_url}/customer/send-message"
        
        # Ensure message is never None or empty string (use a space if empty)
        message_text = message_text if message_text is not None else " "
        if message_text.strip() == "":
            message_text = " "  # Use a space as minimum content
        
        # If we have a file, use multipart/form-data
        if file_path and os.path.exists(file_path):
            # Read the file content into memory
            try:
                with open(file_path, "rb") as f:
                    file_content = f.read()
            except Exception as e:
                logger.error(f"Error reading file: {str(e)}")
                return {"success": False, "error": f"Error reading file: {str(e)}"}
            
            async with aiohttp.ClientSession() as session:
                try:
                    # Create form data
                    form_data = aiohttp.FormData()
                    form_data.add_field("telegram_id", str(telegram_id))
                    
                    # Explicitly add message field and ensure it's not empty
                    form_data.add_field("message", message_text)
                    
                    # Get file name from path or file_data
                    file_name = os.path.basename(file_path)
                    if file_data and file_data.get("file_name"):
                        file_name = file_data.get("file_name")
                    
                    # Get mime type from file_data or default to application/octet-stream
                    mime_type = "application/octet-stream"
                    if file_data and file_data.get("mime_type"):
                        mime_type = file_data.get("mime_type")
                    
                    # Add file to form data
                    form_data.add_field("attachments", 
                                       file_content,
                                       filename=file_name,
                                       content_type=mime_type)
                    
                    # Log request details for debugging
                    logger.info(f"Sending request to {url} with telegram_id={telegram_id}, message=\"{message_text}\" and file {file_name}")
                    
                    # Send request
                    headers = {key: value for key, value in self.headers.items() 
                              if key != "Content-Type"}  # Remove Content-Type
                    
                    if self.api_key:
                        headers["Authorization"] = f"Bearer {self.api_key}"
                    
                    async with session.post(
                        url=url,
                        data=form_data,
                        headers=headers,
                        ssl=False,  # In production, this should be True
                    ) as response:
                        response_text = await response.text()
                        logger.info(f"Response status: {response.status}")
                        logger.info(f"Response headers: {response.headers}")
                        logger.info(f"Response body: {response_text[:200]}...")  # Log first 200 chars
                        
                        if not response.ok:
                            logger.error(
                                f"API request failed: {response.status} - {response_text}"
                            )
                            return {"success": False, "error": response_text}
                        
                        try:
                            return json.loads(response_text)
                        except json.JSONDecodeError:
                            logger.error(f"Failed to decode API response: {response_text}")
                            return {"success": False, "error": "Invalid JSON response"}
                
                except aiohttp.ClientError as e:
                    logger.error(f"API request error: {str(e)}")
                    return {"success": False, "error": str(e)}
                except Exception as e:
                    logger.error(f"Unexpected error: {str(e)}")
                    return {"success": False, "error": str(e)}
        
        # No file, use standard form data
        else:
            async with aiohttp.ClientSession() as session:
                try:
                    # Create form data with explicit fields
                    form_data = aiohttp.FormData()
                    form_data.add_field("telegram_id", str(telegram_id))
                    form_data.add_field("message", message_text)
                    
                    # Log request details for debugging
                    logger.info(f"Sending text-only request to {url} with telegram_id={telegram_id}, message=\"{message_text}\"")
                    
                    headers = {key: value for key, value in self.headers.items() 
                              if key != "Content-Type"}  # Remove Content-Type
                    
                    if self.api_key:
                        headers["Authorization"] = f"Bearer {self.api_key}"
                    
                    async with session.post(
                        url=url,
                        data=form_data,
                        headers=headers,
                        ssl=False,  # In production, this should be True
                    ) as response:
                        response_text = await response.text()
                        logger.info(f"Response status: {response.status}")
                        logger.info(f"Response headers: {response.headers}")
                        logger.info(f"Response body: {response_text[:200]}...")  # Log first 200 chars
                        
                        if not response.ok:
                            logger.error(
                                f"API request failed: {response.status} - {response_text}"
                            )
                            return {"success": False, "error": response_text}
                        
                        try:
                            return json.loads(response_text)
                        except json.JSONDecodeError:
                            logger.error(f"Failed to decode API response: {response_text}")
                            return {"success": False, "error": "Invalid JSON response"}
                
                except aiohttp.ClientError as e:
                    logger.error(f"API request error: {str(e)}")
                    return {"success": False, "error": str(e)}

    async def get_messages_for_customer(
        self, customer_id: int,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Get new messages from accountant to customer."""

        return await self._make_request(
            method="GET",
            endpoint=f"/customer/messages/{customer_id}",
            params={"limit": limit}
        )

    async def mark_message_delivered(
        self, message_id: int, delivered_to: str
    ) -> Dict[str, Any]:
        """Mark a message as delivered."""
        return await self._make_request(
            method="POST",
            endpoint="/mark-delivered",
            data={"message_id": message_id, "delivered_to": delivered_to},
        )

    async def check_chat_status(self, chat_id: int) -> Dict[str, Any]:
        """Check if a chat already has an active conversation."""
        return await self._make_request(
            method="POST",
            endpoint="/check-chat-status",
            params={"chat_id": chat_id},  # Pass as a proper query param
            )

    async def update_invoice_status(
        self,
        invoice_id: str,
        status: str,
        telegram_id: int,
    ) -> Dict[str, Any]:
        """Update the status of an invoice."""
        return await self._make_request(
            method="POST",
            endpoint="/update-invoice-status",
            data={
                "invoice_id": invoice_id,
                "status": status,
                "telegram_id": str(telegram_id)
            },
        )

# Create a singleton instance for global access
api_client = WebAppAPIClient() 