import sys
import os
from dotenv import load_dotenv
# Ensure the root folder (Email-extraction) and backend are in the Python path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root_dir = os.path.dirname(backend_dir)
sys.path.append(root_dir)
sys.path.append(backend_dir)

from backend.entity.artifact_entity import ClientEstablishmentArtifact
from backend.exception import MyException
from backend.logger import logging
from backend.components.client_establishment import ClientEstablishmentComponent
from backend.entity.config_entity import ClientEstablishmentConfig, DataIngestionConfig, DataTransformationConfig
from backend.components.data_ingestion import DataIngestionComponent
from backend.components.data_transformation import DataTransformationComponent

load_dotenv()

class TrainingPipeline:
    def __init__(self):
        self.data_ingestion_config = DataIngestionConfig()

    def run_pipeline(self):
        try:
            logging.info("========== Starting Training Pipeline ==========")
            client_config = ClientEstablishmentConfig(
            email_account = os.getenv("EMAIL_ACCOUNT")
            )
            # Step 1: Client Establishment
            logging.info(">>> Step 1: Client Establishment")
            client_comp = ClientEstablishmentComponent(client_config)
            client_artifact = client_comp.initiate_clients()

            # Step 2: Data Ingestion
            logging.info(">>> Step 2: Data Ingestion")
            data_ingestion_comp = DataIngestionComponent(self.data_ingestion_config, client_artifact)
            data_ingestion_artifact = data_ingestion_comp.initiate_data_ingestion()

            # Step 3: Data Transformation
            logging.info(">>> Step 3: Data Transformation")
            data_transformation_config = DataTransformationConfig()
            data_transformation_comp = DataTransformationComponent(data_transformation_config, data_ingestion_artifact, client_artifact)
            data_transformation_artifact = data_transformation_comp.initiate_data_transformation()

        except Exception as e:
            raise MyException(f"Pipeline failed: {e}", sys)
            # sys.exit(1)

if __name__ == "__main__":
    pipeline = TrainingPipeline()
    pipeline.run_pipeline()