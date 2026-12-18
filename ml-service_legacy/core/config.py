import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "SHA ML Service"
    API_V1_STR: str = "/api/v1"
    
    # Model paths
    URL_MODEL_PATH: str = os.getenv("URL_MODEL_PATH", "models/rf_url_model.pkl")
    EMAIL_MODEL_PATH: str = os.getenv("EMAIL_MODEL_PATH", "models/rf_email_model.pkl")
    
    # MLOps config
    DATASET_CACHE_DIR: str = os.getenv("DATASET_CACHE_DIR", "/tmp/sha_datasets")
    MODEL_METADATA_PATH: str = os.getenv("MODEL_METADATA_PATH", "models/model_version.json")
    
    # Scheduler
    ENABLE_RETRAINING: bool = os.getenv("ENABLE_RETRAINING", "True").lower() == "true"
    
    class Config:
        case_sensitive = True

settings = Settings()
