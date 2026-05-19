import os
import json
import re
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from email.utils import getaddresses
from backend.logger import logging
from backend.entity.config_entity import DataTransformationConfig
from backend.entity.artifact_entity import DataIngestionArtifact, DataTransformationArtifact

logger = logging.getLogger("data_transformation")

class DataTransformationComponent:
    def __init__(self, config: DataTransformationConfig, ingestion_artifact: DataIngestionArtifact):
        self.config = config
        self.ingestion_artifact = ingestion_artifact

    def extract_phone_number(self, text):
        """Extracts the first valid phone number found in the text."""
        if not text:
            return None
        # Improved regex for international and local numbers
        phone_pattern = re.compile(r'(?:(?:\+?\d{1,3}[-.\s]?))?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}(?:\s?(?:ext|x)\s?\d{1,5})?', re.IGNORECASE)
        matches = phone_pattern.findall(text)
        
        for m in matches:
            if len(re.sub(r'\D', '', m)) >= 10:
                return m.strip()
        
        # Fallback
        fallback_pattern = re.compile(r'\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}')
        matches = fallback_pattern.findall(text)
        for m in matches:
            if len(re.sub(r'\D', '', m)) >= 10:
                return m.strip()
                
        return None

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

    def initiate_data_transformation(self) -> DataTransformationArtifact:
        try:
            logger.info("Starting Data Transformation Component...")
            
            raw_file_path = self.ingestion_artifact.ingested_emails_file_path
            if not os.path.exists(raw_file_path):
                raise FileNotFoundError(f"Raw emails file not found: {raw_file_path}")

            logger.info(f"Reading raw emails from: {raw_file_path}")
            with open(raw_file_path, "r", encoding="utf-8") as f:
                raw_emails = json.load(f)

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
                
                date_formatted, time_formatted = self.parse_date_time(email_data.get("date", ""))
                
                # The schema validation expects these exact keys (e.g., from schema.yaml)
                processed_emails.append({
                    "name": name,
                    "company_name": company_name,
                    "mail_id": mail_id,
                    "contact_number": contact_number,
                    "type": folder_type,
                    "time": time_formatted,
                    "date": date_formatted
                })

            logger.info(f"Successfully processed {len(processed_emails)} emails.")

            # Create artifacts directory
            os.makedirs(self.config.data_transformation_dir, exist_ok=True)

            logger.info(f"Saving processed schema data to: {self.config.data_transformation_file_path}")
            with open(self.config.data_transformation_file_path, "w", encoding="utf-8") as f:
                json.dump(processed_emails, f, indent=4, ensure_ascii=False)

            data_transformation_artifact = DataTransformationArtifact(
                processed_emails_file_path=self.config.data_transformation_file_path
            )

            logger.info("Data Transformation Component completed successfully.")
            return data_transformation_artifact

        except Exception as e:
            logger.error(f"Error occurred during Data Transformation: {e}", exc_info=True)
            raise e
