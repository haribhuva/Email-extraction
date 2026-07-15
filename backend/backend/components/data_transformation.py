import os
import re
import sys
import yaml
import phonenumbers
from datetime import datetime
from email.utils import getaddresses, parsedate_to_datetime
from phonenumbers import PhoneNumberMatcher, PhoneNumberFormat, is_valid_number, Leniency
from dateutil import parser as date_parser

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.logger import logging
from backend.exception import MyException
from backend.entity.config_entity import DataTransformationConfig
from backend.entity.schema import CleanEmail, CleanWithContactEmail, Contact
from pydantic import BaseModel
from backend.entity.artifact_entity import DataIngestionArtifact, DataTransformationArtifact, ClientEstablishmentArtifact
from backend.constants import (
    CLEAN_DATA_SCHEMA_FILE_PATH, MONGO_DB_URL, MONGO_DB_NAME,
    MONGO_CLEAN_COLLECTION_NAME, MONGO_CLEAN_WITH_CONTACT_COLLECTION,
    MONGO_CONTACTS_COLLECTION,
)
from pymongo import MongoClient, UpdateOne

# logger = logging.getLogger("data_transformation")

class DataTransformationComponent:
    def __init__(self, config: DataTransformationConfig, ingestion_artifact: DataIngestionArtifact, client_artifact: ClientEstablishmentArtifact):
        self.config = config
        self.ingestion_artifact = ingestion_artifact
        self.client_artifact = client_artifact

    def extract_phone_number(self, text: str, default_region: str = "IN", exclude_emails: list = None) -> str | None:
        if not text:
            return None
        
        exclude_emails_lower = {e.strip().lower() for e in (exclude_emails or []) if e}


        found = []
        seen_raw = set() 
        
        regions = ([default_region] if default_region else []) + \
                  [r for r in ["US", "GB", "DE", "FR", "AU", "CA", "SG", "AE", "ZA"]
                   if r != default_region]

        # Context boundary remains widened to catch comma-separated lists
        phone_label_re = re.compile(
            r'(?:phone|mobile|cell(?:ular)?|tel(?:ephone)?|direct|office|work|home'
            r'|hotline|whatsapp|viber|contact|call|reach|fax|ph|mob)(?:\s*(?:no|num|number|#))?\s*[:\-\|]?\s*(?:[\d\+\-\(\)\s,;]*)$',
            re.IGNORECASE
        )

        for region in regions:
            for match in PhoneNumberMatcher(text, region, leniency=Leniency.VALID):
                phone = match.number
                
                if not is_valid_number(phone):
                    continue

                raw_str = match.raw_string.strip()

                # Ignore if the raw string looks like an IP address
                if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', raw_str):
                    continue

                pre_context = text[max(0, match.start - 80): match.start]
                cc_match = re.search(r'(\+\d{1,4}\s*)$', pre_context)
                if cc_match:
                    raw_str = cc_match.group(1) + raw_str

                char_before = text[match.start - 1] if match.start > 0 else " "
                char_after  = text[match.end] if match.end < len(text) else " "
                if char_before.isalnum() or char_after.isalnum():
                    continue

                has_separators  = bool(re.search(r'[\+\s\-\.\(\)\/]', raw_str))
                has_phone_label = bool(phone_label_re.search(pre_context))

                if not has_separators and not has_phone_label:
                    continue

                # If the exact string hasn't been seen yet, save it.
                if raw_str not in seen_raw:
                    seen_raw.add(raw_str)
                    found.append(raw_str)

        # Extract extra emails from body and signature
        email_pattern = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
        for email_match in email_pattern.finditer(text):
            email_str = email_match.group().strip()
            if email_str not in seen_raw and email_str.lower() not in exclude_emails_lower:
                seen_raw.add(email_str)
                found.append(email_str)

        return ", ".join(found) if found else None
    
    def extract_company_name(self, email_addresses: list) -> str | None:
        if not email_addresses:
            return None
        
        common_domains = {
            'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 
            'aol.com', 'icloud.com', 'me.com', 'mac.com', 'live.com', 
            'msn.com', 'ymail.com', 'protonmail.com', 'google.com'
        }
        
        for email_addr in email_addresses:
            if not email_addr or '@' not in email_addr:
                continue
                
            domain = email_addr.split('@')[-1].lower()
            if domain in common_domains:
                continue
                
            parts = domain.split('.')
            if len(parts) >= 2:
                company = parts[-2]
                if company in ['co', 'com', 'org', 'net', 'edu', 'gov'] and len(parts) > 2:
                    company = parts[-3]
                
                return company.replace('-', ' ').title()
                
        return None

    def extract_role(self, text: str) -> str | None:
        """Extract a professional role/title from email body or signature."""
        if not text:
            return None
        
        # Common role/title patterns in email signatures and bodies
        role_patterns = [
            # Explicit designation labels
            r'(?:designation|title|position|role)\s*[:\-\|]\s*([A-Z][a-zA-Z\s&/,\-]{2,40})',
            # After name + phone pattern (from lead data like your screenshot)
            r'(?:\+?\d{10,14})\s+[A-Za-z]+\s+((?:doctor|engineer|manager|director|ceo|cto|cfo|coo|founder|co-founder|professor|lecturer|teacher|advocate|lawyer|consultant|analyst|designer|developer|architect|accountant|officer|executive|president|vp|head|lead|chief|sr\.?|senior|junior|jr\.?|assistant|associate)[a-zA-Z\s]*)',
            # Title after city/location pattern
            r'(?:Dholpur|Udaipur|Jaipur|Delhi|Mumbai|Bangalore|Chennai|Kolkata|Hyderabad|Pune|Ahmedabad|Surat|Lucknow|Bhilwara|Jodhpur|Kota|Ajmer|Bikaner|Alwar)\s+((?:doctor|engineer|manager|director|business(?:wo)?man|business(?:wo)?men|advocate|lawyer|consultant|analyst|lecturer|professor|teacher|accountant|banker|bank\s+manager)[a-zA-Z\s]*)',
        ]
        
        for pattern in role_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                role = match.group(1).strip().rstrip(',.')
                # Validate: role should be reasonable length and not look like junk
                if 2 < len(role) < 50 and not re.match(r'^\d+$', role):
                    return role.title()
        
        return None

    def parse_date_to_datetime(self, date_str: str) -> datetime | None:
        """Parse a raw date string into a proper datetime object."""
        if not date_str:
            return None
        try:
            return parsedate_to_datetime(date_str)
        except Exception:
            try:
                return date_parser.parse(date_str)
            except Exception:
                return None

    def upsert_contacts(self, contacts_col, contact_emails: list, monitored_email: str,
                        name: str = None, company_name: str = None,
                        phones: list = None, role: str = None,
                        email_date: datetime = None):
        """UPSERT contacts into the Contacts collection.
        
        For each contact email:
        - If new: insert with all available data
        - If exists: update name/company only if better data found,
                     append new phones, update last_seen
        """
        if not contact_emails:
            return
        
        ops = []
        for contact_email in contact_emails:
            contact_email = contact_email.strip().lower()
            if not contact_email or '@' not in contact_email:
                continue
            
            update_doc = {
                "$setOnInsert": {
                    "email": contact_email,
                    "monitored_email": monitored_email,
                    "first_seen": email_date,
                    "phones": [],
                },
            }
            
            # Build $set for fields that should be updated if better data exists
            set_fields = {}
            if name:
                set_fields["name"] = name
            if company_name:
                set_fields["company_name"] = company_name
            if role:
                set_fields["role"] = role
            if email_date:
                set_fields["last_seen"] = email_date
            
            if set_fields:
                update_doc["$set"] = set_fields
            
            # Append new phones without duplicates
            if phones:
                update_doc["$addToSet"] = {"phones": {"$each": phones}}
            
            ops.append(UpdateOne(
                {"email": contact_email, "monitored_email": monitored_email},
                update_doc,
                upsert=True
            ))
        
        if ops:
            try:
                contacts_col.bulk_write(ops, ordered=False)
            except Exception as e:
                logging.warning(f"Contact UPSERT warning: {e}")

    def extract_mail_ids(self, header_string: str) -> str | None:
        if not header_string:
            return None

        addresses = getaddresses([str(header_string)])
        seen = set()
        unique_emails = []
        
        for name, email in addresses:
            if email and '@' in email:
                clean_email = email.strip()
                if clean_email not in seen:
                    seen.add(clean_email)
                    unique_emails.append(clean_email)
                
        return ", ".join(unique_emails) if unique_emails else None

    def parse_date_time(self, date_str: str):
        if not date_str:
            return None, None
        try:
            # Try RFC 2822 format first
            dt = parsedate_to_datetime(date_str)
            time_str = dt.strftime("%H:%M:%S")
            return f"{dt.day}-{dt.month}-{dt.year}", time_str
        except Exception:
            try:
                # Fallback to generic date parser for strings like "5-10-2025"
                dt = date_parser.parse(date_str)
                time_str = dt.strftime("%H:%M:%S")
                return f"{dt.day}-{dt.month}-{dt.year}", time_str
            except Exception:
                return None, None

    def get_latest_reply(self, text: str) -> str:
        if not text:
            return ""
            
        try:
            from email_reply_parser import EmailReplyParser
            text = EmailReplyParser.parse_reply(text)
        except ImportError:
            pass
            
        patterns = [
            r'\bOn\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)?[\s,]*\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec).*?wrote:',
            r'\bOn\s+.*?(?:<.*?>|@.*?)\s*wrote:',
            r'-{3,}\s*Original Message\s*-{3,}',
            r'_{10,}',
            r'\bFrom:\s+.*?\bSent:\s+'
        ]
        for pattern in patterns:
            parts = re.split(pattern, text, flags=re.IGNORECASE)
            if len(parts) > 1:
                text = parts[0]
        return text.strip()

    def extract_mail_body(self, body_text: str) -> str:
        if not body_text:
            return ""
            
        # Convert HTML line breaks to real newlines to help the reply parser
        clean_text = re.sub(re.compile(r'<br\s*/?>', re.IGNORECASE), '\n', str(body_text))
        clean_text = re.sub(re.compile(r'</p>', re.IGNORECASE), '\n', clean_text)
        
        # Strip remaining HTML tags
        clean_text = re.sub(re.compile('<.*?>'), ' ', clean_text)
        
        # Clean email history
        clean_text = self.get_latest_reply(clean_text)
        
        # Collapse horizontal whitespace into single spaces, but preserve newlines
        clean_text = re.sub(r'[ \t\r\f\v]+', ' ', clean_text)
        # Remove extra newlines (more than 2)
        clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
        return clean_text.strip()

    def clean_subject(self, subject: str) -> str:
        if not subject:
            return ""
        # Recursively remove any Re:, Fwd:, or FW: prefixes
        cleaned = re.sub(r'^(?:\s*(?:re|fw|fwd)\s*:)+', '', subject, flags=re.IGNORECASE)
        return cleaned.strip()

    def initiate_data_transformation(self, email_queue=None) -> DataTransformationArtifact:
        try:
            logging.info("=== Starting Data Transformation Component ===")
            
            processed_emails = []
            
            mongo_client = None
            clean_col = None
            cwc_col = None
            contacts_col = None
            try:
                logging.info(f"Connecting to MongoDB at {MONGO_DB_URL}")
                mongo_client = MongoClient(MONGO_DB_URL)
                db = mongo_client[MONGO_DB_NAME]
                clean_col = db[MONGO_CLEAN_COLLECTION_NAME]
                cwc_col = db[MONGO_CLEAN_WITH_CONTACT_COLLECTION]
                contacts_col = db[MONGO_CONTACTS_COLLECTION]
            except Exception as e:
                logging.error(f"Error connecting to MongoDB: {e}")
                raise MyException(f"MongoDB connection failed: {e}")

            while True:
                if email_queue:
                    raw_emails = email_queue.get()
                    if raw_emails is None:
                        email_queue.task_done()
                        break
                else:
                    raw_emails = self.ingestion_artifact.ingested_emails if hasattr(self, 'ingestion_artifact') and self.ingestion_artifact else []

                if not raw_emails:
                    if email_queue:
                        email_queue.task_done()
                        continue
                    else:
                        break

                logging.info(f"Loaded batch of {len(raw_emails)} raw emails for transformation.")
                batch_processed = []
                batch_new_schema = []  # For clean_with_contact collection
                
                for index, email_data in enumerate(raw_emails):
                    # STRICT INGESTION GATE
                    if not email_data:
                        logging.warning(f"Record {index} skipped: Invalid payload type passed by ingestion.")
                        continue
                        
                    # Handle both dicts and Pydantic models for backward compatibility
                    if hasattr(email_data, "model_dump"):
                        email_data = email_data.model_dump()
                
                    # CORE VALIDATION
                    raw_from = email_data.get("from_header", "")
                    raw_to = email_data.get("to_header", "")
                    if not raw_from and not raw_to:
                        logging.warning(f"Record {index} skipped: Missing core routing headers (From/To).")
                        continue

                    folder_type = email_data.get("folder_type", "unknown")
                
                    # Target header logic kept only for the 'name' extraction
                    target_header = raw_from if folder_type == "receive" else raw_to
                    parsed_addresses = getaddresses([target_header])
                    name = parsed_addresses[0][0] if parsed_addresses and parsed_addresses[0][0] else None
                
                    # Clean name if it contains an email or is empty but we have an email
                    if name and '@' in name:
                        name = name.split('@')[0].replace('.', ' ').replace('-', ' ').replace('_', ' ').title()
                    elif not name and parsed_addresses and parsed_addresses[0][1]:
                        email_str = parsed_addresses[0][1]
                        if '@' in email_str:
                            name = email_str.split('@')[0].replace('.', ' ').replace('-', ' ').replace('_', ' ').title()

                    # STRICT OVERRIDE: Always extract company name from the from_header
                    from_parsed_addresses = getaddresses([raw_from])
                    from_emails = [email for _, email in from_parsed_addresses if email and '@' in email]
                    company_name = self.extract_company_name(from_emails)
                    if company_name and '@' in company_name:
                        company_name = company_name.split('@')[0].replace('.', ' ').replace('-', ' ').replace('_', ' ').title()
                
                    from_email_only = self.extract_mail_ids(raw_from) or raw_from
                    to_email_only = self.extract_mail_ids(raw_to) or raw_to
                
                    # Collect emails to exclude from body extractions
                    exclude_list = []
                    if from_email_only: exclude_list.extend([e.strip() for e in from_email_only.split(',')])
                    if to_email_only: exclude_list.extend([e.strip() for e in to_email_only.split(',')])
                
                    date_formatted, time_formatted = self.parse_date_time(email_data.get("date", ""))

                    raw_body = email_data.get("body", "")
                    cleaned_body = self.extract_mail_body(raw_body)
                    cleaned_subject = self.clean_subject(email_data.get("subject", ""))
                    monitored_email = email_data.get("monitored_email", self.client_artifact.email_account)
                    msg_id = str(email_data.get("id", "unknown"))

                    phone_str = self.extract_phone_number(raw_body, exclude_emails=exclude_list)

                    # ── OLD SCHEMA (Clean_data — backwards compatibility) ──
                    clean_obj = CleanEmail(
                        id=msg_id,
                        date=date_formatted,
                        time=time_formatted,
                        name=name,
                        company_name=company_name,
                        from_header=from_email_only,
                        to_header=to_email_only,
                        subject=cleaned_subject,
                        mail_body=cleaned_body,
                        type=folder_type,
                        contact=phone_str,
                        monitored_email=monitored_email
                    )
                    clean_record = clean_obj.model_dump()
                    logging.info(f"Cleaned UID {clean_record['id']}")
                    batch_processed.append(clean_record)

                    # ── NEW SCHEMA (clean_with_contact) ──
                    # Parse date into proper datetime
                    email_datetime = self.parse_date_to_datetime(email_data.get("date", ""))

                    # Build involved_contacts: all email addresses except the monitored one
                    monitored_lower = monitored_email.lower()
                    all_from = [e.strip().lower() for e in from_email_only.split(',') if e.strip() and '@' in e.strip()]
                    all_to = [e.strip().lower() for e in to_email_only.split(',') if e.strip() and '@' in e.strip()]
                    involved = list(set(
                        addr for addr in (all_from + all_to)
                        if addr != monitored_lower
                    ))

                    cwc_obj = CleanWithContactEmail(
                        message_id=msg_id,
                        subject=cleaned_subject,
                        from_header=from_email_only,
                        to_header=to_email_only,
                        body=cleaned_body,
                        date=email_datetime,
                        involved_contacts=involved,
                        folder_type=folder_type,
                        monitored_email=monitored_email,
                        contact_number=phone_str
                    )
                    batch_new_schema.append(cwc_obj.model_dump())

                    # ── UPSERT CONTACTS ──
                    # Extract phones from body
                    phone_list = [p.strip() for p in (phone_str or "").split(',') if p.strip() and '@' not in p.strip()]
                    
                    # Extract role from body
                    role = self.extract_role(cleaned_body)

                    self.upsert_contacts(
                        contacts_col=contacts_col,
                        contact_emails=involved,
                        monitored_email=monitored_email,
                        name=name,
                        company_name=company_name,
                        phones=phone_list,
                        role=role,
                        email_date=email_datetime
                    )

            
                logging.info(f"Batch transformation complete. {len(batch_processed)} out of {len(raw_emails)} emails successfully processed.")

                # ── INSERT INTO OLD Clean_data ──
                batch_ids = [str(doc.get('id', '')) for doc in batch_processed]
                types = [str(doc.get('type', '')) for doc in batch_processed]
                
                existing_docs = clean_col.find({"id": {"$in": batch_ids}, "type": {"$in": types}}, {"id": 1, "type": 1})
                existing_keys = {
                    (str(doc.get('id', '')), str(doc.get('type', '')))
                    for doc in existing_docs
                }

                docs_to_insert = []
                for record in batch_processed:
                    record_id = str(record.get('id', ''))
                    record_type = str(record.get('type', ''))
                    key = (record_id, record_type)
                    
                    if key in existing_keys:
                        continue
                    existing_keys.add(key)
                    docs_to_insert.append(record)
                
                if docs_to_insert:
                    logging.info(f"Inserting {len(docs_to_insert)} new clean records to MongoDB '{MONGO_CLEAN_COLLECTION_NAME}'.")
                    clean_col.insert_many(docs_to_insert)
                else:
                    logging.info("No new clean emails to insert into MongoDB in this batch.")

                # ── INSERT INTO NEW clean_with_contact ──
                cwc_ids = [str(doc.get('message_id', '')) for doc in batch_new_schema]
                cwc_types = [str(doc.get('folder_type', '')) for doc in batch_new_schema]
                
                existing_cwc = cwc_col.find(
                    {"message_id": {"$in": cwc_ids}, "folder_type": {"$in": cwc_types}},
                    {"message_id": 1, "folder_type": 1}
                )
                existing_cwc_keys = {
                    (str(doc.get('message_id', '')), str(doc.get('folder_type', '')))
                    for doc in existing_cwc
                }

                cwc_to_insert = []
                for record in batch_new_schema:
                    key = (str(record.get('message_id', '')), str(record.get('folder_type', '')))
                    if key in existing_cwc_keys:
                        continue
                    existing_cwc_keys.add(key)
                    cwc_to_insert.append(record)
                
                if cwc_to_insert:
                    logging.info(f"Inserting {len(cwc_to_insert)} new records to MongoDB '{MONGO_CLEAN_WITH_CONTACT_COLLECTION}'.")
                    cwc_col.insert_many(cwc_to_insert)
                else:
                    logging.info(f"No new records to insert into '{MONGO_CLEAN_WITH_CONTACT_COLLECTION}' in this batch.")

                processed_emails.extend(batch_processed)

                if email_queue:
                    email_queue.task_done()
                else:
                    break

            if mongo_client:
                mongo_client.close()

            logging.info("=== Data Transformation Component Completed Successfully ===")
            return DataTransformationArtifact(processed_emails=processed_emails)

        except Exception as e:
            raise MyException(f"Error occurred during Data Transformation: {e}")
