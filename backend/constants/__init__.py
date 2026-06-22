from dotenv import load_dotenv
import os
from datetime import date
from from_root import from_root

import re

load_dotenv()

MONGO_DB_URL = os.getenv("MONGO_DB_URL")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME")
MONGO_RAW_COLLECTION_NAME = os.getenv("MONGO_RAW_COLLECTION_NAME")
MONGO_CLEAN_COLLECTION_NAME = os.getenv("MONGO_CLEAN_COLLECTION_NAME")
MONGO_MONITORED_COLLECTION_NAME = os.getenv("MONGO_MONITORED_COLLECTION_NAME")
GEMINI_API = os.getenv("GEMINI_API")

GOOGLE_SPREAD_SHEET_ID = os.getenv("GOOGLE_SPREAD_SHEET_ID")
# Extract spreadsheet key if a full URL was provided instead of just the ID
if GOOGLE_SPREAD_SHEET_ID and "docs.google.com" in GOOGLE_SPREAD_SHEET_ID:
    match = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', GOOGLE_SPREAD_SHEET_ID)
    if match:
        GOOGLE_SPREAD_SHEET_ID = match.group(1)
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
SHEET_TOKEN_FILE_NAME = 'sheet_token.json'
EMAIL_CREDS_FILE_NAME = 'Gmail_API.json'
SHEET_CREDS_FILE_NAME = 'google_sheet_api.json'


PIPELINE_NAME = "email_extraction_pipeline"
ARTIFACT_DIR = os.path.join(from_root(), 'artifacts')

# Data Ingestion constants
DATA_INGESTION_DIR_NAME: str = "data_ingestion"
DATA_INGESTION_SHEET_NAME: str = "raw_data"

# Data Transformation constants
DATA_TRANSFORMATION_DIR_NAME: str = "data_transformation"
DATA_TRANSFORMATION_FILE_NAME: str = "processed_emails.json"
DATA_TRANSFORMATION_SHEET_NAME: str = "clean_data_sheet"

# Data Validation constants
DATA_VALIDATION_DIR_NAME: str = "data_validation"
DATA_VALIDATION_REPORT_FILE_NAME: str = "validation_report.yaml"
CLEAN_DATA_SCHEMA_FILE_PATH: str = os.path.join(from_root(), "backend", "yamls", "clean_data_schema.yaml")
RAW_DATA_SCHEMA_FILE_PATH: str = os.path.join(from_root(), "backend", "yamls", "raw_data_schema.yaml")


# Data Exporter constants
DATA_EXPORTER_DIR_NAME: str = "data_exporter"
DATA_EXPORTER_REPORT_FILE_NAME: str = "export_report.yaml"
WORKSHEET_NAME: str = "Email_data"
CLEAR_EXISTING_SHEET_DATA: bool = False

FOLDER_PATHS_FOR_HALF_PIPELINE: list[str] = []