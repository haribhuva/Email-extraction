import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from logger import logging
from exception import MyException
import gspread
from google.oauth2.credentials import Credentials as OAuth2Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.auth.exceptions import GoogleAuthError

from constants import (
    SHEETS_SCOPES,
    SHEET_TOKEN_FILE_NAME,
    SHEET_CREDS_FILE_NAME
)

class GoogleSheetClient:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.credentials_dir = os.path.join(self.base_dir, 'credentials')
        self.sheet_credentials_path = os.path.join(self.credentials_dir, SHEET_CREDS_FILE_NAME)

    def get_client(self):
        """Authenticates and returns a Google Sheets client using OAuth2 credentials."""
        if not os.path.exists(self.sheet_credentials_path):
            raise FileNotFoundError(f"Google Sheet credentials file not found at {self.sheet_credentials_path}")

        credentials = None
        token_path = os.path.join(self.credentials_dir, SHEET_TOKEN_FILE_NAME)
        
        if os.path.exists(token_path):
            credentials = OAuth2Credentials.from_authorized_user_file(token_path, SHEETS_SCOPES)
            
        try:
            if not credentials or not credentials.valid:
                if credentials and credentials.expired and credentials.refresh_token:
                    logging.info("Refreshing Google Sheets access token...")
                    credentials.refresh(Request())
                else:
                    logging.info("Initiating local server for Google Sheets OAuth2 login...")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.sheet_credentials_path, SHEETS_SCOPES)
                    credentials = flow.run_local_server(port=0)
                with open(token_path, 'w') as token:
                    token.write(credentials.to_json())
            
            logging.info("Authorizing the gspread client...")
            client = gspread.authorize(credentials)
            logging.info("Google Sheets Client successfully authenticated.")
            return client, credentials

        except FileNotFoundError as e:
            raise MyException(f"Google Sheets Credentials file not found: {e}", sys)

        except GoogleAuthError as e:
            raise MyException(f"Google Authentication failed for Google Sheets: {e}", sys)

        except gspread.exceptions.GSpreadException as e:
            raise MyException(f"GSpread related error occurred: {e}", sys)

        except Exception as e:
            raise MyException(f"Unexpected error while setting up Google Sheets client: {e}", sys)