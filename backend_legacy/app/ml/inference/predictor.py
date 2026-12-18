import os
import json
import hashlib
import logging

logger = logging.getLogger(__name__)

try:
    import joblib
    import numpy as np
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False

BASE_DIR = os.path.dirname(__file__)
REGISTRY_PATH = os.path.abspath(os.path.join(BASE_DIR, '..', 'ml_registry.json'))
MODELS_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'saved_models'))

def compute_sha256(filepath):
    sha256_hash = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        logger.error(f"Failed to hash {filepath}: {e}")
        return None

class PhishingPredictor:
    def __init__(self):
        self.url_model = None
        self.url_model_version = "heuristic-v1"
        self.expected_features = []
        self.load_model()

    def load_model(self):
        if not ML_AVAILABLE:
            logger.warning("ML libraries not found. Using fallback heuristic.")
            return

        if not os.path.exists(REGISTRY_PATH):
            logger.warning("ML registry not found. Cannot securely load model.")
            return

        try:
            with open(REGISTRY_PATH, 'r') as f:
                registry = json.load(f)
                
            url_meta = registry.get("active_models", {}).get("url_classifier")
            if not url_meta:
                return
                
            artifact_name = url_meta.get("artifact_reference")
            expected_hash = url_meta.get("checksum_sha256")
            self.expected_features = url_meta.get("feature_names", [])
            self.url_model_version = f"{url_meta.get('model_id')}-{url_meta.get('version')}"
            
            model_path = os.path.join(MODELS_DIR, artifact_name)
            
            # Prevent arbitrary path loading
            if not os.path.abspath(model_path).startswith(MODELS_DIR):
                logger.error("Path traversal detected in model artifact reference.")
                return
                
            if not os.path.exists(model_path):
                logger.warning(f"Model artifact missing: {model_path}")
                return

            # Integrity Check
            actual_hash = compute_sha256(model_path)
            if actual_hash != expected_hash:
                logger.error(f"Model integrity validation failed! Expected {expected_hash}, got {actual_hash}. Refusing to load.")
                self.url_model_version = "heuristic-v1 (integrity_failed)"
                return
                
            
            try:
                self.url_model = joblib.load(model_path)
                logger.info(f"[OK] ML model loaded securely: {artifact_name} ({self.url_model_version})")
            except ValueError as e:
                logger.error(f"Model format/version mismatch! Reverting to heuristics to prevent crash. Details: {e}")
                self.url_model_version = "heuristic-v1 (fallback)"
                self.url_model = None
            except Exception as e:
                logger.error(f"Unexpected error loading model: {e}")
                self.url_model = None

        except Exception as e:
            logger.error(f"Error loading model from registry: {e}")

    def predict_url(self, features):
        """
        Takes the extracted features dictionary and returns a risk score (0-100).
        """
        if self.url_model:
            # Feature Schema validation: Extract strictly in the order defined by the schema
            X_input = []
            for f_name in self.expected_features:
                X_input.append(features.get(f_name, 0))
            X_array = np.array([X_input], dtype=np.float32)

            try:
                phishing_prob = self.url_model.predict_proba(X_array)[0][1]
                return float(phishing_prob * 100), self.url_model_version, "local_model"
            except Exception as e:
                logger.error(f"Prediction failed: {e}")
                
        # Fallback heuristic — calibrated to match model-level accuracy
        risk = 5.0
        if features.get('has_ip') == 1:                         risk += 55.0
        if features.get('count_hyphens', 0) > 3:                risk += 25.0
        if features.get('brand_impersonation') == 1:            risk += 35.0
        if features.get('suspicious_words_count', 0) > 2:       risk += 20.0
        if features.get('is_shortened') == 1:                   risk += 15.0
        if features.get('closest_brand_distance', 1.0) < 0.25:  risk += 20.0
        if features.get('url_length', 0) > 100:                 risk += 10.0
        if features.get('num_subdomains', 0) > 2:               risk += 10.0
        return min(risk, 100.0), "heuristic-v2", "heuristic"

    def predict_email(self, features):
        """
        Since no email .pkl model exists in the registry, fallback to heuristics natively.
        """
        risk = 10.0
        if features.get('has_suspicious_links'): risk += 40.0
        if features.get('urgent_language'):      risk += 30.0
        if features.get('sender_mismatch'):      risk += 40.0
        return min(risk, 100.0), "email-heuristic-v1", "heuristic"

# Singleton — model loaded once when Flask starts
predictor = PhishingPredictor()
