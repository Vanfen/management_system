# Telegram Bot Webhook Setup Guide for cPanel Hosting

This guide will help you deploy the Telegram Bot webhook application on shared hosting that uses cPanel.

## Prerequisites

- Access to cPanel hosting with Python support (Python 3.8+ required)
- SSH access to your hosting account (optional but recommended)
- Domain or subdomain for your webhook URL
- Telegram Bot Token (from @BotFather)

## Step 1: Prepare Your cPanel Environment

### 1.1 Check Python Version
1. Login to your cPanel
2. Go to **"Terminal"** or **"SSH Access"**
3. Run: `python3 --version` or `python --version`
4. Ensure you have Python 3.8 or higher

### 1.2 Create Application Directory
1. In cPanel File Manager, navigate to your domain's public folder (usually `public_html` or `www`)
2. Create a new folder called `telegram-bot`
3. This will be your application root directory

## Step 2: Upload Your Code

### 2.1 Upload Files
Upload the following files to your `telegram-bot` directory:
- `accounting_bot/` (entire folder)
- `requirements.txt`
- `.env` (create this file - see step 2.2)

### 2.2 Create Environment File
Create a `.env` file in your `telegram-bot` directory with the following content:

```env
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=your_bot_token_here

# Webhook Configuration  
WEBHOOK_URL=https://yourdomain.com/telegram-bot
PORT=8000

# API Configuration
API_BASE_URL=https://your-web-app-domain.com/api/telegram
API_KEY=your_api_key_here

# Logging
LOG_LEVEL=INFO
```

**Important**: Replace the placeholder values:
- `your_bot_token_here`: Your actual Telegram bot token from @BotFather
- `yourdomain.com`: Your actual domain name
- `your-web-app-domain.com`: Your web application domain
- `your_api_key_here`: Your API key for the web application

## Step 3: Install Dependencies

### 3.1 Using SSH (Recommended)
If you have SSH access:

```bash
# Navigate to your bot directory
cd public_html/telegram-bot

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3.2 Using cPanel Python App (Alternative)
1. Go to cPanel → **"Setup Python App"**
2. Click **"Create Application"**
3. Choose Python version (3.8+)
4. Set Application Root: `/telegram-bot`
5. Set Application URL: `telegram-bot`
6. Click **"Create"**
7. In the application settings, add your dependencies from `requirements.txt`

## Step 4: Create Startup Script

Create a file called `app.py` in your `telegram-bot` directory:

```python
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
```

## Step 5: Configure Web Server

### 5.1 Create .htaccess File
Create a `.htaccess` file in your `telegram-bot` directory:

```apache
RewriteEngine On

# Handle webhook requests
RewriteCond %{REQUEST_FILENAME} !-f
RewriteCond %{REQUEST_FILENAME} !-d
RewriteRule ^(.*)$ app.py/$1 [QSA,L]

# Set Python as CGI
AddHandler cgi-script .py
Options +ExecCGI

# Set environment variables
SetEnv PYTHONPATH /path/to/your/telegram-bot
```

### 5.2 Alternative: Create WSGI File
If your hosting supports WSGI, create `wsgi.py`:

```python
import os
import sys

# Add your project directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

from accounting_bot.webhook import app

application = app
```

## Step 6: Configure Domain/Subdomain

### 6.1 Using Main Domain
If using your main domain, the webhook URL will be:
`https://yourdomain.com/telegram-bot/webhook/YOUR_BOT_TOKEN`

### 6.2 Using Subdomain (Recommended)
1. In cPanel, go to **"Subdomains"**
2. Create subdomain: `bot.yourdomain.com`
3. Point it to the `telegram-bot` directory
4. Your webhook URL will be: `https://bot.yourdomain.com/webhook/YOUR_BOT_TOKEN`

## Step 7: Set Telegram Webhook

### 7.1 Using Telegram API
Send a POST request to set your webhook:

```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
     -H "Content-Type: application/json" \
     -d '{"url": "https://yourdomain.com/telegram-bot/webhook/<YOUR_BOT_TOKEN>"}'
```

### 7.2 Using Browser
Visit this URL in your browser (replace `<YOUR_BOT_TOKEN>` and `<YOUR_WEBHOOK_URL>`):
```
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<YOUR_WEBHOOK_URL>
```

Example:
```
https://api.telegram.org/bot123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11/setWebhook?url=https://bot.yourdomain.com/webhook/123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11
```

## Step 8: Start the Application

### 8.1 Using Python App Manager
1. Go to cPanel → **"Setup Python App"**
2. Find your application
3. Click **"Restart"** or **"Start"**

### 8.2 Using SSH
```bash
cd public_html/telegram-bot
source venv/bin/activate
python app.py
```

### 8.3 Using Background Process
For persistent running, create a startup script or use process managers available on your hosting.

## Step 9: Test Your Setup

### 9.1 Health Check
Visit: `https://yourdomain.com/telegram-bot/healthcheck`

You should see:
```json
{"status": "ok", "version": "1.0.0"}
```

### 9.2 Test Bot
1. Start a conversation with your bot on Telegram
2. Send `/start` command
3. Follow the token verification process

## Step 10: SSL Certificate (Important)

Telegram requires HTTPS for webhooks:

### 10.1 Using cPanel SSL
1. Go to cPanel → **"SSL/TLS"**
2. Install SSL certificate (Let's Encrypt is often available)
3. Force HTTPS redirect

### 10.2 Verify SSL
Ensure your webhook URL uses `https://` not `http://`

## Troubleshooting

### Common Issues

1. **Module Not Found Error**
   - Ensure all files are uploaded correctly
   - Check Python path in startup scripts

2. **Permission Denied**
   - Set correct file permissions: `chmod 755 app.py`
   - Ensure `.py` files are executable

3. **SSL Errors**
   - Ensure SSL certificate is properly installed
   - Use `https://` in webhook URL

4. **Bot Not Responding**
   - Check webhook is set correctly
   - Verify bot token in `.env` file
   - Check application logs

### Log Files
Check these locations for logs:
- cPanel Error Logs
- Application logs (if logging is configured)
- Telegram webhook info: `https://api.telegram.org/bot<TOKEN>/getWebhookInfo`

### Debugging Commands

Check webhook status:
```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo"
```

Delete webhook (for testing):
```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/deleteWebhook"
```

## Environment Variables Reference

| Variable | Description | Required |
|----------|-------------|----------|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather | Yes |
| `WEBHOOK_URL` | Your webhook URL | Yes |
| `API_BASE_URL` | Web app API base URL | Yes |
| `API_KEY` | Web app API key | Yes |
| `PORT` | Port number (usually 8000) | No |
| `LOG_LEVEL` | Logging level (INFO, DEBUG, etc.) | No |

## Security Notes

1. **Keep .env file secure**: Never commit it to version control
2. **Use HTTPS**: Always use SSL for webhook URLs
3. **Validate requests**: The app validates webhook token
4. **Regular updates**: Keep dependencies updated
5. **Monitor logs**: Check for unusual activity

## Support

If you encounter issues:
1. Check the troubleshooting section above
2. Verify all environment variables are correct
3. Test the health check endpoint
4. Contact your hosting provider for Python/WSGI support

## File Structure Summary

```
telegram-bot/
├── accounting_bot/
│   ├── __init__.py
│   ├── webhook.py          # Main webhook application
│   └── api_client.py       # API client for web app
├── app.py                  # Startup script
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables
├── .htaccess              # Apache configuration
└── wsgi.py                # WSGI configuration (if needed)
```

That's it! Your Telegram bot should now be running on your cPanel hosting and ready to handle webhook requests. 