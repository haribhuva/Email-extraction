import os
import sys
import json
import yaml
import email
import io
from PIL import Image
import pytesseract
if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from email.header import decode_header
from backend.constants import GOOGLE_SPREAD_SHEET_ID, RAW_DATA_SCHEMA_FILE_PATH, DATA_INGESTION_SHEET_NAME, CLEAR_EXISTING_SHEET_DATA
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
        """Extract the email body, preferring plain text over HTML, and process images via OCR."""
        body = ""
        extracted_text_from_images = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))

                if content_type == "text/plain" and "attachment" not in content_disposition:
                    try:
                        body += part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="ignore")
                    except Exception:
                        pass
                
                elif content_type in ["image/jpeg", "image/png", "image/jpg"]:
                    try:
                        image_bytes = part.get_payload(decode=True)
                        if image_bytes:
                            img = Image.open(io.BytesIO(image_bytes))
                            text = pytesseract.image_to_string(img)
                            if text and text.strip():
                                extracted_text_from_images += f"\n--- Extracted from {content_type} attachment ---\n{text.strip()}\n"
                    except Exception as e:
                        logging.warning(f"Failed to perform OCR on image attachment: {e}")
        else:
            try:
                body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="ignore")
            except Exception:
                pass
        
        if extracted_text_from_images:
            body += f"\n\n{extracted_text_from_images}"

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
            status, e_id_data = imap_conn.uid("search", None, "ALL")
    
            if status != "OK":
                logging.warning(
                    f"UID search failed in {folder_name}. "
                    f"Response: {e_id_data}"
                )
                return []
    
            if not e_id_data or not e_id_data[0]:
                logging.info(f"No emails found in {folder_name}")
                return []
    
            e_id_list = e_id_data[0].split()
    
            total = len(e_id_list)
    
            logging.info(
                f"Found {total} emails in {folder_name}"
            )
    
            for index, eid in enumerate(e_id_list, start=1):
            
                try:
                    # Proper IMAP syntax
                    res, msg_data = imap_conn.uid(
                        "fetch",
                        eid,
                        "(BODY.PEEK[])"
                    )
    
                    if res != "OK":
                        logging.warning(
                            f"Fetch failed for UID {eid!r}. "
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
                            f"No email body returned for UID {eid!r}"
                        )
                        continue
                    
                    try:
                        msg = email.message_from_bytes(raw_email_bytes)
                    except Exception:
                        logging.exception(
                            f"Failed to parse raw email for UID {eid!r}"
                        )
                        continue
                    
                    # Body parsing should NEVER kill whole email
                    try:
                        body = self.get_email_body(msg)
                    except Exception:
                        logging.exception(
                            f"Body extraction failed for UID {eid!r}"
                        )
                        body = ""
    
                    try:
                        email_record = {
                            "id": eid.decode(errors="replace"),
                            "subject": self.decode_mime_words(
                                msg.get("Subject", "")
                                ),
                            "from_header": self.decode_mime_words(
                                msg.get("From", "")
                                ),
                            "to_header": self.decode_mime_words(
                                msg.get("To","")
                                ),
                            "cc": self.decode_mime_words(
                                msg.get("Cc", "")
                                ),
                            "bcc": self.decode_mime_words(
                                msg.get("Bcc", "")
                                ),
                            "date": msg.get("Date", ""),
                            "body": body,
                            "folder_type": email_type,
                        }
    
                        raw_emails.append(email_record)
    
                    except Exception:
                        logging.exception(
                            f"Failed building email object for UID {eid!r}"
                        )
    
                    # Progress logging
                    if index % 50 == 0 or index == total:
                        logging.info(
                            f"Processed {index}/{total} emails "
                            f"from {folder_name}"
                        )
    
                except Exception:
                    logging.exception(
                        f"Unexpected failure processing UID {eid!r}"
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
            existing_keys = set()
            try:
                raw_data_sheet = spreadsheet.worksheet(sheet_name)
                
                if CLEAR_EXISTING_SHEET_DATA:
                    logging.info(f"CLEAR_EXISTING_SHEET_DATA is True. Clearing worksheet '{sheet_name}'.")
                    raw_data_sheet.clear()
                    raw_data_sheet.update('A1', [columns])
                else:
                    logging.info(f"Worksheet '{sheet_name}' already exists. Fetching existing records to check for duplicates.")
                    try:
                        records = raw_data_sheet.get_all_records()
                        for r in records:
                            key = (str(r.get('date', '')), str(r.get('from_header', '')), str(r.get('subject', '')))
                            existing_keys.add(key)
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
                    key = (str(record.get('date', '')), str(record.get('from_header', '')), str(record.get('subject', '')))
                    if key in existing_keys:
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

            # Save data locally
            local_dir = self.data_ingestion_config.data_ingestion_dir
            os.makedirs(local_dir, exist_ok=True)
            local_file_path = self.data_ingestion_config.data_ingestion_file_path + ".json"
            
            logging.info(f"Saving {len(ingested_emails)} records locally at {local_file_path}")
            with open(local_file_path, "w") as f:
                json.dump(ingested_emails, f, indent=4)

            data_ingestion_artifact = DataIngestionArtifact(
                ingested_emails=ingested_emails
            )

            logging.info("Data Ingestion Component completed successfully.")
            return data_ingestion_artifact

        except Exception as e:
            raise MyException(f"Error occurred during Data Ingestion: {e}") from e