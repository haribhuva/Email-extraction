"""
Database Setup Script for EmailDB
==================================
Creates indexes, schema validation rules, and seeds the monitored_emails
collection. Safe to run multiple times (idempotent).

Usage:
    python db_setup.py
"""
import os
import sys
from dotenv import load_dotenv

backend_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(backend_dir)
sys.path.append(root_dir)
sys.path.append(backend_dir)

load_dotenv()

from pymongo import MongoClient, ASCENDING
from pymongo.errors import CollectionInvalid, OperationFailure
from backend.constants import (
    MONGO_DB_URL,
    MONGO_DB_NAME,
    MONGO_RAW_COLLECTION_NAME,
    MONGO_CLEAN_COLLECTION_NAME,
    MONGO_MONITORED_COLLECTION_NAME,
)
from backend.logger import logging


def setup_database():
    """Set up the EmailDB database with proper collections, indexes, and validation."""

    client = MongoClient(MONGO_DB_URL, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    logging.info("Connected to MongoDB successfully.")

    db = client[MONGO_DB_NAME]
    existing_collections = db.list_collection_names()
    logging.info(f"Existing collections: {existing_collections}")

    # ── 1. monitored_emails collection ──────────────────────────────
    if MONGO_MONITORED_COLLECTION_NAME not in existing_collections:
        db.create_collection(MONGO_MONITORED_COLLECTION_NAME)
        logging.info(f"Created collection: {MONGO_MONITORED_COLLECTION_NAME}")
    else:
        logging.info(f"Collection '{MONGO_MONITORED_COLLECTION_NAME}' already exists.")

    monitored_col = db[MONGO_MONITORED_COLLECTION_NAME]

    # Unique index on email_id — prevents duplicate monitored addresses
    monitored_col.create_index(
        [("email_id", ASCENDING)],
        unique=True,
        name="unique_email_id",
    )
    logging.info("Ensured unique index on monitored_emails.email_id")

    # Seed with the current EMAIL_ACCOUNT if not already present
    email_account = os.getenv("EMAIL_ACCOUNT")
    if email_account:
        result = monitored_col.update_one(
            {"email_id": email_account},
            {"$setOnInsert": {"email_id": email_account}},
            upsert=True,
        )
        if result.upserted_id:
            logging.info(f"Seeded monitored_emails with: {email_account}")
        else:
            logging.info(f"monitored_emails already contains: {email_account}")

    # ── 2. Raw_data collection ──────────────────────────────────────
    if MONGO_RAW_COLLECTION_NAME not in existing_collections:
        db.create_collection(MONGO_RAW_COLLECTION_NAME)
        logging.info(f"Created collection: {MONGO_RAW_COLLECTION_NAME}")
    else:
        logging.info(f"Collection '{MONGO_RAW_COLLECTION_NAME}' already exists.")

    raw_col = db[MONGO_RAW_COLLECTION_NAME]

    # Apply JSON Schema Validation to enforce required fields and column types
    # Column order in documents: _id, body, date, folder_type, from_header, id, subject, to_header
    raw_data_validator = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["from_header", "to_header", "date", "subject"],
            "properties": {
                "id": {"bsonType": "string", "description": "IMAP UID"},
                "subject": {"bsonType": "string", "description": "Email subject"},
                "from_header": {"bsonType": "string", "description": "Sender email(s)"},
                "to_header": {"bsonType": "string", "description": "Recipient email(s)"},
                "date": {"bsonType": "string", "description": "Email date"},
                "body": {"bsonType": "string", "description": "Email body text"},
                "folder_type": {
                    "bsonType": "string",
                    "enum": ["receive", "send"],
                    "description": "INBOX=receive, Sent=send",
                },
            },
        }
    }

    try:
        db.command("collMod", MONGO_RAW_COLLECTION_NAME, validator=raw_data_validator)
        logging.info(f"Applied JSON Schema validation to {MONGO_RAW_COLLECTION_NAME}")
    except OperationFailure as e:
        logging.warning(f"Could not apply validation to {MONGO_RAW_COLLECTION_NAME}: {e}")

    # Indexes for query performance
    raw_col.create_index([("from_header", ASCENDING)], name="idx_from_header")
    raw_col.create_index([("to_header", ASCENDING)], name="idx_to_header")
    raw_col.create_index([("date", ASCENDING)], name="idx_date")
    logging.info(f"Ensured indexes on {MONGO_RAW_COLLECTION_NAME}")

    # ── 3. Clean_data collection ────────────────────────────────────
    if MONGO_CLEAN_COLLECTION_NAME not in existing_collections:
        db.create_collection(MONGO_CLEAN_COLLECTION_NAME)
        logging.info(f"Created collection: {MONGO_CLEAN_COLLECTION_NAME}")
    else:
        logging.info(f"Collection '{MONGO_CLEAN_COLLECTION_NAME}' already exists.")

    clean_col = db[MONGO_CLEAN_COLLECTION_NAME]

    # Column order: type, date, time, name, company_name, from_header, to_header,
    #               subject, mail_body, contact, _id
    clean_data_validator = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["from_header", "to_header", "date", "subject"],
            "properties": {
                "type": {
                    "bsonType": "string",
                    "enum": ["receive", "send"],
                    "description": "Email direction",
                },
                "date": {"bsonType": "string", "description": "Formatted date"},
                "time": {"bsonType": "string", "description": "Formatted time"},
                "name": {"bsonType": ["string", "null"], "description": "Sender/Recipient name"},
                "company_name": {"bsonType": ["string", "null"], "description": "Derived company"},
                "from_header": {"bsonType": "string", "description": "Sender email(s)"},
                "to_header": {"bsonType": "string", "description": "Recipient email(s)"},
                "subject": {"bsonType": "string", "description": "Cleaned subject"},
                "mail_body": {"bsonType": "string", "description": "Cleaned body"},
                "contact": {"bsonType": ["string", "null"], "description": "Phone/email contacts"},
            },
        }
    }

    try:
        db.command("collMod", MONGO_CLEAN_COLLECTION_NAME, validator=clean_data_validator)
        logging.info(f"Applied JSON Schema validation to {MONGO_CLEAN_COLLECTION_NAME}")
    except OperationFailure as e:
        logging.warning(f"Could not apply validation to {MONGO_CLEAN_COLLECTION_NAME}: {e}")

    # Deduplication index for Clean_data
    clean_col.create_index(
        [("date", ASCENDING), ("time", ASCENDING), ("from_header", ASCENDING), ("subject", ASCENDING)],
        name="idx_dedup_key",
    )
    # Indexes for O(log N + K) UI queries
    clean_col.create_index([("from_header", ASCENDING)], name="idx_clean_from")
    clean_col.create_index([("to_header", ASCENDING)], name="idx_clean_to")
    clean_col.create_index([("date", -1)], name="idx_clean_date_desc")
    logging.info(f"Ensured indexes on {MONGO_CLEAN_COLLECTION_NAME}")

    # ── Summary ─────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  DATABASE SETUP COMPLETE")
    print("=" * 60)
    print(f"  Database:    {MONGO_DB_NAME}")
    print(f"  Collections: {db.list_collection_names()}")
    print(f"  Monitored:   {list(monitored_col.find({}, {'_id': 0}))}")
    print("=" * 60 + "\n")

    client.close()


if __name__ == "__main__":
    setup_database()
