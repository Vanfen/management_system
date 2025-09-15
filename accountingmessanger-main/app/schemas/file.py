from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field

# Base Customer Schema
class FileRequest(BaseModel):
    file_path: str
