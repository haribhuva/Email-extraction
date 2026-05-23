import os
import json
import re
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from email.utils import getaddresses
from backend.logger import logging
from backend.entity.config_entity import DataTransformationConfig
from backend.entity.artifact_entity import DataIngestionArtifact, DataTransformationArtifact, ClientEstablishmentArtifact
from backend.constants import CLEAN_DATA_SCHEMA_FILE_PATH, GOOGLE_SPREAD_SHEET_ID, DATA_TRANSFORMATION_SHEET_NAME
import yaml
import phonenumbers
from phonenumbers import PhoneNumberMatcher, PhoneNumberFormat, is_valid_number, Leniency

logger = logging.getLogger("data_transformation")

class DataTransformationComponent:
    def __init__(self, config: DataTransformationConfig, ingestion_artifact: DataIngestionArtifact, client_artifact: ClientEstablishmentArtifact):
        self.config = config
        self.ingestion_artifact = ingestion_artifact
        self.client_artifact = client_artifact

    def extract_phone_number(self, text: str, default_region: str = None) -> str | None:
        """Extracts valid, context-verified phone numbers from email text."""
        if not text:
            return None

        found = []
        seen_e164 = set()
        regions = ([default_region] if default_region else []) + \
                  [r for r in ["US", "GB", "IN", "DE", "FR", "AU", "CA", "SG", "AE", "ZA"]
                   if r != default_region]

        phone_label_re = re.compile(
            r'(?:phone|mobile|cell(?:ular)?|tel(?:ephone)?|direct|office|work|home'
            r'|hotline|whatsapp|viber|contact|call|reach|fax|ph|mob)\s*[:\-\|]?\s*$',
            re.IGNORECASE
        )

        for region in regions:
            for match in PhoneNumberMatcher(text, region, leniency=Leniency.STRICT_GROUPING):
                phone = match.number
                if not is_valid_number(phone):
                    continue

                char_before = text[match.start - 1] if match.start > 0 else " "
                char_after  = text[match.end] if match.end < len(text) else " "
                if char_before.isalnum() or char_after.isalnum():
                    continue

                has_separators  = bool(re.search(r'[\s\-\.\(\)\/]', match.raw_string))
                pre_context     = text[max(0, match.start - 80): match.start]
                has_phone_label = bool(phone_label_re.search(pre_context))

                if not has_separators and not has_phone_label:
                    continue

                e164 = phonenumbers.format_number(phone, PhoneNumberFormat.E164)
                if e164 not in seen_e164:
                    seen_e164.add(e164)
                    found.append(e164)

        return ", ".join(found) if found else None
    
    def extract_company_name(self, email_addresses):
        """Extracts company name from a list of email addresses, ignoring generic domains."""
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
                
                company_cleaned = company.replace('-', ' ').title()
                return company_cleaned
                
        return None

    def extract_mail_ids(self, email_data):
        headers = []
        for field in ["to_header", "from_header", "cc_header", "bcc_header", "cc", "bcc"]:
            val = email_data.get(field)
            if val:
                headers.append(val)
                
        combined_header = ", ".join(headers)
        addresses = getaddresses([combined_header])
        
        valid_emails = []
        for name, email in addresses:
            if email and '@' in email:
                valid_emails.append(email)
                
        seen = set()
        unique_emails = []
        for e in valid_emails:
            if e not in seen:
                seen.add(e)
                unique_emails.append(e)
                
        return ", ".join(unique_emails) if unique_emails else None

    def parse_date_time(self, date_str):
        if not date_str:
            return None, None
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_str)
            formatted_date = f"{dt.day}-{dt.month}-{dt.year}"
            formatted_time = dt.strftime("%H:%M:%S")
            return formatted_date, formatted_time
        except Exception:
            return None, None

    def extract_mail_body(self, body_text):
        """Cleans and extracts meaningful text from the mail body, removing HTML and excess whitespace."""
        if not body_text:
            return ""
        # Remove HTML tags
        clean_re = re.compile('<.*?>')
        clean_text = re.sub(clean_re, ' ', str(body_text))
        # Remove extra whitespace, tabs, and newlines
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        return clean_text

    def initiate_data_transformation(self) -> DataTransformationArtifact:
        try:
            logger.info("Starting Data Transformation Component...")
            
            raw_emails = self.ingestion_artifact.ingested_emails
            if not raw_emails:
                logger.info("No raw emails found in ingestion artifact to transform.")
                raw_emails = []

            processed_emails = []
            
            logger.info("Parsing raw emails into fixed schema...")
            for email_data in raw_emails:
                folder_type = email_data.get("folder_type", "unknown")
                
                mail_id = self.extract_mail_ids(email_data)
                
                target_header = email_data.get("from_header", "") if folder_type == "receive" else email_data.get("to_header", "")
                parsed_addresses = getaddresses([target_header])
                name = parsed_addresses[0][0] if parsed_addresses and parsed_addresses[0][0] else None
                
                email_list = [addr.strip() for addr in (mail_id or "").split(",") if addr.strip()]
                company_name = self.extract_company_name(email_list)
                contact_number = self.extract_phone_number(email_data.get("body", ""))
                clean_body = self.extract_mail_body(email_data.get("body", ""))
                
                target_header = email_data.get("from_header", "") if folder_type == "receive" else email_data.get("to_header", "")
                from_email_only = self.extract_mail_ids({"from_header": target_header}) or target_header
                to_emails_combined = self.extract_mail_ids({"to_header": email_data.get("to_header", "")}) or email_data.get("to_header", "")
                # from_email_only = self.extract_mail_ids({"from_header": email_data.get("from_header", "")}) or email_data.get("from_header", "")
                
                # Extract all recipient emails (TO, CC, BCC)
                # recipient_headers = {k: email_data.get(k) for k in ["to_header", "cc_header", "bcc_header", "cc", "bcc"]}
                # to_emails_combined = self.extract_mail_ids(recipient_headers) or ""
                
                date_formatted, time_formatted = self.parse_date_time(email_data.get("date", ""))
                
                # The schema validation expects these exact keys (e.g., from schema.yaml)
                processed_emails.append({
                    "date": date_formatted,
                    "time": time_formatted,
                    "name": name,
                    "company_name": company_name,
                    "from_header": from_email_only,
                    "to_header": to_emails_combined,
                    "subject": email_data.get("subject", ""),
                    "mail_body": clean_body,
                    "type": folder_type,
                    "contact_number": contact_number
                })

            logger.info(f"Successfully processed {len(processed_emails)} emails.")

            # Formulate the Google Sheet rows
            with open(CLEAN_DATA_SCHEMA_FILE_PATH, "r") as f:
                schema = yaml.safe_load(f)
            columns = []
            for col in schema.get("columns", []):
                if isinstance(col, dict):
                    columns.extend(list(col.keys()))
                else:
                    columns.append(col)

            logger.info("Verifying keys against clean_data_schema...")
            for idx, record in enumerate(processed_emails):
                record_keys = list(record.keys())
                missing_keys = [col for col in columns if col not in record_keys]
                if missing_keys:
                    logger.warning(f"Record {idx} is missing keys: {missing_keys}")
                extra_keys = [key for key in record_keys if key not in columns]
                if extra_keys:
                    logger.warning(f"Record {idx} has extra unexpected keys: {extra_keys}")

            logger.info("Converting JSON data to 2D array for Google Sheets...")
            rows_to_append = []
            for record in processed_emails:
                row = []
                for col in columns:
                    val = record.get(col)
                    val_str = str(val) if val is not None else ""
                    # Google Sheets limit is 50,000 chars per cell. Truncating to avoid API error.
                    if len(val_str) > 49500:
                        val_str = val_str[:49500] + "... [TRUNCATED]"
                    row.append(val_str)
                rows_to_append.append(row)

            # Export to Google Spreadsheet
            gs_client = self.client_artifact.google_sheet_client
            if GOOGLE_SPREAD_SHEET_ID:
                spreadsheet = gs_client.open_by_key(GOOGLE_SPREAD_SHEET_ID)
            else:
                raise Exception("GOOGLE_SPREAD_SHEET_ID is not configured in environment variables.")
            sheet_name = DATA_TRANSFORMATION_SHEET_NAME
            
            try:
                clean_data_sheet = spreadsheet.worksheet(sheet_name)
                logger.info(f"Worksheet '{sheet_name}' already exists.")
                # Do not clear the existing data, we append as per new requirements
            except Exception:
                logger.info(f"Worksheet '{sheet_name}' does not exist. It will be created.")
                clean_data_sheet = spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=max(20, len(columns)))
                clean_data_sheet.update('A1', [columns])
            
            if rows_to_append:
                logger.info(f"Appending {len(rows_to_append)} rows to '{sheet_name}'...")
                clean_data_sheet.append_rows(rows_to_append)
            else:
                logger.info(f"No new records to append to '{sheet_name}'.")

            logger.info("Skipping local file save as per updated requirements.")

            data_transformation_artifact = DataTransformationArtifact(
                processed_emails=processed_emails
            )

            logger.info("Data Transformation Component completed successfully.")
            return data_transformation_artifact

        except Exception as e:
            logger.error(f"Error occurred during Data Transformation: {e}", exc_info=True)
            raise e
