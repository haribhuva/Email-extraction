# from backend.constants import 
import os
import sys
import json
import yaml
import email
import io

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from email.header import decode_header
from backend.constants import RAW_DATA_SCHEMA_FILE_PATH, MONGO_DB_NAME, MONGO_RAW_COLLECTION_NAME
from backend.logger import logging
from backend.exception import MyException
from backend.configurations.mongo_db_client import get_mongo_db
from backend.configurations.gemini_ocr_client import GeminiOCRClient
from backend.configurations.monitored_emails_client import MonitoredEmailsClient
from backend.entity.config_entity import DataIngestionConfig
from backend.entity.artifact_entity import DataIngestionArtifact, ClientEstablishmentArtifact

class DataIngestionComponent:
    def __init__(self, data_ingestion_config: DataIngestionConfig,
                 client_establishment_artifact: ClientEstablishmentArtifact):
        self.data_ingestion_config = data_ingestion_config
        self.client_artifact = client_establishment_artifact
        self.ocr_client = GeminiOCRClient()
        self.monitored_client = MonitoredEmailsClient()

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
                            text = self.ocr_client.extract_text_from_image(image_bytes)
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

            # ── Filter: Only keep emails involving a monitored address ──
            validated_emails = []
            skipped_count = 0
            for record in all_emails:
                from_h = record.get("from_header", "")
                to_h = record.get("to_header", "")
                if self.monitored_client.validate_email_record(from_h, to_h):
                    validated_emails.append(record)
                else:
                    skipped_count += 1

            logging.info(
                f"Monitored-email filter: {len(validated_emails)} kept, "
                f"{skipped_count} skipped (no monitored email in From/To)."
            )

            if not validated_emails:
                logging.warning("No emails matched monitored addresses. Nothing to insert.")
                return DataIngestionArtifact(ingested_emails=[])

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

            # Save validated data in DB
            mongo_client = get_mongo_db()
            db = mongo_client[MONGO_DB_NAME]
            collection = db[MONGO_RAW_COLLECTION_NAME]
            insert_result = collection.insert_many(validated_emails)
            logging.info(f"Inserted {len(insert_result.inserted_ids)} documents into '{MONGO_RAW_COLLECTION_NAME}'.")

            data_ingestion_artifact = DataIngestionArtifact(
                ingested_emails=validated_emails
            )

            logging.info("Data Ingestion Component completed successfully.")
            return data_ingestion_artifact

        except Exception as e:
            raise MyException(f"Error occurred during Data Ingestion: {e}") from e