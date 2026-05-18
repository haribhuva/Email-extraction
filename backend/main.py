import os
import sys

# Ensure backend directory is in the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from logger import logging
from configurations.IMAP_client import IMAPClient
from configurations.google_sheet_client import GoogleSheetClient
from constants import GOOGLE_SPREAD_SHEET_ID, SHEET_NAME

logger = logging.getLogger(__name__)

def test_imap_auth():
    logger.info("Starting IMAP Authentication test...")
    try:
        imap_client = IMAPClient()
        conn, creds = imap_client.get_client()
        logger.info("Testing connection by selecting the INBOX...")
        status, response = conn.select('INBOX')
        if status == 'OK':
            logger.info("Successfully selected INBOX.")
        else:
            logger.warning(f"Failed to select INBOX. Response: {response}")
        
        logger.info("Logging out from IMAP...")
        conn.logout()
        logger.info("IMAP test completed successfully.")
        return True
    except Exception as e:
        logger.error(f"IMAP Auth Test Failed: {e}", exc_info=True)
        return False

def test_google_sheets_auth():
    logger.info("Starting Google Sheets Authentication test...")
    try:
        gs_client = GoogleSheetClient()
        client = gs_client.get_client()
        
        # Test basic sheet operation
        logger.info(f"Attempting to open Spreadsheet ID: {GOOGLE_SPREAD_SHEET_ID}")
        spreadsheet = client.open_by_key(GOOGLE_SPREAD_SHEET_ID)
        
        logger.info(f"Attempting to accessing Worksheet: {SHEET_NAME}")
        worksheet = spreadsheet.worksheet(SHEET_NAME)
        
        logger.info("Successfully connected to Google Sheets and accessed the worksheet.")
        return True
    except Exception as e:
        logger.error(f"Google Sheets Auth Test Failed: {e}", exc_info=True)
        return False

def main():
    logger.info("--- Starting Verification Flow ---")
    
    imap_success = test_imap_auth()
    logger.info("-" * 40)
    sheet_success = test_google_sheets_auth()
    
    logger.info("-" * 40)
    logger.info("--- Verification Results ---")
    logger.info(f"IMAP Auth:      {'SUCCESS' if imap_success else 'FAILED'}")
    logger.info(f"Sheets Auth:    {'SUCCESS' if sheet_success else 'FAILED'}")
    
    if not (imap_success and sheet_success):
        logger.error("One or more tests failed. Check the logs above for details.")
    else:
        logger.info("All authentication flows are working correctly!")

if __name__ == "__main__":
    main()