from dataclasses import dataclass

@dataclass
class ClientEstablishmentArtifact:
    email_account: str
    gmail_service: object
    gmail_credentials: object

@dataclass
class DataIngestionArtifact:
    ingested_emails: list

@dataclass
class DataTransformationArtifact:
    processed_emails: list