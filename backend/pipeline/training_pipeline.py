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
from backend.entity.config_entity import ClientEstablishmentConfig, DataIngestionConfig, DataTransformationConfig
from backend.components.data_ingestion import DataIngestionComponent
from backend.components.data_transformation import DataTransformationComponent

load_dotenv()

logger = logging.getLogger("pipeline")

class TrainingPipeline:
    def __init__(self):
        self.client_config = ClientEstablishmentConfig()
        self.data_ingestion_config = DataIngestionConfig()
        self.data_transformation_config = DataTransformationConfig()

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
            # Note: We pass the client_artifact too because DataTransformation needs to talk to Google Sheets now
            data_transformation_comp = DataTransformationComponent(self.data_transformation_config, data_ingestion_artifact, client_artifact)
            data_transformation_artifact = data_transformation_comp.initiate_data_transformation()
            
            logger.info("========== Training Pipeline Completed Successfully ==========")

        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            sys.exit(1)

if __name__ == "__main__":
    pipeline = TrainingPipeline()
    pipeline.run_pipeline()
