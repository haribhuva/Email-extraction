from dataclasses import dataclass

@dataclass
class ClientEstablishmentArtifact:
    email_account: str
    imap_connection: object
    imap_credentials: object
    google_sheet_service: object = None
    google_sheet_credentials: object = None
    google_sheet_client: object = None

@dataclass
class DataIngestionArtifact:
    ingested_emails: list

@dataclass
class DataTransformationArtifact:
    processed_emails: list