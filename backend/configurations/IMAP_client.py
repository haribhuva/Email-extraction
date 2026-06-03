import os
import sys
import imaplib
import time
import ssl

from backend.logger import logging
from backend.exception import MyException

from google.oauth2.credentials import Credentials as OAuth2Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

from backend.constants import (
    IMAP_SCOPES,
    IMAP_SERVER,
    EMAIL_CREDS_FILE_NAME,
)

class IMAPClient:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.creds_dir = os.path.join(self.base_dir, 'credentials')
        self.token_dir = os.path.join(self.creds_dir, 'tokens')
        self.client_secret_path = os.path.join(self.creds_dir, EMAIL_CREDS_FILE_NAME)

        os.makedirs(self.token_dir, exist_ok=True)

    def get_client(self, email_account: str):
        """
        Establish IMAP connection for a specific Gmail account.
        Returns:
            (imap_connection, oauth_credentials)
        """
        credentials = None
        token_path = os.path.join(self.token_dir, f"{email_account}.json")

        try:
            if os.path.exists(token_path):
                credentials = OAuth2Credentials.from_authorized_user_file(
                    token_path, IMAP_SCOPES
                )

            if not credentials or not credentials.valid:
                if credentials and credentials.expired and credentials.refresh_token:
                    logging.info(f"Refreshing IMAP token for {email_account}")
                    try:
                        credentials.refresh(Request())
                    except Exception as refresh_error:
                        logging.warning(f"Failed to refresh token: {refresh_error}")
                        if os.path.exists(token_path):
                            os.remove(token_path)
                            logging.info(f"Deleted expired token at {token_path}. Please restart script to re-authenticate.")
                        raise MyException(f"Token expired/revoked. Please re-run to authenticate again. Details: {refresh_error}", sys)
                else:
                    logging.info(f"Starting OAuth flow for {email_account}")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.client_secret_path,
                        IMAP_SCOPES
                    )
                    credentials = flow.run_local_server(port=0)

                with open(token_path, "w") as f:
                    f.write(credentials.to_json())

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