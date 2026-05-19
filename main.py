import sys
import os
import json
from dotenv import load_dotenv

# Ensure the root folder (Email-extraction) and backend are in the Python path
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(backend_dir)
sys.path.append(os.path.join(backend_dir, "backend"))

from backend.logger import logging
from backend.components.client_establishment import ClientEstablishmentComponent
from backend.entity.config_entity import ClientEstablishmentConfig, DataIngestionConfig, DataTransformationConfig, DataValidationConfig, DataExporterConfig
from backend.components.data_transformation import DataTransformationComponent
from backend.components.data_validation import DataValidationComponent
from backend.components.data_exporter import DataExporterComponent
from backend.entity.artifact_entity import DataIngestionArtifact

load_dotenv()

logger = logging.getLogger("half_pipeline")

class HalfPipeline:
    def __init__(self):
        self.client_config = ClientEstablishmentConfig()
        self.data_ingestion_config = DataIngestionConfig()
        self.data_transformation_config = DataTransformationConfig()
        self.data_validation_config = DataValidationConfig()
        self.data_exporter_config = DataExporterConfig()

    def merge_ingestion_data(self):
        # We merge the two given folders into the current pipeline's ingestion path
        folders_to_process = [
            "artifacts/18_05_2026_17_02_16/data_ingestion/raw_emails.json",
            "artifacts/19_05_2026_13_38_53/data_ingestion/raw_emails.json"
        ]
        all_emails = []
        for path in folders_to_process:
            if os.path.exists(path):
                logger.info(f"Loading data from {path}")
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    all_emails.extend(data)
            else:
                logger.warning(f"File not found: {path}")
        
        os.makedirs(self.data_ingestion_config.data_ingestion_dir, exist_ok=True)
        with open(self.data_ingestion_config.data_ingestion_file_path, "w", encoding="utf-8") as f:
            json.dump(all_emails, f, indent=4, ensure_ascii=False)
            
        logger.info(f"Merged {len(all_emails)} records into {self.data_ingestion_config.data_ingestion_file_path}")
        
        return DataIngestionArtifact(
            ingested_emails_file_path=self.data_ingestion_config.data_ingestion_file_path
        )

    def run_pipeline(self):
        try:
            logger.info("========== Starting Half Pipeline ==========")
            client_config = ClientEstablishmentConfig(
                email_account=os.getenv("EMAIL_ACCOUNT")
            )
            
            # Step 1: Client Establishment (needed for google sheets export)
            logger.info(">>> Step 1: Client Establishment")
            client_comp = ClientEstablishmentComponent(client_config)
            client_artifact = client_comp.initiate_clients()
            
            # Step 2: Merge Data (Mock Data Ingestion)
            logger.info(">>> Step 2: Merge Data (Mocking Data Ingestion)")
            data_ingestion_artifact = self.merge_ingestion_data()
            
            # Step 3: Data Transformation
            logger.info(">>> Step 3: Data Transformation")
            data_transformation_comp = DataTransformationComponent(self.data_transformation_config, data_ingestion_artifact)
            data_transformation_artifact = data_transformation_comp.initiate_data_transformation()
            
            # Step 4: Data Validation
            logger.info(">>> Step 4: Data Validation")
            data_validation_comp = DataValidationComponent(self.data_validation_config, data_transformation_artifact)
            data_validation_artifact = data_validation_comp.initiate_data_validation()
            
            # Step 5: Data Exporter
            logger.info(">>> Step 5: Data Exporter")
            data_exporter_comp = DataExporterComponent(
                self.data_exporter_config, 
                data_validation_artifact, 
                data_transformation_artifact, 
                client_artifact
            )
            data_exporter_artifact = data_exporter_comp.initiate_data_export()
            
            logger.info("========== Half Pipeline Completed Successfully ==========")
            logger.info(f"Final Data Successfully Exported. Report At: {data_exporter_artifact.export_report_file_path}")

        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            raise

if __name__ == "__main__":
    pipeline = HalfPipeline()
    pipeline.run_pipeline()
