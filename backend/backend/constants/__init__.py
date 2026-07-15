from dotenv import load_dotenv
import os
from from_root import from_root

load_dotenv()

EMAIL_ACCOUNT = os.getenv("EMAIL_ACCOUNT")

# Google IMAP Constants
IMAP_SERVER = 'imap.gmail.com'
IMAP_SCOPES = ['https://mail.google.com/']

# File path constants
EMAIL_CREDS_FILE_NAME = 'Gmail_API.json'

PIPELINE_NAME = "email_extraction_pipeline"
BATCH_FETCH_SIZE: int = 10

# Data Validation constants
CLEAN_DATA_SCHEMA_FILE_PATH: str = os.path.join(from_root(), "backend", "yamls", "clean_data_schema.yaml")
RAW_DATA_SCHEMA_FILE_PATH: str = os.path.join(from_root(), "backend", "yamls", "raw_data_schema.yaml")

# MongoDB constants
MONGO_DB_URL = os.getenv("MONGO_DB_URL", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "EmailDB")
MONGO_RAW_COLLECTION_NAME = os.getenv("MONGO_RAW_COLLECTION_NAME", "Raw_data")
MONGO_CLEAN_COLLECTION_NAME = os.getenv("MONGO_CLEAN_COLLECTION_NAME", "Clean_data")
MONGO_MONITORED_COLLECTION_NAME = os.getenv("MONGO_MONITORED_COLLECTION_NAME", "monitored_emails")
MONGO_CLEAN_WITH_CONTACT_COLLECTION = os.getenv("MONGO_CLEAN_WITH_CONTACT_COLLECTION", "clean_with_contact")
MONGO_CONTACTS_COLLECTION = os.getenv("MONGO_CONTACTS_COLLECTION", "Contacts")