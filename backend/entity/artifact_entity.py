from dataclasses import dataclass

@dataclass()
class ClientEstablishmentArtifact:
    email_account: str
    imap_connection: object
    imap_credentials: object
    sheet_service: object
    sheet_credentials: object
    google_sheet_client: object

@dataclass
class DataIngestionArtifact:
    ingested_emails_file_path: str

@dataclass
class DataTransformationArtifact:
    processed_emails_file_path: str

@dataclass
class DataValidationArtifact:
    validation_status: bool
    validation_report_file_path: str

@dataclass
class DataExporterArtifact:
    export_status: bool
    export_report_file_path: str