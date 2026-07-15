import sys
import os
from dotenv import load_dotenv
from pymongo import MongoClient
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
from backend.constants import MONGO_DB_URL, MONGO_DB_NAME, MONGO_MONITORED_COLLECTION_NAME

load_dotenv()

class TrainingPipeline:
    def __init__(self):
        self.data_ingestion_config = DataIngestionConfig()

    def get_monitored_emails(self):
        try:
            client = MongoClient(MONGO_DB_URL)
            db = client[MONGO_DB_NAME]
            collection = db[MONGO_MONITORED_COLLECTION_NAME]
            emails = []
            for doc in collection.find({}, {"email": 1}):
                if "email" in doc:
                    emails.append(doc["email"])
            return emails
        except Exception as e:
            logging.error(f"Error fetching monitored emails from MongoDB: {e}")
            raise MyException(f"Error fetching monitored emails: {e}", sys)
        finally:
            if 'client' in locals():
                client.close()

    def run_pipeline(self):
        try:
            logging.info("========== Starting Training Pipeline ==========")
            monitored_emails = self.get_monitored_emails()
            if not monitored_emails:
                logging.info("No monitored emails found in the database. Pipeline finished.")
                return

            logging.info(f"Found {len(monitored_emails)} monitored emails to process.")

            for email_account in monitored_emails:
                logging.info(f"========== Processing email: {email_account} ==========")
                client_config = ClientEstablishmentConfig(
                    email_account=email_account
                )
                
                # Step 1: Client Establishment
                logging.info(f">>> Step 1: Client Establishment for {email_account}")
                client_comp = ClientEstablishmentComponent(client_config)
                client_artifact = client_comp.initiate_clients()

                # Step 2 & 3: Parallel Data Ingestion and Transformation
                logging.info(f">>> Step 2 & 3: Parallel Data Ingestion and Transformation for {email_account}")
                import threading
                import queue
                
                email_queue = queue.Queue(maxsize=10)
                
                data_ingestion_comp = DataIngestionComponent(self.data_ingestion_config, client_artifact)
                data_transformation_config = DataTransformationConfig()
                
                # Note: We remove the static ingestion_artifact from DataTransformationComponent
                data_transformation_comp = DataTransformationComponent(data_transformation_config, None, client_artifact)
                
                def run_transform():
                    try:
                        data_transformation_comp.initiate_data_transformation(email_queue)
                    except Exception as e:
                        logging.error(f"Transformation thread crashed for {email_account}: {e}", exc_info=True)
                
                # Start transformation in a separate thread
                transform_thread = threading.Thread(target=run_transform)
                transform_thread.start()

                # Run ingestion in the main thread (it will push to email_queue)
                data_ingestion_artifact = data_ingestion_comp.initiate_data_ingestion(email_queue)

                # Wait for transformation to finish processing all queue items
                transform_thread.join()
                
                logging.info(f"========== Completed processing for email: {email_account} ==========\n")

            logging.info("========== Pipeline processing for all monitored emails completed ==========")

        except Exception as e:
            raise MyException(f"Pipeline failed: {e}", sys)

if __name__ == "__main__":
    pipeline = TrainingPipeline()
    pipeline.run_pipeline()