# cPanel Webhook Deployment Guide for Accounting Bot

This guide will help you deploy the Accounting Bot using webhooks on cPanel hosting. This method is required for shared hosting environments where polling is not suitable.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [File Structure](#file-structure)
4. [cPanel Configuration](#cpanel-configuration)
5. [Telegram Bot Configuration](#telegram-bot-configuration)
6. [Testing the Deployment](#testing-the-deployment)
7. [Troubleshooting](#troubleshooting)
8. [Monitoring and Maintenance](#monitoring-and-maintenance)

## Prerequisites

Before starting, ensure you have:

- A cPanel hosting account with Python app support (Python 3.8+ recommended)
- A Telegram bot token (created via @BotFather)
- Access to your domain or subdomain for webhook URL
- Your web application API details (base URL and API key)
- SSH access (optional but recommended for easier setup)

## Environment Setup

### 1. Create Environment File

Create a `.env` file in your project root with the following variables:

```env
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=your_bot_token_here
WEBHOOK_URL=https://yourdomain.com/webhook
WEBHOOK_SECRET=your_webhook_secret_here

# Web Application API Configuration
API_BASE_URL=https://your-web-app.com/api/telegram
API_KEY=your_api_key_here

# Server Configuration
PORT=8000
LOG_LEVEL=INFO

# Optional: Database URL if using persistent storage
# DATABASE_URL=your_database_url_here
```

**Important Environment Variables:**

- `TELEGRAM_BOT_TOKEN`: Your bot token from @BotFather
- `WEBHOOK_URL`: The full URL where your bot will be hosted (e.g., `https://yourdomain.com`)
- `WEBHOOK_SECRET`: A secret token for webhook security (generate a random string)
- `API_BASE_URL`: Your web application's API endpoint
- `API_KEY`: API key for authenticating with your web application

## File Structure

Your project should have the following structure:

```
accountingmessangerbot/
├── accounting_bot/
│   ├── __init__.py
│   ├── api_client.py
│   ├── bot_handlers.py
│   └── webhook.py
├── temp_files/
├── app.py
├── bot.py (for local development)
├── requirements.txt
├── runtime.txt
├── .env
├── Procfile
├── wsgi.py
└── README.md
```

## cPanel Configuration

### 1. Access Python App Manager

1. Log into your cPanel
2. Navigate to "Software" section
3. Click on "Python App" (or "Setup Python App")

### 2. Create New Python Application

1. Click "Create Application"
2. Configure the following:
   - **Python Version**: Select 3.8 or higher
   - **Application Root**: Choose a directory (e.g., `accountingbot`)
   - **Application URL**: Set your desired URL path (e.g., `/bot` or leave empty for root)
   - **Application Startup File**: `app.py`
   - **Application Entry Point**: `application`

### 3. Set Environment Variables

In the Python App configuration page:

1. Scroll down to "Environment variables"
2. Add each variable from your `.env` file:
   - `TELEGRAM_BOT_TOKEN`
   - `WEBHOOK_URL`
   - `WEBHOOK_SECRET`
   - `API_BASE_URL`
   - `API_KEY`
   - `PORT`
   - `LOG_LEVEL`

### 4. Upload Files

1. Use cPanel File Manager or FTP to upload all project files to the Application Root directory
2. Ensure all files maintain their directory structure
3. Make sure `temp_files/` directory exists and is writable

### 5. Install Dependencies

1. In the Python App page, click "Open Terminal" or use SSH
2. Navigate to your application directory
3. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```

### 6. Start the Application

1. In the Python App configuration, click "Restart"
2. Check the startup log for any errors
3. Verify the application status shows as "Running"

## Telegram Bot Configuration

### 1. Set Webhook URL

You have two options to set the webhook:

**Option A: Automatic (Recommended)**
The webhook will be set automatically when the application starts if `WEBHOOK_URL` is configured.

**Option B: Manual Setup**
Use Telegram's API to set the webhook manually:

```bash
curl -X POST \
  https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://yourdomain.com/webhook",
    "secret_token": "your_webhook_secret_here"
  }'
```

### 2. Verify Webhook Setup

Check if the webhook is properly configured:

```bash
curl https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo
```

You should see a response with your webhook URL and no pending updates.

## Testing the Deployment

### 1. Check Application Health

Visit `https://yourdomain.com/health` to verify the application is running. You should see:

```json
{
  "status": "healthy",
  "bot": "running"
}
```

### 2. Test Bot Functionality

1. Open your Telegram bot
2. Send `/start` command
3. Verify you receive a response asking for a token
4. Test with a valid token to ensure connection works

### 3. Check Logs

Monitor application logs in cPanel Python App section for any errors or issues.

## Troubleshooting

### Common Issues and Solutions

#### 1. Application Won't Start

**Problem**: Python app shows "Stopped" or fails to start

**Solutions**:
- Check Python version compatibility (use 3.8+)
- Verify all required files are uploaded
- Check requirements.txt installation
- Review startup logs for specific errors

#### 2. Webhook Not Receiving Updates

**Problem**: Bot doesn't respond to messages

**Solutions**:
- Verify webhook URL is accessible externally
- Check `WEBHOOK_URL` environment variable
- Ensure webhook secret matches between Telegram and your app
- Check Telegram webhook info: `curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo`

#### 3. SSL Certificate Issues

**Problem**: Webhook fails due to SSL errors

**Solutions**:
- Ensure your domain has a valid SSL certificate
- Use HTTPS for webhook URL
- Contact hosting provider if SSL issues persist

#### 4. File Permission Errors

**Problem**: Bot can't create temp files or write logs

**Solutions**:
- Ensure `temp_files/` directory exists
- Set proper permissions (755 for directories, 644 for files)
- Check if hosting has write restrictions

#### 5. API Connection Issues

**Problem**: Bot can't connect to web application API

**Solutions**:
- Verify `API_BASE_URL` is correct and accessible
- Check `API_KEY` is valid
- Test API endpoints manually
- Review firewall/security settings

### Debugging Steps

1. **Check Application Logs**:
   - Access logs through cPanel Python App section
   - Look for startup errors and runtime exceptions

2. **Test Components Individually**:
   - Test webhook endpoint: `curl https://yourdomain.com/webhook`
   - Test health endpoint: `curl https://yourdomain.com/health`
   - Verify environment variables are set correctly

3. **Monitor Resource Usage**:
   - Check CPU and memory usage in cPanel
   - Ensure you're not hitting hosting limits

## Monitoring and Maintenance

### 1. Regular Monitoring

- Check application status daily in cPanel
- Monitor error logs for issues
- Verify webhook is still active with Telegram

### 2. Updates and Maintenance

- Keep dependencies updated in `requirements.txt`
- Restart application after environment variable changes
- Monitor hosting provider announcements for Python version updates

### 3. Backup Strategy

- Regularly backup your code and environment variables
- Keep a copy of your bot token and API keys secure
- Document any custom configurations

### 4. Performance Optimization

- Monitor response times and optimize if needed
- Use application logs to identify bottlenecks
- Consider upgrading hosting plan if resource-limited

## Security Considerations

1. **Environment Variables**: Never commit `.env` file to version control
2. **Webhook Secret**: Use a strong, random webhook secret
3. **API Keys**: Rotate API keys regularly
4. **File Permissions**: Set appropriate file permissions
5. **HTTPS**: Always use HTTPS for webhook URLs
6. **Monitoring**: Set up alerts for unusual activity

## Support and Additional Resources

- **Telegram Bot API**: https://core.telegram.org/bots/api
- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **Python-telegram-bot Library**: https://python-telegram-bot.readthedocs.io/

For hosting-specific issues, contact your cPanel hosting provider's support team.

## Differences from Polling Mode

The webhook deployment differs from polling mode in several ways:

1. **No Background Tasks**: The background message checking is replaced by webhook endpoints
2. **Event-Driven**: Bot responds only when Telegram sends updates
3. **Web Application Integration**: The web app sends messages directly via API calls
4. **Resource Efficient**: No continuous polling means lower resource usage
5. **Real-time**: Messages are delivered immediately when sent

This webhook setup is ideal for production environments and shared hosting where background processes aren't suitable.
