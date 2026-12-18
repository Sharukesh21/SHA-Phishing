import logging
from fastapi import FastAPI
from pythonjsonlogger import jsonlogger

from ml_service.core.config import settings
from ml_service.api.routes import router
from ml_service.core.predictor import predictor
from ml_service.mlops.scheduler import start_scheduler

def setup_logging():
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Remove existing handlers to avoid duplicates
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    logHandler = logging.StreamHandler()
    formatter = jsonlogger.JsonFormatter(
        '%(timestamp)s %(level)s %(name)s %(message)s',
        rename_fields={"levelname": "level", "asctime": "timestamp"}
    )
    logHandler.setFormatter(formatter)
    logger.addHandler(logHandler)

setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="SHA Machine Learning Inference Microservice",
    version="1.0.0"
)

app.include_router(router)

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up ML Service...")
    # Start background thread to monitor and auto-reload models
    predictor.start_monitoring()
    
    # Start MLOps Retraining Scheduler
    start_scheduler()

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down ML Service...")
    predictor.stop_monitoring()
