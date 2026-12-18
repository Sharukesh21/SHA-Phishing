import os
import time
import hashlib
import threading
import logging
import joblib
from pydantic import BaseModel
from typing import Dict, Any

from ml_service.core.config import settings
from ml_service.feature_extractors.url_features import URLFeatureExtractor
from ml_service.feature_extractors.email_features import EmailFeatureExtractor

logger = logging.getLogger(__name__)

class PredictionResult(BaseModel):
    risk_score: float
    status: str
    features_extracted: int
    features: Dict[str, Any]

def get_file_hash(filepath: str) -> str:
    if not os.path.exists(filepath):
        return ""
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        buf = f.read(65536)
        while len(buf) > 0:
            hasher.update(buf)
            buf = f.read(65536)
    return hasher.hexdigest()

class MLPredictor:
    def __init__(self):
        self.url_model = None
        self.email_model = None
        self.url_model_hash = ""
        self.email_model_hash = ""
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._monitor_thread = None

    def load_models(self):
        with self._lock:
            # Load URL Model
            if os.path.exists(settings.URL_MODEL_PATH):
                current_hash = get_file_hash(settings.URL_MODEL_PATH)
                if current_hash != self.url_model_hash:
                    logger.info(f"Loading URL model from {settings.URL_MODEL_PATH}")
                    try:
                        self.url_model = joblib.load(settings.URL_MODEL_PATH)
                        self.url_model_hash = current_hash
                        logger.info("URL model loaded successfully.")
                    except Exception as e:
                        logger.error(f"Failed to load URL model: {e}")

            # Load Email Model (currently we only have a rule-based one in Flask,
            # but if MLOps trains a Random Forest for email, we load it here)
            if os.path.exists(settings.EMAIL_MODEL_PATH):
                current_hash = get_file_hash(settings.EMAIL_MODEL_PATH)
                if current_hash != self.email_model_hash:
                    logger.info(f"Loading Email model from {settings.EMAIL_MODEL_PATH}")
                    try:
                        self.email_model = joblib.load(settings.EMAIL_MODEL_PATH)
                        self.email_model_hash = current_hash
                        logger.info("Email model loaded successfully.")
                    except Exception as e:
                        logger.error(f"Failed to load Email model: {e}")

    def start_monitoring(self):
        self.load_models()
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def stop_monitoring(self):
        self._stop_event.set()
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2.0)

    def _monitor_loop(self):
        while not self._stop_event.is_set():
            time.sleep(10)  # Check every 10 seconds
            self.load_models()

    def predict_url(self, url: str) -> PredictionResult:
        features = URLFeatureExtractor.extract_features(url)
        if not features:
            raise ValueError("Invalid URL format")
        
        # We need the dictionary format of features for response, but list for model
        feature_names = [
            'url_length', 'domain_length', 'path_length', 'count_dots',
            'count_hyphens', 'count_at', 'count_question', 'count_equal',
            'count_percent', 'has_ip', 'is_https', 'num_subdomains',
            'suspicious_word_count', 'count_slashes', 'query_length'
        ]
        feature_dict = dict(zip(feature_names, features))

        risk_score = 0.0
        with self._lock:
            if self.url_model:
                try:
                    # Model expects a 2D array
                    pred_prob = self.url_model.predict_proba([features])[0]
                    # Assume class 1 is phishing
                    risk_score = float(pred_prob[1]) * 100.0
                except Exception as e:
                    logger.error(f"Prediction error: {e}")
            else:
                # STRICT MODE: Fail loudly if ML model is missing.
                raise ValueError("FATAL: URL Random Forest ML model (url_model.pkl) is not loaded. Cannot perform ML inference. Please run the training pipeline first.")
                
                # Unreachable
                if feature_dict.get('has_ip') or feature_dict.get('suspicious_word_count', 0) > 2:
                    risk_score = 80.0
                else:
                    risk_score = 10.0

        status = "safe"
        if risk_score > 75:
            status = "phishing"
        elif risk_score > 40:
            status = "suspicious"

        return PredictionResult(
            risk_score=risk_score,
            status=status,
            features_extracted=len(features),
            features=feature_dict
        )

    def predict_email(self, content: str) -> PredictionResult:
        features = EmailFeatureExtractor.extract_features(content)
        
        risk_score = 0.0
        with self._lock:
            if self.email_model:
                try:
                    # Format features for email model if it exists
                    # Assuming Email model uses a specific list of features
                    # This will be populated by MLOps when training the email RF model
                    pass
                except Exception as e:
                    logger.error(f"Email prediction error: {e}")
            else:
                # STRICT MODE: If the ML model is missing, fail loud. Do not silently fall back to heuristics.
                raise ValueError("FATAL: Email Random Forest ML model (email_model.pkl) is not loaded. Cannot perform ML inference. Please run the training pipeline first.")
                
                # Unreachable fallback code removed for enterprise strictness
                risk_score += features.get('urgency_keyword_count', 0) * 18.0
                risk_score += features.get('financial_keyword_count', 0) * 10.0
                link_count = features.get('link_count', 0)
                if link_count > 0:
                    risk_score += 15.0
                if link_count > 2:
                    risk_score += (link_count - 2) * 8.0
                if features.get('has_ip_link', 0):
                    risk_score += 30.0
                if features.get('suspicious_sender', 0):
                    risk_score += 25.0
                if features.get('body_length', 0) < 80:
                    risk_score += 10.0
                
        risk_score = min(risk_score, 100.0)

        status = "safe"
        if risk_score > 75:
            status = "phishing"
        elif risk_score > 35:
            status = "suspicious"

        return PredictionResult(
            risk_score=risk_score,
            status=status,
            features_extracted=len(features),
            features=features
        )

predictor = MLPredictor()
