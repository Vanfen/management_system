# Accounting App

A FastAPI-based accounting application with HTML, CSS, and JavaScript support.

## Project Structure

```
app/
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── script.js
├── templates/
│   └── index.html
└── main.py
requirements.txt
```

## Setup

1. Create a virtual environment:
   ```
   python -m venv venv
   ```

2. Activate the virtual environment:
   - Windows: `venv\Scripts\activate`
   - Mac/Linux: `source venv/bin/activate`

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

## Running the Application

To run the application, use the following command:

```
uvicorn app.main:app --reload
```

The application will be available at http://127.0.0.1:8000 