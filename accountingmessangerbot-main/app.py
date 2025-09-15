import os
import sys

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

from accounting_bot.webhook import app

# This is required for some hosting providers
application = app

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port) 