import os
import json
import logging
import datetime
from typing import Dict, Any

import pandas as pd
import numpy as np
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix

from ml_service.core.config import settings
from ml_service.mlops.dataset_providers import get_all_providers
from ml_service.feature_extractors.url_features import URLFeatureExtractor

logger = logging.getLogger(__name__)

class MLOpsPipeline:
    def __init__(self):
        self.providers = get_all_providers()
        self.metrics_thresholds = {
            "accuracy": 0.85,
            "f1": 0.85
        }

    def run_pipeline(self):
        logger.info("Starting MLOps Retraining Pipeline...")
        
        # 1. Gather Data
        dfs = []
        for provider in self.providers:
            df = provider.download_data()
            df = provider.validate_data(df)
            if not df.empty:
                dfs.append(df)
        
        if not dfs:
            logger.error("No data collected from providers. Aborting pipeline.")
            return

        combined_df = pd.concat(dfs, ignore_index=True)
        combined_df = combined_df.drop_duplicates(subset=["url"])
        logger.info(f"Total unique records collected: {len(combined_df)}")

        # For this prototype pipeline, we'll only train if we have a mix of classes
        if combined_df["label"].nunique() < 2:
            logger.warning("Not enough class variance to train. (e.g. only phishing URLs downloaded). Aborting.")
            return

        # 2. Feature Extraction
        logger.info("Extracting features...")
        features_list = []
        labels = []
        for _, row in combined_df.iterrows():
            f = URLFeatureExtractor.extract_features(row["url"])
            if f:
                # Remove string/categorical features before converting to numeric array
                numeric_f = {k: v for k, v in f.items() if isinstance(v, (int, float, bool))}
                features_list.append(list(numeric_f.values()))
                labels.append(row["label"])

        X = np.array(features_list, dtype=np.float32)
        y = np.array(labels, dtype=np.int32)
        logger.info(f"Extracted features for {len(X)} records.")

        # 3. Train / Validation Split
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        
        # 4. Train Model
        logger.info("Training new Random Forest model...")
        model = RandomForestClassifier(n_estimators=100, max_depth=20, n_jobs=-1, random_state=42)
        model.fit(X_train, y_train)

        # 5. Evaluate
        logger.info("Evaluating model...")
        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1] if len(np.unique(y)) > 1 else np.zeros(len(y_test))

        metrics = {
            "accuracy": accuracy_score(y_test, y_pred),
            "precision": precision_score(y_test, y_pred, zero_division=0),
            "recall": recall_score(y_test, y_pred, zero_division=0),
            "f1": f1_score(y_test, y_pred, zero_division=0),
            "roc_auc": roc_auc_score(y_test, y_prob) if len(np.unique(y_test)) > 1 else 0.0,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        logger.info(f"New Model Metrics: {metrics}")

        # 6. Compare & Save
        self._evaluate_and_save(model, metrics)

    def _evaluate_and_save(self, new_model, new_metrics):
        # Load existing metrics if available
        old_metrics = {}
        if os.path.exists(settings.MODEL_METADATA_PATH):
            try:
                with open(settings.MODEL_METADATA_PATH, "r") as f:
                    data = json.load(f)
                    old_metrics = data.get("url_model", {}).get("metrics", {})
            except Exception as e:
                logger.warning(f"Could not load old metrics: {e}")

        # Simple improvement check
        is_better = True
        if old_metrics:
            # We require strictly better F1 score, or fallback to Thresholds if first time
            if new_metrics["f1"] <= old_metrics.get("f1", 0):
                is_better = False
                logger.info(f"New model F1 ({new_metrics['f1']:.4f}) is NOT better than old F1 ({old_metrics.get('f1', 0):.4f}).")
            else:
                logger.info(f"New model F1 ({new_metrics['f1']:.4f}) is BETTER than old F1 ({old_metrics.get('f1', 0):.4f}).")
        else:
            if new_metrics["f1"] < self.metrics_thresholds["f1"]:
                is_better = False
                logger.info("New model failed to meet baseline thresholds.")

        if is_better:
            logger.info("Saving new production model...")
            os.makedirs(os.path.dirname(settings.URL_MODEL_PATH), exist_ok=True)
            
            # Backup old model
            if os.path.exists(settings.URL_MODEL_PATH):
                backup_path = f"{settings.URL_MODEL_PATH}.bak"
                os.replace(settings.URL_MODEL_PATH, backup_path)
                logger.info(f"Backed up old model to {backup_path}")

            joblib.dump(new_model, settings.URL_MODEL_PATH)

            # Update Metadata
            metadata = {}
            if os.path.exists(settings.MODEL_METADATA_PATH):
                with open(settings.MODEL_METADATA_PATH, "r") as f:
                    metadata = json.load(f)
            
            metadata["url_model"] = {
                "version": new_metrics["timestamp"],
                "metrics": new_metrics
            }

            with open(settings.MODEL_METADATA_PATH, "w") as f:
                json.dump(metadata, f, indent=4)
            
            logger.info("Model saved and metadata updated. FastAPI will auto-reload shortly.")
        else:
            logger.info("Discarding new model. Retaining existing production model.")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    pipeline = MLOpsPipeline()
    pipeline.run_pipeline()
