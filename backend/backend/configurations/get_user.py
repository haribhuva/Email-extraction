from pymongo import MongoClient
from google.oauth2 import service_account
from googleapiclient.discovery import build
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from backend.constants import EMAIL_ACCOUNT, MONGO_DB_URL, MONGO_DB_NAME, MONGO_MONITORED_COLLECTION_NAME

class DomainUserManager:
    def __init__(self, email_account, db_url, db_name, collection_name):
        """Initialize Google Admin Service and MongoDB connection."""
        self.scopes = ["https://www.googleapis.com/auth/admin.directory.user.readonly"]
        self.creds_path = os.path.join(os.path.dirname(__file__), '..', 'credentitals', 'service_accont_key.json')
        
        # Initialize Google Admin SDK Service
        creds = service_account.Credentials.from_service_account_file(
            self.creds_path,
            scopes=self.scopes,
            subject=email_account
        )
        self.service = build("admin", "directory_v1", credentials=creds)
        
        # Initialize MongoDB
        self.mongo_client = MongoClient(db_url)
        self.db = self.mongo_client[db_name]
        self.collection = self.db[collection_name]

    def get_domain_users(self):
        """Fetch all users from Google Workspace."""
        users_data = []
        page_token = None

        while True:
            res = self.service.users().list(
                customer="my_customer",
                pageToken=page_token,
                orderBy="email"
            ).execute()

            for u in res.get("users", []):
                users_data.append({
                    "email": u.get("primaryEmail"),
                    "name": u.get("name", {}).get("fullName"),
                    "suspended": u.get("suspended"),
                    "lastLogin": u.get("lastLoginTime"),
                    "orgUnit": u.get("orgUnitPath")
                })

            page_token = res.get("nextPageToken")
            if not page_token:
                break
                
        return users_data

    def save_to_mongo(self, users_data):
        """Save user records to MongoDB."""
        if isinstance(users_data, dict):
            users_data = [users_data]

        saved_users = []
        for user in users_data:
            if "email" in user:
                self.collection.update_one(
                    {"email": user["email"]},
                    {"$set": user},
                    upsert=True
                )
                saved_users.append(user)
                
        return saved_users
        
    def close(self):
        """Close database connection."""
        self.mongo_client.close()

if __name__ == "__main__":
    manager = DomainUserManager(
        email_account=EMAIL_ACCOUNT,
        db_url=MONGO_DB_URL,
        db_name=MONGO_DB_NAME,
        collection_name=MONGO_MONITORED_COLLECTION_NAME
    )
    
    try:
        print("Fetching users from Google Workspace...")
        users = manager.get_domain_users()
        print(f"Found {len(users)} users. Saving to DB...")
        
        saved = manager.save_to_mongo(users)
        print(f"Successfully saved {len(saved)} users to MongoDB.")
    finally:
        manager.close()