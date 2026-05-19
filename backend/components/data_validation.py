import os
import sys
import json
import yaml

# Add the parent directory (backend) or the project root to sys.path
# to allow running this script directly without ModuleNotFoundError.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from backend.logger import logging
from backend.exception import MyException
from backend.entity.config_entity import DataValidationConfig
from backend.entity.artifact_entity import DataTransformationArtifact, DataValidationArtifact


logger = logging.getLogger("data_validation")

class DataValidationComponent:
    def __init__(self, config: DataValidationConfig, transformation_artifact: DataTransformationArtifact):
        self.config = config
        self.transformation_artifact = transformation_artifact

    def initiate_data_validation(self) -> DataValidationArtifact:
        try:
            logger.info("Starting Data Validation Component...")
            
            # Read schema
            if not os.path.exists(self.config.schema_file_path):
                raise FileNotFoundError(f"Schema file not found: {self.config.schema_file_path}")
                
            logger.info(f"Reading schema from: {self.config.schema_file_path}")
            with open(self.config.schema_file_path, "r") as f:
                schema = yaml.safe_load(f)
            expected_columns = schema.get("columns", [])

            # Read processed data
            data_file_path = self.transformation_artifact.processed_emails_file_path
            if not os.path.exists(data_file_path):
                raise FileNotFoundError(f"Processed emails file not found: {data_file_path}")

            logger.info(f"Reading processed data from: {data_file_path}")
            with open(data_file_path, "r", encoding="utf-8") as f:
                processed_data = json.load(f)

            validation_status = True
            error_message = ""

            if not processed_data:
                validation_status = False
                error_message = "Processed data is empty."
            else:
                logger.info("Verifying keys against schema...")
                for idx, record in enumerate(processed_data):
                    record_keys = list(record.keys())
                    
                    # Check for missing keys
                    missing_keys = [col for col in expected_columns if col not in record_keys]
                    if missing_keys:
                        validation_status = False
                        error_message = f"Record {idx} is missing keys: {missing_keys}"
                        break
                        
                    # Check for extra keys
                    extra_keys = [key for key in record_keys if key not in expected_columns]
                    if extra_keys:
                        validation_status = False
                        error_message = f"Record {idx} has extra unexpected keys: {extra_keys}"
                        break

            # Create artifacts directory
            os.makedirs(self.config.data_validation_dir, exist_ok=True)

            report = {
                "Data_Validation_Status": {
                    "status": "Successful" if validation_status else "Failed",
                    "error_message": error_message if not validation_status else "None",
                    "expected_columns": expected_columns
                }
            }

            logger.info(f"Writing validation report to: {self.config.validation_report_file_path}")
            with open(self.config.validation_report_file_path, "w") as f:
                yaml.dump(report, f)

            if not validation_status:
                raise Exception(f"Data Validation Failed: {error_message}")

            logger.info("Data Validation Component completed successfully.")
            return DataValidationArtifact(
                validation_status=validation_status,
                validation_report_file_path=self.config.validation_report_file_path
            )

        except Exception as e:
            raise Exception(f"Error occurred during Data Validation: {e}") from e
