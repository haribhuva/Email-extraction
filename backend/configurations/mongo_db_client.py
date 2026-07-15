import os
import sys
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ConfigurationError, OperationFailure
from typing import Optional
from backend.constants import MONGO_DB_URL
from backend.logger import logging
from backend.exception import MyException

def get_mongo_db():
    try:
        client = MongoClient(MONGO_DB_URL, serverSelectionTimeoutMS=6000)
        
        client.admin.command('ping')
        logging.info("DB client connected successfully")
        
        return client

    except Exception as e:
        raise MyException(f"Failed to connect to MongoDB: {e}")