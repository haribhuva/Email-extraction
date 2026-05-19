import os
import yaml
import sys
from datetime import datetime

from backend.logger import logging
from backend.exception import MyException
from backend.configurations.IMAP_client import IMAPClient
from backend.configurations.google_sheet_client import GoogleSheetClient
from backend.entity.artifact_entity import ClientEstablishmentArtifact
from backend.entity.config_entity import ClientEstablishmentConfig
from backend.constants import SCHEMA_FILE_PATH

logger = logging.getLogger("logging")


class ClientEstablishmentComponent:
    def __init__(self, config: ClientEstablishmentConfig):
        self.config = config

    def initiate_clients(self) -> ClientEstablishmentArtifact:
        try:
            logger.info("Starting Client Establishment Component")

            # ---------- IMAP ----------
            logger.info(f"Initializing IMAP for {self.config.email_account}")
            imap_client = IMAPClient()
            imap_conn, imap_creds = imap_client.get_client(
                self.config.email_account
            )

            # ---------- Google Sheets ----------
            logger.info("Initializing Google Sheets client")
            sheet_client = GoogleSheetClient()
            sheet_service, sheet_creds = sheet_client.get_client()

            # ---------- Artifact directory ----------
            os.makedirs(self.config.client_establishment_dir, exist_ok=True)

            # ---------- Report ----------
            report = {
                "client_establishment": {
                    "email_account": self.config.email_account,
                    "imap": "successful",
                    "google_sheets": "successful",
                    "timestamp": datetime.utcnow().isoformat()
                }
            }

            with open(self.config.client_report_file_path, "w") as f:
                yaml.dump(report, f)

            logger.info("Client Establishment completed successfully")

            return ClientEstablishmentArtifact(
                email_account=self.config.email_account,
                imap_connection=imap_conn,
                imap_credentials=imap_creds,
                sheet_service=sheet_service,
                sheet_credentials=sheet_creds,
                google_sheet_client=sheet_service
            )

        except Exception as e:
            logger.error("Client Establishment failed", exc_info=True)

            os.makedirs(self.config.client_establishment_dir, exist_ok=True)

            error_report = {
                "client_establishment": {
                    "email_account": self.config.email_account,
                    "status": "failed",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                }
            }

            with open(self.config.client_report_file_path, "w") as f:
                yaml.dump(error_report, f)

            raise MyException("Client Establishment failed", sys)