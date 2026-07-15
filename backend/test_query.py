from pymongo import MongoClient
import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env file in backend directory
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

# pyrefly: ignore [missing-import]
from constants import MONGO_DB_URL, MONGO_DB_NAME, MONGO_CLEAN_COLLECTION_NAME

client = MongoClient(MONGO_DB_URL)
db = client[MONGO_DB_NAME]
col = db[MONGO_CLEAN_COLLECTION_NAME]

print("Total documents in Clean_data:", col.count_documents({}))
doc = col.find_one()
if doc:
    print("Sample document keys:", list(doc.keys()))
    print("monitored_email in doc?", "monitored_email" in doc)
    
print("Distinct monitored_emails:", col.distinct("monitored_email"))

# Test aggregation
pipeline = [
    { "$group": {
        "_id": {
            "from_header": "$from_header",
            "to_header": "$to_header"
        },
        "count": { "$sum": 1 }
    }},
    { "$sort": { "count": -1 } },
    { "$limit": 5 }
]
results = list(col.aggregate(pipeline))
print("Aggregation results:", results)
