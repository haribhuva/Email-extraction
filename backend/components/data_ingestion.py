import os
import sys
import re
import email
import io
import time
import base64
from PIL import Image
import pytesseract
if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Tesseract-OCR', 'tesseract.exe'))

from email.header import decode_header
from backend.constants import MONGO_DB_URL, MONGO_DB_NAME, MONGO_RAW_COLLECTION_NAME, BATCH_FETCH_SIZE
from backend.logger import logging
from backend.exception import MyException
from backend.entity.config_entity import DataIngestionConfig
from backend.entity.artifact_entity import DataIngestionArtifact, ClientEstablishmentArtifact
from backend.entity.schema import RawEmail
from pymongo import MongoClient

class DataIngestionComponent:
    def __init__(self, data_ingestion_config: DataIngestionConfig,
                 client_establishment_artifact: ClientEstablishmentArtifact):
        self.data_ingestion_config = data_ingestion_config
        self.client_artifact = client_establishment_artifact

    def decode_mime_words(self, s):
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
                out += str(word)
        return out

    def get_email_body(self, msg):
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
                            if os.path.exists(pytesseract.pytesseract.tesseract_cmd):
                                img = Image.open(io.BytesIO(image_bytes))
                                text = pytesseract.image_to_string(img)
                                if text and text.strip():
                                    extracted_text_from_images += f"\n--- Extracted from {content_type} attachment ---\n{text.strip()}\n"
                    except Exception as e:
                        logging.warning(f"OCR failed: {e}")
        else:
            try:
                body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="ignore")
            except Exception:
                pass
        
        if extracted_text_from_images:
            body += f"\n\n{extracted_text_from_images}"

        return body

    def _flush_batch(self, batch_emails, raw_col, email_queue):
        if not batch_emails or raw_col is None:
            return
            
        batch_ids = [doc.id for doc in batch_emails]
        # Query by BOTH id and folder_type so an email can exist in both INBOX and SENT!
        folder_types = [doc.folder_type for doc in batch_emails]
        existing_docs = raw_col.find({"id": {"$in": batch_ids}, "folder_type": {"$in": folder_types}}, {"id": 1, "folder_type": 1})
        
        existing_keys = {
            (str(doc.get('id', '')), str(doc.get('folder_type', '')))
            for doc in existing_docs
        }

        docs_to_insert = []
        for record in batch_emails:
            key = (record.id, record.folder_type)
            if key in existing_keys:
                continue
            # Add to local set to prevent duplicates WITHIN the same batch!
            existing_keys.add(key)
            # Serialize Pydantic model to dict for MongoDB
            docs_to_insert.append(record.model_dump())

        if docs_to_insert:
            logging.info(f"Inserting {len(docs_to_insert)} new records to MongoDB '{MONGO_RAW_COLLECTION_NAME}'.")
            raw_col.insert_many(docs_to_insert)
            
        if email_queue:
            # Pass Pydantic models downstream to enforce schema
            email_queue.put(batch_emails)

    def process_folder(self, gmail_service, label_id, email_type, email_queue=None, raw_col=None):
        fetched_count = 0
        batch_emails = []
        failed_msg_ids = []
        batch_size = 20 # Optimized safe batch size
        
        try:
            logging.info(f"Listing messages for label: {label_id}")
            # Fetch ALL message IDs with pagination
            messages = []
            page_token = None
            
            while True:
                for network_attempt in range(5):
                    try:
                        results = gmail_service.users().messages().list(userId='me', labelIds=[label_id], maxResults=500, pageToken=page_token).execute()
                        break
                    except Exception as e:
                        logging.warning(f"Network error during list execute: {e}. Retrying in 5 seconds...")
                        import time
                        time.sleep(5)
                else:
                    logging.error("Failed to list messages after 5 attempts.")
                    break
                page_messages = results.get('messages', [])
                if page_messages:
                    if raw_col is not None:
                        page_ids = [m['id'] for m in page_messages]
                        existing_docs = list(raw_col.find({"id": {"$in": page_ids}, "folder_type": email_type, "monitored_email": self.client_artifact.email_account}, {"id": 1}))
                        existing_ids = {doc["id"] for doc in existing_docs}
                        
                        new_messages = [m for m in page_messages if m['id'] not in existing_ids]
                        messages.extend(new_messages)
                        
                        logging.info(f"Page fetched: {len(page_messages)} emails. {len(existing_ids)} already in DB. Queued {len(new_messages)} new emails for download.")
                        
                        # If almost the entire page is already in DB, we've caught up to the historical data!
                        # Stop paginating to save huge amounts of API quota.
                        if len(page_messages) > 0 and len(existing_ids) >= len(page_messages) * 0.9:
                            logging.info(f"Caught up to historical data in {label_id}. Stopping pagination to fetch latest only.")
                            break
                    else:
                        messages.extend(page_messages)
                
                page_token = results.get('nextPageToken')
                if not page_token:
                    break

            total = len(messages)
            
            if not messages:
                logging.info(f"No messages found for label {label_id}.")
                return []

            logging.info(f"Found {total} total emails in {label_id}. Starting batch processing...")

            def batch_callback(request_id, response, exception):
                nonlocal fetched_count
                if exception is not None:
                    # Log simply without exposing full exception URLs or tokens
                    logging.warning(f"Failed to fetch message ID {request_id}: API Error (Rate Limit or Quota)")
                    failed_msg_ids.append(request_id)
                    return
                
                msg_id = response.get('id')
                raw_base64 = response.get('raw')
                if not raw_base64:
                    return

                try:
                    raw_email_bytes = base64.urlsafe_b64decode(raw_base64 + '===')
                    msg = email.message_from_bytes(raw_email_bytes)
                except Exception as e:
                    logging.exception(f"Failed to parse raw email for ID {msg_id}")
                    return

                try:
                    body = self.get_email_body(msg)
                except Exception:
                    body = ""
                    
                try:
                    # Using Pydantic for schema validation
                    email_record = RawEmail(
                        id=msg_id,
                        subject=self.decode_mime_words(msg.get("Subject", "")),
                        from_header=self.decode_mime_words(msg.get("From", "")),
                        to_header=self.decode_mime_words(msg.get("To","")),
                        date=msg.get("Date", ""),
                        body=body,
                        folder_type=email_type,
                        monitored_email=self.client_artifact.email_account
                    )
                    logging.info(f"Fetched UID {msg_id}")
                    batch_emails.append(email_record)
                    fetched_count += 1
                except Exception as e:
                    logging.exception(f"Failed building Pydantic email object for ID {msg_id}: {e}")

            # Process in chunks
            for i in range(0, total, batch_size):
                chunk = messages[i:i + batch_size]
                batch = gmail_service.new_batch_http_request()
                
                for msg in chunk:
                    # Pass the msg['id'] as the request_id to the callback
                    batch.add(
                        gmail_service.users().messages().get(userId='me', id=msg['id'], format='raw'),
                        request_id=msg['id'],
                        callback=batch_callback
                    )
                
                # Executes the batch requests with robust network retries
                for network_attempt in range(5):
                    try:
                        batch.execute()
                        break
                    except Exception as e:
                        logging.warning(f"Network error during batch execute: {e}. Retrying in 5 seconds...")
                        import time
                        time.sleep(5)
                else:
                    logging.error("Failed to execute batch after 5 attempts. Skipping batch.")
                
                if batch_emails:
                    self._flush_batch(batch_emails, raw_col, email_queue)
                    batch_emails = []
                    
                # Show exact scrapped count as requested
                logging.info(f"Successfully scrapped {fetched_count}/{total} emails from {label_id} so far.")
                
                # Sleep to strictly enforce the 'Queries per minute per user' limit
                import time
                time.sleep(1.5)
                
            # --- RETRY LOGIC FOR FAILED MESSAGES ---
            retry_attempts = 3
            while failed_msg_ids and retry_attempts > 0:
                logging.info(f"Waiting 5 seconds before retrying {len(failed_msg_ids)} failed messages...")
                time.sleep(5) # Let quota recharge completely
                
                retry_batch_size = 25 # 25 * 5 = 125 units (Very safe, half the per-second limit)
                retry_messages = failed_msg_ids.copy()
                failed_msg_ids.clear()
                
                for i in range(0, len(retry_messages), retry_batch_size):
                    chunk = retry_messages[i:i + retry_batch_size]
                    batch = gmail_service.new_batch_http_request()
                    
                    for msg_id in chunk:
                        batch.add(
                            gmail_service.users().messages().get(userId='me', id=msg_id, format='raw'),
                            request_id=msg_id,
                            callback=batch_callback
                        )
                    for network_attempt in range(5):
                        try:
                            batch.execute()
                            break
                        except Exception as e:
                            logging.warning(f"Network error during retry batch execute: {e}. Retrying in 5 seconds...")
                            import time
                            time.sleep(5)
                    else:
                        logging.error("Failed to execute retry batch after 5 attempts. Skipping batch.")
                    
                    if batch_emails:
                        self._flush_batch(batch_emails, raw_col, email_queue)
                        batch_emails = []
                        
                    logging.info(f"Successfully scrapped {fetched_count}/{total} emails from {label_id} so far.")
                    time.sleep(1.5)
                    
                retry_attempts -= 1

            return []

        except Exception as e:
            logging.error(f"Error processing {label_id}: {e}")
            return []

    def initiate_data_ingestion(self, email_queue=None) -> DataIngestionArtifact:
        try:
            logging.info("Starting Data Ingestion Component via Gmail API...")
            gmail_service = self.client_artifact.gmail_service

            mongo_client = MongoClient(MONGO_DB_URL)
            db = mongo_client[MONGO_DB_NAME]
            raw_col = db[MONGO_RAW_COLLECTION_NAME]

            # In Gmail API, the primary inbox is 'INBOX' and sent is 'SENT'
            folders_to_process = [
                ('INBOX', 'receive'),
                ('SENT', 'send')
            ]

            for label_id, folder_type in folders_to_process:
                self.process_folder(
                    gmail_service=gmail_service,
                    label_id=label_id,
                    email_type=folder_type,
                    email_queue=email_queue,
                    raw_col=raw_col
                )

            # Signal end of ingestion
            if email_queue:
                email_queue.put(None)

            return DataIngestionArtifact(ingested_emails=[])

        except Exception as e:
            raise MyException(f"Data ingestion failed: {e}", sys)