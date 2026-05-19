import sys
import os
from dotenv import load_dotenv
# Ensure the root folder (Email-extraction) and backend are in the Python path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root_dir = os.path.dirname(backend_dir)
sys.path.append(root_dir)
sys.path.append(backend_dir)

from backend.logger import logging
from backend.components.client_establishment import ClientEstablishmentComponent
from backend.entity.config_entity import ClientEstablishmentConfig, DataIngestionConfig, DataTransformationConfig, DataValidationConfig, DataExporterConfig
from backend.components.data_ingestion import DataIngestionComponent
from backend.components.data_transformation import DataTransformationComponent
from backend.components.data_validation import DataValidationComponent
from backend.components.data_exporter import DataExporterComponent

load_dotenv()

logger = logging.getLogger("pipeline")

class TrainingPipeline:
    def __init__(self):
        self.client_config = ClientEstablishmentConfig()
        self.data_ingestion_config = DataIngestionConfig()
        self.data_transformation_config = DataTransformationConfig()
        self.data_validation_config = DataValidationConfig()
        self.data_exporter_config = DataExporterConfig()

    def run_pipeline(self):
        try:
            logger.info("========== Starting Training Pipeline ==========")
            client_config = ClientEstablishmentConfig(
            email_account = os.getenv("EMAIL_ACCOUNT")
            )
            # Step 1: Client Establishment
            logger.info(">>> Step 1: Client Establishment")
            client_comp = ClientEstablishmentComponent(client_config)
            client_artifact = client_comp.initiate_clients()
            
            # Step 2: Data Ingestion
            logger.info(">>> Step 2: Data Ingestion")
            data_ingestion_comp = DataIngestionComponent(self.data_ingestion_config, client_artifact)
            data_ingestion_artifact = data_ingestion_comp.initiate_data_ingestion()
            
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
            
            logger.info("========== Training Pipeline Completed Successfully ==========")
            logger.info(f"Final Data Successfully Exported. Report At: {data_exporter_artifact.export_report_file_path}")

        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            sys.exit(1)

if __name__ == "__main__":
    pipeline = TrainingPipeline()
    pipeline.run_pipeline()
