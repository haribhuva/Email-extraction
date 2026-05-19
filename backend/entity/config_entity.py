import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from backend.constants import *
from dataclasses import dataclass
from datetime import datetime

TIMESTAMP: str = datetime.now().strftime("%d_%m_%Y_%H_%M_%S")


@dataclass
class TrainingPipelineConfig:
    """Root config anchoring all stage sub-directories."""
    pipeline_name: str = PIPELINE_NAME
    artifact_dir: str = os.path.join(ARTIFACT_DIR, TIMESTAMP)
    timestamp: str = TIMESTAMP

training_pipeline_config: TrainingPipelineConfig = TrainingPipelineConfig()

@dataclass
class ClientEstablishmentConfig:
    email_account: str = EMAIL_ACCOUNT

    client_establishment_dir: str = os.path.join(
        training_pipeline_config.artifact_dir,
        CLIENT_ESTABLISHMENT_DIR_NAME
    )

    client_report_file_path: str = os.path.join(
        client_establishment_dir,
        CLIENT_ESTABLISHMENT_REPORT_FILE_NAME
    )

@dataclass
class DataIngestionConfig:
    data_ingestion_dir: str = os.path.join(
        training_pipeline_config.artifact_dir, DATA_INGESTION_DIR_NAME
    )
    data_ingestion_file_path: str = os.path.join(
        data_ingestion_dir, DATA_INGESTION_FILE_NAME
    )

@dataclass
class DataTransformationConfig:
    data_transformation_dir: str = os.path.join(
        training_pipeline_config.artifact_dir, DATA_TRANSFORMATION_DIR_NAME
    )
    data_transformation_file_path: str = os.path.join(
        data_transformation_dir, DATA_TRANSFORMATION_FILE_NAME
    )

@dataclass
class DataValidationConfig:
    data_validation_dir: str = os.path.join(
        training_pipeline_config.artifact_dir, DATA_VALIDATION_DIR_NAME
    )
    validation_report_file_path: str = os.path.join(
        data_validation_dir, DATA_VALIDATION_REPORT_FILE_NAME
    )
    schema_file_path: str = SCHEMA_FILE_PATH

@dataclass
class DataExporterConfig:
    data_exporter_dir: str = os.path.join(
        training_pipeline_config.artifact_dir, DATA_EXPORTER_DIR_NAME
    )
    export_report_file_path: str = os.path.join(
        data_exporter_dir, DATA_EXPORTER_REPORT_FILE_NAME
    )