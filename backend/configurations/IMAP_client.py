import os
import sys
from logger import logging
from exception import MyException
import imaplib
from google.oauth2.credentials import Credentials as OAuth2Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.auth.exceptions import GoogleAuthError

from constants import (
    IMAP_SCOPES,
    IMAP_SERVER,
    TOKEN_FILE_NAME,
    EMAIL_CREDS_FILE_NAME,
    EMAIL_ACCOUNT
)

class IMAPClient:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.creds_dir = os.path.join(self.base_dir, 'credentials')
        self.email_creds_path = os.path.join(self.creds_dir, EMAIL_CREDS_FILE_NAME)
        
    def get_client(self):
        """Authenticates and returns an IMAP client using the email credentials (OAuth2)."""
        creds = None
        token_path = os.path.join(self.creds_dir, TOKEN_FILE_NAME)
        
        if os.path.exists(token_path):
            creds = OAuth2Credentials.from_authorized_user_file(token_path, IMAP_SCOPES)
            
        try:
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    logging.info("Refreshing IMAP access token...")
                    creds.refresh(Request())
                else:
                    logging.info("Initiating local server for IMAP OAuth2 login...")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.email_creds_path, IMAP_SCOPES)
                    creds = flow.run_local_server(port=0)
                with open(token_path, 'w') as token:
                    token.write(creds.to_json())

            logging.info(f"Connecting to {IMAP_SERVER} over SSL...")
            imap_conn = imaplib.IMAP4_SSL(IMAP_SERVER)
            auth_string = 'user=%s\1auth=Bearer %s\1\1' % (
                EMAIL_ACCOUNT,
                creds.token
            )
            imap_conn.authenticate('XOAUTH2', lambda x: auth_string.encode('utf-8'))
            
            logging.info("IMAP Client setup completed successfully.")
            return imap_conn, creds

        except FileNotFoundError as e:
            raise MyException(f"IMAP Credentials file not found: {e}", sys)
        
        except GoogleAuthError as e:
            raise MyException(f"Google Authentication failed for IMAP: {e}", sys)
        
        except imaplib.IMAP4.error as e:
            raise MyException(f"IMAP protocol error occurred: {e}", sys)
        
        except Exception as e:
            raise MyException(f"Unexpected error while setting up IMAP client: {e}", sys)
