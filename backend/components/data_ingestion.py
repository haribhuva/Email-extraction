import os
import sys
import json
import yaml
import email
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from email.header import decode_header
from backend.constants import GOOGLE_SPREAD_SHEET_ID, RAW_DATA_SCHEMA_FILE_PATH, DATA_INGESTION_SHEET_NAME
from backend.logger import logging
from backend.exception import MyException
from backend.entity.config_entity import DataIngestionConfig
from backend.entity.artifact_entity import DataIngestionArtifact, ClientEstablishmentArtifact

class DataIngestionComponent:
    def __init__(self, data_ingestion_config: DataIngestionConfig,
                 client_establishment_artifact: ClientEstablishmentArtifact):
        self.data_ingestion_config = data_ingestion_config
        self.client_artifact = client_establishment_artifact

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
        
        raw_emails = []
    
        try:
            logging.info(f"Selecting folder: {folder_name}")
    
            status, select_data = imap_conn.select(folder_name, readonly=True)
    
            if status != "OK":
                logging.warning(
                    f"Failed to select folder {folder_name}. "
                    f"Response: {select_data}"
                )
                return []
    
            # Use UID search instead of sequence numbers
            status, uid_data = imap_conn.uid("search", None, "ALL")
    
            if status != "OK":
                logging.warning(
                    f"UID search failed in {folder_name}. "
                    f"Response: {uid_data}"
                )
                return []
    
            if not uid_data or not uid_data[0]:
                logging.info(f"No emails found in {folder_name}")
                return []
    
            uid_list = uid_data[0].split()
    
            total = len(uid_list)
    
            logging.info(
                f"Found {total} emails in {folder_name}"
            )
    
            for index, uid in enumerate(uid_list, start=1):
            
                try:
                    # Proper IMAP syntax
                    res, msg_data = imap_conn.uid(
                        "fetch",
                        uid,
                        "(BODY.PEEK[])"
                    )
    
                    if res != "OK":
                        logging.warning(
                            f"Fetch failed for UID {uid!r}. "
                            f"Response: {msg_data}"
                        )
                        continue
                    
                    raw_email_bytes = None
    
                    for response_part in msg_data:
                    
                        if (
                            isinstance(response_part, tuple)
                            and len(response_part) >= 2
                        ):
                            raw_email_bytes = response_part[1]
                            break
                        
                    if not raw_email_bytes:
                        logging.warning(
                            f"No email body returned for UID {uid!r}"
                        )
                        continue
                    
                    try:
                        msg = email.message_from_bytes(raw_email_bytes)
                    except Exception:
                        logging.exception(
                            f"Failed to parse raw email for UID {uid!r}"
                        )
                        continue
                    
                    # Body parsing should NEVER kill whole email
                    try:
                        body = self.get_email_body(msg)
                    except Exception:
                        logging.exception(
                            f"Body extraction failed for UID {uid!r}"
                        )
                        body = ""
    
                    try:
                        email_record = {
                            "id": uid.decode(errors="replace"),
                            "date": msg.get("Date", ""),
                            "from_header": self.decode_mime_words(
                                msg.get("From", "")
                                ),
                            "from_header": self.decode_mime_words(
                                msg.get("From", "")
                                ),
                            "subject": self.decode_mime_words(
                                msg.get("Subject", "")
                                ),
                            "folder_type": email_type,
                            "body": body,
                        }
    
                        raw_emails.append(email_record)
    
                    except Exception:
                        logging.exception(
                            f"Failed building email object for UID {uid!r}"
                        )
    
                    # Progress logging
                    if index % 50 == 0 or index == total:
                        logging.info(
                            f"Processed {index}/{total} emails "
                            f"from {folder_name}"
                        )
    
                except Exception:
                    logging.exception(
                        f"Unexpected failure processing UID {uid!r}"
                    )
    
            logging.info(
                f"Completed folder {folder_name}. "
                f"Successfully fetched {len(raw_emails)}/{total} emails"
            )
    
            return raw_emails
    
        except Exception as e:
            logging.exception(
                f"Fatal error processing folder {folder_name}"
            )
            raise Exception(
                f"Error processing folder {folder_name}: {e}"
            ) from e

            return raw_emails

    def initiate_data_ingestion(self) -> DataIngestionArtifact:
        try:
            logging.info("Starting Data Ingestion Component...")
            imap_connection = self.client_artifact.imap_connection

            all_emails = []

            # Fetch INBOX (Receive)
            inbox_emails = self.process_folder(imap_connection, 'INBOX', 'receive')
            all_emails.extend(inbox_emails)

            # Fetch Sent Mail (Send)
            sent_emails = self.process_folder(imap_connection, '"[Gmail]/Sent Mail"', 'send')
            all_emails.extend(sent_emails)

            logging.info(f"Total raw emails fetched across all folders: {len(all_emails)}")
            
            # Read Schema to determine header order
            logging.info("Reading schema to determine column order...")
            with open(RAW_DATA_SCHEMA_FILE_PATH, "r") as f:
                schema = yaml.safe_load(f)
            
            columns = []
            for col in schema.get("columns", []):
                if isinstance(col, dict):
                    columns.extend(list(col.keys()))
                else:
                    columns.append(col)

            google_sheet_client = self.client_artifact.google_sheet_client
            if GOOGLE_SPREAD_SHEET_ID:
                spreadsheet = google_sheet_client.open_by_key(GOOGLE_SPREAD_SHEET_ID)
            else:
                raise MyException("GOOGLE_SPREAD_SHEET_ID is not configured in environment variables.")
            
            # create worksheet as raw data for ingested emails
            sheet_name = DATA_INGESTION_SHEET_NAME
            existing_ids = set()
            try:
                raw_data_sheet = spreadsheet.worksheet(sheet_name)
                logging.info(f"Worksheet '{sheet_name}' already exists. Fetching existing IDs.")
                # Assumes 'id' is in the first column or at least exists
                try:
                    records = raw_data_sheet.get_all_records()
                    for r in records:
                        if 'id' in r:
                            existing_ids.add(str(r['id']))
                except Exception as e:
                    logging.warning(f"Could not fetch existing records to check for duplicates: {e}")
            except Exception:
                logging.info(f"Worksheet '{sheet_name}' does not exist. It will be created.")
                raw_data_sheet = spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=max(20, len(columns)))
                raw_data_sheet.update('A1', [columns])

            logging.info("Converting JSON data to 2D array for Google Sheets...")
            rows_to_append = []
            ingested_emails = []
    
            for record in all_emails:
                try:
                    val_id = str(record.get('id', ''))
                    if val_id in existing_ids:
                        continue
                    
                    row = []
                    for col in columns:
                        val = record.get(col)
                        if val is None and col == 'type':
                            val = record.get('folder_type')
    
                        val_str = str(val) if val is not None else ""
                        if len(val_str) > 49500:
                            val_str = val_str[:49500] + "... [TRUNCATED]"
    
                        row.append(val_str)
    
                    rows_to_append.append(row)
                    ingested_emails.append(record)
    
                except Exception as e:
                    logging.error(f"Skipping bad record id={record.get('id')}: {e}")
                
            if rows_to_append:
                logging.info(f"Appending {len(rows_to_append)} new records to '{sheet_name}'.")
                raw_data_sheet.append_rows(rows_to_append)
            else:
                logging.info("No new emails to append.")

            data_ingestion_artifact = DataIngestionArtifact(
                ingested_emails=ingested_emails
            )

            logging.info("Data Ingestion Component completed successfully.")
            return data_ingestion_artifact

        except Exception as e:
            raise MyException(f"Error occurred during Data Ingestion: {e}") from e