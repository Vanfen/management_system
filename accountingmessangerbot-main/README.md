# Accounting Telegram Bot

A professional Telegram bot that connects customers with accountants through your web application. The bot handles customer authentication with tokens and facilitates seamless bidirectional communication between customers and accountants.

## Features

- Token-based authentication to connect customers with accountants
- Bidirectional messaging between customers and accountants
- Support for text messages, documents, and photos
- Real-time message delivery
- Error handling and logging

## Requirements

- Python 3.9+
- A Telegram bot token (obtained from BotFather)
- A web application with API endpoints for integration

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/accounting-tg-bot.git
cd accounting-tg-bot
```

2. Create and activate a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the project root with the following configuration:
```
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
API_BASE_URL=https://your-web-app.com/api
API_KEY=your_web_app_api_key
LOG_LEVEL=INFO
```

## API Integration Requirements

Your web application should provide the following API endpoints:

1. `POST /verify-token` - Verifies a customer token and returns accountant info
2. `POST /register-customer` - Registers a customer with their Telegram information
3. `POST /customer/send-message` - Sends a message from a customer to their accountant
4. `GET /customer/messages` - Gets new messages from an accountant for a customer
5. `POST /mark-delivered` - Marks a message as delivered

Each API endpoint should accept and return JSON data as described in the `api_client.py` file.

## Running the Bot

To run the bot locally for development:

```bash
python bot.py
```

## Deployment

### Deploying to a VPS

1. Set up a VPS with Python installed
2. Clone the repository and install dependencies
3. Set up environment variables
4. Use a process manager like Supervisor or PM2 to keep the bot running

Example Supervisor configuration:
```
[program:accounting-bot]
command=/path/to/venv/bin/python /path/to/accounting-tg-bot/bot.py
directory=/path/to/accounting-tg-bot
autostart=true
autorestart=true
stderr_logfile=/var/log/accounting-bot.err.log
stdout_logfile=/var/log/accounting-bot.out.log
user=your_username
```

### Deploying to Heroku

1. Create a Procfile:
```
worker: python bot.py
```

2. Create a runtime.txt:
```
python-3.9.7
```

3. Deploy to Heroku:
```bash
heroku create accounting-tg-bot
git push heroku main
```

4. Set environment variables:
```bash
heroku config:set TELEGRAM_BOT_TOKEN=your_telegram_bot_token
heroku config:set API_BASE_URL=https://your-web-app.com/api
heroku config:set API_KEY=your_web_app_api_key
```

5. Scale the worker:
```bash
heroku ps:scale worker=1
```

## Security Considerations

- Never expose your bot token or API key
- Implement rate limiting on your web application API
- Validate all incoming data from Telegram users
- Implement proper authentication for API endpoints
- Consider encrypting sensitive data

## License

[MIT License](LICENSE) 