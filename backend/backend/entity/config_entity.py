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
    timestamp: str = TIMESTAMP

training_pipeline_config: TrainingPipelineConfig = TrainingPipelineConfig()

@dataclass
class ClientEstablishmentConfig:
    email_account: str = EMAIL_ACCOUNT

@dataclass
class DataIngestionConfig:
    pass

@dataclass
class DataTransformationConfig:
    pass