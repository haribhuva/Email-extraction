import os
import sys
import json
import email
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from email.header import decode_header
from backend.logger import logging
from backend.entity.config_entity import DataIngestionConfig
from backend.entity.artifact_entity import DataIngestionArtifact, ClientEstablishmentArtifact

logger = logging.getLogger("data_ingestion")

class DataIngestionComponent:
    def __init__(self, config: DataIngestionConfig, client_artifact: ClientEstablishmentArtifact):
        self.config = config
        self.client_artifact = client_artifact

    def decode_mime_words(self, s):
        """Decode MIME encoded strings into readable string"""
        if not s:
            return ""
        decoded_words = decode_header(s)
        out = ""
        for word, encoding in decoded_words:
            if isinstance(word, bytes):
                try:
                    out += word.decode(encoding or "utf-8")
                except Exception:
                    out += word.decode("utf-8", errors="ignore")
            else:
                out += word
        return out

    def get_email_body(self, msg):
        """Extract the email body, preferring plain text over HTML"""
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))

                if content_type == "text/plain" and "attachment" not in content_disposition:
                    try:
                        body += part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="ignore")
                    except Exception:
                        pass
        else:
            try:
                body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="ignore")
            except Exception:
                pass
        
        return body

    def process_folder(self, imap_conn, folder_name, email_type):
        """Scrape a specific folder and return a list of RAW extracted emails."""
        raw_emails = []
        try:
            logger.info(f"Selecting folder: {folder_name}")
            status, messages = imap_conn.select(folder_name)
            
            if status != 'OK':
                logger.warning(f"Failed to select {folder_name}. Status: {status}. Skipping...")
                return []

            logger.info(f"Searching for all emails in {folder_name}...")
            status, email_ids = imap_conn.search(None, 'ALL')
            
            if status != 'OK' or not email_ids[0]:
                logger.info(f"No emails found in {folder_name}.")
                return []

            email_id_list = email_ids[0].split()
            
            logger.info(f"Found {len(email_id_list)} emails in {folder_name}. Starting fetch...")

            for index, e_id in enumerate(email_id_list):
                try:
                    res, msg_data = imap_conn.fetch(e_id, '(RFC822)')
                    if res != 'OK':
                        continue
                    
                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            msg = email.message_from_bytes(response_part[1])
                            
                            raw_emails.append({
                                "id": e_id.decode("utf-8"),
                                "subject": self.decode_mime_words(msg.get("Subject", "")),
                                "from_header": self.decode_mime_words(msg.get("From", "")),
                                "to_header": self.decode_mime_words(msg.get("To", "")),
                                "date": msg.get("Date", ""),
                                "body": self.get_email_body(msg),
                                "folder_type": email_type
                            })
                            
                    if (index + 1) % 50 == 0:
                        logger.info(f"Fetched {index + 1}/{len(email_id_list)} emails from {folder_name}...")
                        
                except Exception as e:
                    logger.warning(f"Error fetching email {e_id} in {folder_name}: {e}")

            logger.info(f"Successfully fetched {len(raw_emails)} raw emails from {folder_name}.")
            return raw_emails
        except Exception as e:
            raise Exception(f"Error processing folder {folder_name}: {e}") from e

    def initiate_data_ingestion(self) -> DataIngestionArtifact:
        try:
            logger.info("Starting Data Ingestion Component...")
            imap_conn = self.client_artifact.imap_connection

            all_emails = []

            # Fetch INBOX (Receive)
            inbox_emails = self.process_folder(imap_conn, 'INBOX', 'receive')
            all_emails.extend(inbox_emails)

            # Fetch Sent Mail (Send)
            sent_emails = self.process_folder(imap_conn, '"[Gmail]/Sent Mail"', 'send')
            all_emails.extend(sent_emails)

            logger.info(f"Total raw emails fetched across all folders: {len(all_emails)}")

            # Create artifacts directory
            os.makedirs(self.config.data_ingestion_dir, exist_ok=True)

            logger.info(f"Saving fetched raw data to: {self.config.data_ingestion_file_path}")
            with open(self.config.data_ingestion_file_path, "w", encoding="utf-8") as f:
                json.dump(all_emails, f, indent=4, ensure_ascii=False)

            data_ingestion_artifact = DataIngestionArtifact(
                ingested_emails_file_path=self.config.data_ingestion_file_path
            )

            logger.info("Data Ingestion Component completed successfully.")
            return data_ingestion_artifact

        except Exception as e:
            raise Exception(f"Error occurred during Data Ingestion: {e}") from e

