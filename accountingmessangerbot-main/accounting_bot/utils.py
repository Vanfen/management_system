import logging
import os
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, BinaryIO, Union
import tempfile
import aiohttp
from telegram import Bot, File

logger = logging.getLogger(__name__)


async def download_file(bot: Bot, file_id: str, destination_dir: Optional[str] = None) -> Optional[str]:
    """
    Download a file from Telegram and save it locally.
    
    Args:
        bot: The Telegram bot instance
        file_id: The file ID to download
        destination_dir: Optional directory to save the file (defaults to temp dir)
        
    Returns:
        The path to the downloaded file or None if download failed
    """
    try:
        file = await bot.get_file(file_id)
        file_name = os.path.basename(file.file_path)
        
        # Create destination directory if it doesn't exist
        if destination_dir and not os.path.exists(destination_dir):
            os.makedirs(destination_dir, exist_ok=True)
        
        # Use temp directory if none provided
        save_dir = destination_dir or tempfile.gettempdir()
        file_path = os.path.join(save_dir, file_name)
        
        # Download file
        await file.download_to_drive(custom_path=file_path)
        logger.info(f"Downloaded file to {file_path}")
        
        return file_path
    
    except Exception as e:
        logger.error(f"Error downloading file {file_id}: {str(e)}")
        return None


async def upload_file_to_web_app(
    file_path: str, endpoint: str, api_key: str, params: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Upload a file to the web application API.
    
    Args:
        file_path: Path to the file to upload
        endpoint: API endpoint to upload to
        api_key: API key for authentication
        params: Additional parameters to send with the upload
        
    Returns:
        The API response
    """
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        return {"success": False, "error": "File not found"}
    
    try:
        async with aiohttp.ClientSession() as session:
            with open(file_path, "rb") as f:
                form_data = aiohttp.FormData()
                form_data.add_field("file", f, filename=os.path.basename(file_path))
                
                if params:
                    for key, value in params.items():
                        form_data.add_field(key, str(value))
                
                headers = {"Authorization": f"Bearer {api_key}"}
                
                async with session.post(endpoint, data=form_data, headers=headers) as response:
                    response_json = await response.json()
                    
                    if not response.ok:
                        logger.error(f"Upload failed: {response.status} - {response_json}")
                        return {"success": False, "error": response_json}
                    
                    return response_json
    
    except Exception as e:
        logger.error(f"Error uploading file: {str(e)}")
        return {"success": False, "error": str(e)}


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in human-readable format.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        Human-readable file size
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    
    for unit in ["KB", "MB", "GB"]:
        size_bytes /= 1024
        if size_bytes < 1024:
            break
    
    return f"{size_bytes:.2f} {unit}"


async def retry_async(
    func, retries: int = 3, delay: float = 1.0, backoff: float = 2.0, exceptions=(Exception,)
):
    """
    Retry an async function with exponential backoff.
    
    Args:
        func: Async function to retry
        retries: Number of retries
        delay: Initial delay between retries
        backoff: Backoff multiplier
        exceptions: Exceptions to catch
        
    Returns:
        The result of the function
        
    Raises:
        The last exception if all retries fail
    """
    retry_count = 0
    current_delay = delay
    
    while True:
        try:
            return await func()
        
        except exceptions as e:
            retry_count += 1
            
            if retry_count > retries:
                logger.error(f"All retries failed for function {func.__name__}")
                raise e
            
            logger.warning(
                f"Retry {retry_count}/{retries} for function {func.__name__} after error: {str(e)}"
            )
            
            await asyncio.sleep(current_delay)
            current_delay *= backoff 