import os
import re
import sys
import yaml
import phonenumbers
from email.utils import getaddresses, parsedate_to_datetime
from phonenumbers import PhoneNumberMatcher, PhoneNumberFormat, is_valid_number, Leniency
from dateutil import parser as date_parser

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.logger import logging
from backend.exception import MyException
from backend.entity.config_entity import DataTransformationConfig
from backend.entity.artifact_entity import DataIngestionArtifact, DataTransformationArtifact, ClientEstablishmentArtifact
from backend.constants import CLEAN_DATA_SCHEMA_FILE_PATH, GOOGLE_SPREAD_SHEET_ID, DATA_TRANSFORMATION_SHEET_NAME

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
            r'|hotline|whatsapp|viber|contact|call|reach|fax|ph|mob)\s*[:\-\|]?\s*(?:[\d\+\-\(\)\s,;]*)$',
            re.IGNORECASE
        )

        for region in regions:
            for match in PhoneNumberMatcher(text, region, leniency=Leniency.VALID):
                phone = match.number
                
                if not is_valid_number(phone):
                    continue

                raw_str = match.raw_string.strip()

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
            return f"{dt.day}-{dt.month}-{dt.year}", dt.strftime("%H:%M:%S")
        except Exception:
            try:
                # Fallback to generic date parser for strings like "5-10-2025"
                dt = date_parser.parse(date_str)
                return f"{dt.day}-{dt.month}-{dt.year}", dt.strftime("%H:%M:%S")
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
        
        # Collapse whitespace into single line spaces
        return re.sub(r'\s+', ' ', clean_text).strip()

    def clean_subject(self, subject: str) -> str:
        if not subject:
            return ""
        # Recursively remove any Re:, Fwd:, or FW: prefixes
        cleaned = re.sub(r'^(?:\s*(?:re|fw|fwd)\s*:)+', '', subject, flags=re.IGNORECASE)
        return cleaned.strip()

    def initiate_data_transformation(self) -> DataTransformationArtifact:
        try:
            logging.info("=== Starting Data Transformation Component ===")
            
            raw_emails = self.ingestion_artifact.ingested_emails
            if not raw_emails:
                logging.warning("ABORT: No raw emails found in ingestion artifact. Returning empty payload.")
                return DataTransformationArtifact(processed_emails=[])

            logging.info(f"Loaded {len(raw_emails)} raw emails from ingestion artifact. Beginning transformation loop.")
            processed_emails = []
            
            for index, email_data in enumerate(raw_emails):
                # STRICT INGESTION GATE
                if not email_data or not isinstance(email_data, dict):
                    logging.warning(f"Record {index} skipped: Invalid payload type passed by ingestion (Expected dict).")
                    continue
                
                # CORE VALIDATION
                raw_from = email_data.get("from_header", "")
                raw_to = email_data.get("to_header", "")
                if not raw_from and not raw_to:
                    logging.warning(f"Record {index} skipped: Missing core routing headers (From/To).")
                    continue

                # logging.debug(f"Transforming record {index} - Subject: {email_data.get('subject', 'No Subject')[:30]}")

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
                
                processed_emails.append({
                    "date": date_formatted,
                    "time": time_formatted,
                    "name": name,
                    "company_name": company_name,
                    "from_header": from_email_only,
                    "to_header": to_email_only,
                    "subject": self.clean_subject(email_data.get("subject", "")),
                    "mail_body": self.extract_mail_body(email_data.get("body", "")),
                    "type": folder_type,
                    "contact": self.extract_phone_number(email_data.get("body", ""), exclude_emails=exclude_list)
                })

            logging.info(f"Transformation complete. {len(processed_emails)} out of {len(raw_emails)} emails successfully processed.")

            logging.info(f"Loading YAML schema from: {CLEAN_DATA_SCHEMA_FILE_PATH}")
            with open(CLEAN_DATA_SCHEMA_FILE_PATH, "r") as f:
                schema = yaml.safe_load(f)
            
            columns = [list(col.keys())[0] if isinstance(col, dict) else col for col in schema.get("columns", [])]
            logging.info(f"Schema loaded. Extracted {len(columns)} columns for formatting.")

            if not GOOGLE_SPREAD_SHEET_ID:
                logging.error("FATAL: GOOGLE_SPREAD_SHEET_ID environment variable is missing.")
                raise Exception("GOOGLE_SPREAD_SHEET_ID is not configured.")

            logging.info(f"Authenticating with Google Sheets API for Spreadsheet ID is sucessful.")
            gs_client = self.client_artifact.google_sheet_client
            spreadsheet = gs_client.open_by_key(GOOGLE_SPREAD_SHEET_ID)
            sheet_name = DATA_TRANSFORMATION_SHEET_NAME
            
            existing_keys = set()
            try:
                clean_data_sheet = spreadsheet.worksheet(sheet_name)
                logging.info(f"Worksheet '{sheet_name}' located successfully.")
                logging.info("Fetching existing records to check for duplicates.")
                try:
                    records = clean_data_sheet.get_all_records()
                    for r in records:
                        key = (str(r.get('date', '')), str(r.get('time', '')), str(r.get('from_header', '')), str(r.get('subject', '')))
                        existing_keys.add(key)
                except Exception as e:
                    logging.warning(f"Could not fetch existing records to check for duplicates: {e}")
            except Exception:
                logging.info(f"Worksheet '{sheet_name}' not found. Creating new worksheet.")
                clean_data_sheet = spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=max(20, len(columns)))
                clean_data_sheet.update(values=[columns], range_name='A1')

            logging.info("Formatting processed data into Google Sheets 2D array structure.")
            rows_to_append = []
            for record in processed_emails:
                key = (str(record.get('date', '')), str(record.get('time', '')), str(record.get('from_header', '')), str(record.get('subject', '')))
                if key in existing_keys:
                    continue
                    
                row = []
                for col in columns:
                    val_str = str(record.get(col, "")) if record.get(col) is not None else ""
                    if len(val_str) > 49500:
                        val_str = val_str[:49500] + "... [TRUNCATED]"
                    row.append(val_str)
                rows_to_append.append(row)
            
            if rows_to_append:
                logging.info(f"Executing append API call. Pushing {len(rows_to_append)} rows to Google Sheets.")
                clean_data_sheet.append_rows(rows_to_append)
                logging.info("Push successful.")
            else:
                logging.info("No valid records to append. Skipping API push.")

            logging.info("=== Data Transformation Component Completed Successfully ===")
            return DataTransformationArtifact(processed_emails=processed_emails)

        except Exception as e:
            # logging.error(f"CRITICAL FAILURE in Data Transformation: {str(e)}")
            raise MyException(f"Error occurred during Data Transformation: {e}", exc_info=True)