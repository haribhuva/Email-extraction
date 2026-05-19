import os
import json
import yaml
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from backend.logger import logging
from backend.constants import GOOGLE_SPREAD_SHEET_ID, WORKSHEET_NAME, CLEAR_EXISTING_SHEET_DATA, SCHEMA_FILE_PATH
from backend.entity.config_entity import DataExporterConfig
from backend.entity.artifact_entity import DataTransformationArtifact, DataValidationArtifact, ClientEstablishmentArtifact, DataExporterArtifact

logger = logging.getLogger("data_exporter")

class DataExporterComponent:
    def __init__(self, config: DataExporterConfig, 
                 validation_artifact: DataValidationArtifact,
                 transformation_artifact: DataTransformationArtifact,
                 client_artifact: ClientEstablishmentArtifact):
        self.config = config
        self.validation_artifact = validation_artifact
        self.transformation_artifact = transformation_artifact
        self.client_artifact = client_artifact

    def initiate_data_export(self) -> DataExporterArtifact:
        try:
            logger.info("Starting Data Exporter Component...")
            
            if not self.validation_artifact.validation_status:
                raise Exception("Cannot export data because Data Validation failed.")

            # Read Schema to determine header order
            logger.info("Reading schema to determine column order...")
            with open(SCHEMA_FILE_PATH, "r") as f:
                schema = yaml.safe_load(f)
            columns = schema.get("columns", [])

            # Read Processed JSON Data
            data_file_path = self.transformation_artifact.processed_emails_file_path
            logger.info(f"Reading validated data from: {data_file_path}")
            with open(data_file_path, "r", encoding="utf-8") as f:
                processed_data = json.load(f)

            # Convert JSON array of dicts to 2D list
            logger.info("Converting JSON data to 2D array for Google Sheets...")
            rows = [columns] # First row is the header
            for record in processed_data:
                # Ensure correct order and handle None -> ""
                row = [str(record.get(col, "")) if record.get(col) is not None else "" for col in columns]
                rows.append(row)

            # Connect to Google Sheets
            logger.info("Connecting to Google Sheets...")
            gs_client = self.client_artifact.google_sheet_client
            spreadsheet = gs_client.open_by_key(GOOGLE_SPREAD_SHEET_ID)
            
            logger.info(f"Opening worksheet: {WORKSHEET_NAME}")
            try:
                worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
            except Exception as e:
                logger.error(f"Worksheet '{WORKSHEET_NAME}' not found. Please ensure it is created.")
                raise e

            if CLEAR_EXISTING_SHEET_DATA:
                logger.info(f"Clearing existing data in worksheet '{WORKSHEET_NAME}'...")
                worksheet.clear()

            logger.info(f"Uploading {len(rows)-1} rows of data to Google Sheets...")
            # We use update instead of append_rows for massive bulk upload to start exactly at A1.
            # Depending on gspread version, update supports (range, values)
            worksheet.update('A1', rows)

            logger.info("Data successfully uploaded to Google Sheets.")

            # Create artifacts directory
            os.makedirs(self.config.data_exporter_dir, exist_ok=True)

            report = {
                "Data_Exporter_Status": {
                    "status": "Successful",
                    "rows_exported": len(rows) - 1,
                    "cleared_existing": CLEAR_EXISTING_SHEET_DATA
                }
            }

            logger.info(f"Writing export report to: {self.config.export_report_file_path}")
            with open(self.config.export_report_file_path, "w") as f:
                yaml.dump(report, f)

            logger.info("Data Exporter Component completed successfully.")
            return DataExporterArtifact(
                export_status=True,
                export_report_file_path=self.config.export_report_file_path
            )

        except Exception as e:
            logger.error(f"Error occurred during Data Export: {e}", exc_info=True)
            raise e
