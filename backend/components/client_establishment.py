import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.logger import logging
from backend.exception import MyException
from backend.configurations.gmail_client import GmailClient
from backend.entity.artifact_entity import ClientEstablishmentArtifact
from backend.entity.config_entity import ClientEstablishmentConfig

class ClientEstablishmentComponent:
    def __init__(self, client_establishment_config: ClientEstablishmentConfig):
        self.config = client_establishment_config

    def initiate_clients(self) -> ClientEstablishmentArtifact:
        try:
            logging.info("Starting Client Establishment Component")

            # ---------- GMAIL API ----------
            logging.info(f"Initializing Gmail API for {self.config.email_account}")
            gmail_client = GmailClient()
            gmail_service, gmail_credentials = gmail_client.get_client(
                self.config.email_account
            )

            logging.info("Client Establishment completed successfully")

            return ClientEstablishmentArtifact(
                email_account=self.config.email_account,
                gmail_service=gmail_service,
                gmail_credentials=gmail_credentials
            )

        except Exception as e:
            raise MyException(f"Client Establishment failed: {e}", sys)