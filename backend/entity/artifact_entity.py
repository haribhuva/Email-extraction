from dataclasses import dataclass

@dataclass
class ClientEstablishmentArtifact:
    email_account: str
    imap_connection: object
    imap_credentials: object
    google_sheet_service: object
    google_sheet_credentials: object
    google_sheet_client: object

@dataclass
class DataIngestionArtifact:
    ingested_emails: list

@dataclass
class DataTransformationArtifact:
    processed_emails: list

@dataclass
class DataExporterArtifact:
    export_status: bool
    export_report_file_path: str