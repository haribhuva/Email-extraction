import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.logger import logging
from backend.exception import MyException
from backend.configurations.IMAP_client import IMAPClient
from backend.configurations.google_sheet_client import GoogleSheetClient
from backend.entity.artifact_entity import ClientEstablishmentArtifact
from backend.entity.config_entity import ClientEstablishmentConfig

class ClientEstablishmentComponent:
    def __init__(self, client_establishment_config: ClientEstablishmentConfig):
        self.config = client_establishment_config
        # self.artifact = client_establishment_artifact

    def initiate_clients(self) -> ClientEstablishmentArtifact:
        try:
            logging.info("Starting Client Establishment Component")

            # ---------- IMAP ----------
            logging.info(f"Initializing IMAP for {self.config.email_account}")
            imap_client = IMAPClient()
            imap_connection, imap_credentials = imap_client.get_client(
                self.config.email_account
            )

            # ---------- Google Sheets (Disabled) ----------
            logging.info("Google Sheets client initialization skipped as per config")

            logging.info("Client Establishment completed successfully")

            return ClientEstablishmentArtifact(
                email_account=self.config.email_account,
                imap_connection=imap_connection,
                imap_credentials=imap_credentials,
                google_sheet_service=None,
                google_sheet_credentials=None,
                google_sheet_client=None
            )

        except Exception as e:
            raise MyException(f"Client Establishment failed: {e}", sys)