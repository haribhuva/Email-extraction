import os
import sys
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from backend.logger import logging
from backend.exception import MyException

GMAIL_SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

class GmailClient:
    def __init__(self):
        pass

    def get_client(self, email_account: str):
        """
        Establish Gmail API connection for a specific Google Workspace account using Domain-Wide Delegation.
        Returns:
            (gmail_service, oauth_credentials)
        """
        try:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            # Matching the typo from IMAP_client.py to ensure it finds the file
            service_account_file = os.path.join(base_dir, "credentitals", "service_accont_key.json")
            
            if not os.path.exists(service_account_file):
                # Fallback to correct spelling just in case
                service_account_file = os.path.join(base_dir, "credentials", "service_accont_key.json")
                if not os.path.exists(service_account_file):
                    raise MyException(f"Service account key not found at {service_account_file}", sys)

            logging.info(f"Authenticating Gmail API via Service Account for {email_account}.")
            
            credentials = ServiceAccountCredentials.from_service_account_file(
                service_account_file,
                scopes=GMAIL_SCOPES
            )
            # Domain-wide delegation
            credentials = credentials.with_subject(email_account)
            
            # Build the Gmail service
            gmail_service = build('gmail', 'v1', credentials=credentials)
            
            logging.info(f"Gmail API connection established for {email_account}")
            return gmail_service, credentials

        except Exception as e:
            raise MyException(
                f"Gmail API setup failed for {email_account}: {e}",
                sys
            )
