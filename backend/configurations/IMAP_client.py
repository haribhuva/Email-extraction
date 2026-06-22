import os
import sys
import imaplib
import time
import ssl
import json

from backend.logger import logging
from backend.exception import MyException

from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google.auth.transport.requests import Request
from cryptography.fernet import Fernet

from backend.constants import (
    IMAP_SCOPES,
    IMAP_SERVER,
)

class IMAPClient:
    def __init__(self):
        pass

    def get_client(self, email_account: str):
        """
        Establish IMAP connection for a specific Gmail account.
        Returns:
            (imap_connection, oauth_credentials)
        """
        try:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            service_account_file = os.path.join(base_dir, "credentitals", "service_accont_key.json")
            
            if not os.path.exists(service_account_file):
                raise MyException(f"Service account key not found at {service_account_file}", sys)

            logging.info(f"Authenticating via Service Account for {email_account} directly from file.")
            
            credentials = ServiceAccountCredentials.from_service_account_file(
                service_account_file,
                scopes=IMAP_SCOPES
            )
            credentials = credentials.with_subject(email_account)
            
            # Refresh to get a token
            credentials.refresh(Request())

            auth_string = f"user={email_account}\1auth=Bearer {credentials.token}\1\1"

            max_retries = 3
            for attempt in range(max_retries):
                try:
                    context = ssl.create_default_context()
                    imap_conn = imaplib.IMAP4_SSL(IMAP_SERVER, ssl_context=context)
                    imap_conn.authenticate("XOAUTH2", lambda _: auth_string.encode())
                    
                    logging.info(f"IMAP connection established for {email_account}")
                    return imap_conn, credentials
                except Exception as e:
                    logging.warning(f"IMAP connection attempt {attempt + 1} failed: {e}")
                    if attempt == max_retries - 1:
                        raise e
                    time.sleep(2)

        except Exception as e:
            raise MyException(
                f"IMAP setup failed for {email_account}: {e}",
                sys
            )