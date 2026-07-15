"""
Monitored Emails Client
========================
Provides validation logic to ensure that emails in Raw_data and Clean_data
always reference at least one email_id from the monitored_emails collection.
"""
import os
import sys
import re
from email.utils import getaddresses

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.constants import MONGO_DB_NAME, MONGO_MONITORED_COLLECTION_NAME
from backend.configurations.mongo_db_client import get_mongo_db
from backend.logger import logging


class MonitoredEmailsClient:
    """Validates email records against the monitored_emails collection.

    Usage:
        client = MonitoredEmailsClient()
        if client.validate_email_record(from_header, to_header):
            # at least one monitored email found — safe to insert
    """

    def __init__(self):
        mongo_client = get_mongo_db()
        db = mongo_client[MONGO_DB_NAME]
        collection = db[MONGO_MONITORED_COLLECTION_NAME]
        self._monitored_emails = {
            doc["email_id"].strip().lower()
            for doc in collection.find({}, {"email_id": 1, "_id": 0})
            if doc.get("email_id")
        }
        logging.info(
            f"MonitoredEmailsClient loaded {len(self._monitored_emails)} "
            f"monitored email(s): {self._monitored_emails}"
        )

    @property
    def monitored_emails(self) -> set[str]:
        """Return the current set of monitored email addresses (lowercase)."""
        return self._monitored_emails

    @staticmethod
    def extract_emails_from_header(header: str) -> list[str]:
        """Parse an RFC 2822 header string into a list of clean email addresses.

        Handles formats like:
            - "Alice <alice@foo.com>"
            - "alice@foo.com, bob@bar.com"
            - "Alice <alice@foo.com>, Bob <bob@bar.com>"
        """
        if not header:
            return []

        addresses = getaddresses([str(header)])
        emails = [
            email_addr.strip().lower()
            for _, email_addr in addresses
            if email_addr and "@" in email_addr
        ]

        # Fallback: regex scan for cases where getaddresses misses raw addresses
        if not emails:
            emails = [
                m.lower()
                for m in re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', header)
            ]

        return emails

    def validate_email_record(self, from_header: str, to_header: str) -> bool:
        """Check if at least one email in from_header OR to_header is monitored.

        Args:
            from_header: The raw From header string (may contain multiple addresses).
            to_header:   The raw To header string (may contain multiple addresses).

        Returns:
            True if at least one monitored email_id is found in either header.
        """
        from_emails = self.extract_emails_from_header(from_header)
        to_emails = self.extract_emails_from_header(to_header)

        all_emails = set(from_emails + to_emails)
        matched = all_emails & self._monitored_emails

        return len(matched) > 0
