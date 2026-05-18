from dotenv import load_dotenv
import os
from datetime import date

load_dotenv()

GOOGLE_SPREAD_SHEET_ID = os.getenv("GOOGLE_SPREAD_SHEET_ID")
SHEET_NAME = os.getenv("SHEET_NAME")
EMAIL_ACCOUNT = os.getenv("EMAIL_ACCOUNT")

# Google IMAP Constants
IMAP_SERVER = 'imap.gmail.com'
IMAP_SCOPES = ['https://mail.google.com/']

# Google Sheets Constants
SHEETS_SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

# File path constants
TOKEN_FILE_NAME = 'token.json'
SHEET_TOKEN_FILE_NAME = 'sheet_token.json'
EMAIL_CREDS_FILE_NAME = 'Gmail_API.json'
SHEET_CREDS_FILE_NAME = 'Gmail_API.json'