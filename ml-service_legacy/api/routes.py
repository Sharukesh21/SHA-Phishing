from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import logging

from ml_service.core.predictor import predictor, PredictionResult

logger = logging.getLogger(__name__)
router = APIRouter()

class URLScanRequest(BaseModel):
    url: str

class EmailScanRequest(BaseModel):
    content: str

@router.post("/predict/url", response_model=PredictionResult)
async def predict_url(request: URLScanRequest):
    try:
        result = predictor.predict_url(request.url)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error predicting URL: {e}")
        raise HTTPException(status_code=500, detail="Internal ML Service Error")

@router.post("/predict/email", response_model=PredictionResult)
async def predict_email(request: EmailScanRequest):
    try:
        result = predictor.predict_email(request.content)
        return result
    except Exception as e:
        logger.error(f"Error predicting email: {e}")
        raise HTTPException(status_code=500, detail="Internal ML Service Error")

@router.get("/health/liveness")
async def liveness():
    return {"status": "ok"}

@router.get("/health/readiness")
async def readiness():
    # If models are required to be loaded, we check here
    # For now, predictor falls back gracefully if models are missing
    return {"status": "ready", "url_model_loaded": predictor.url_model is not None}

@router.get("/model/version")
async def model_version():
    return {
        "url_model_hash": predictor.url_model_hash,
        "email_model_hash": predictor.email_model_hash
    }
