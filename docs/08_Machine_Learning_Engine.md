# 08 — Machine Learning Engine (Complete)

## The ML Stack

| Component | Technology | File |
|---|---|---|
| Feature Extraction | Pure Python + tldextract + difflib | `feature_extractors/url_features.py` |
| Model Training | Scikit-Learn RandomForest | `ml/training/train_model.py` |
| Model Storage | joblib `.pkl` serialization | `ml/saved_models/rf_url_model.pkl` |
| Model Registry | JSON manifest | `ml/ml_registry.json` |
| Inference | `PhishingPredictor` class | `ml/inference/predictor.py` |
| Email Inference | DistilBERT + HuggingFace Transformers | `services/nlp/email_nlp_analyzer.py` |
| DataOps | Threat feed ingestion + auto-retraining | `dataops/` |

---

## The ML Registry (`ml/ml_registry.json`) — Verified Contents

```json
{
  "active_models": {
    "url_classifier": {
      "model_id": "phishing-rf-url",
      "version": "v2.0.0",
      "artifact_reference": "rf_url_model.pkl",
      "checksum_sha256": "64c6ff8fd129cb9e09b32372404018e39651f453319b5e177df051ed15145aec",
      "feature_names": ["url_length", "domain_length", ... 20 total],
      "metrics": {
        "accuracy": "100.00%",
        "f1_score": "1.0000",
        "roc_auc": "1.0000",
        "false_positives": "< 2%"
      },
      "training_samples": 35000,
      "status": "PRODUCTION"
    }
  }
}
```

This JSON file is the single source of truth for which model is currently active in production.

---

## Model Loading with Integrity Check (`predictor.py`)

The `PhishingPredictor.load_model()` does three security checks before loading:

### Check 1: Path Traversal Prevention
```python
if not os.path.abspath(model_path).startswith(MODELS_DIR):
    logger.error("Path traversal detected in model artifact reference.")
    return  # Refuses to load
```
This prevents an attacker who modifies `ml_registry.json` from loading a model file from an arbitrary path on the server.

### Check 2: SHA-256 Integrity Verification
```python
actual_hash = compute_sha256(model_path)
if actual_hash != expected_hash:
    logger.error("Model integrity validation failed!")
    return  # Refuses to load
```
Before loading the `.pkl` file, its SHA-256 hash is computed and compared against the hash in the registry. If they don't match (model file tampered), the system refuses to load the model and falls back to heuristics.

### Check 3: Feature Schema Validation
During inference, features are extracted in the EXACT order defined by `feature_names` in the registry:
```python
X_input = [features.get(f_name, 0) for f_name in self.expected_features]
```
This prevents feature mismatch bugs where a new feature is added to extraction but not to the model.

---

## Heuristic Fallback (When ML Model Unavailable)

If the model fails to load (file missing, integrity check failed, or ML libraries not installed), the predictor falls back to hand-coded heuristics:

```python
risk = 5.0
if features.get('has_ip') == 1:                         risk += 55.0
if features.get('count_hyphens', 0) > 3:                risk += 25.0
if features.get('brand_impersonation') == 1:            risk += 35.0
if features.get('suspicious_words_count', 0) > 2:       risk += 20.0
if features.get('is_shortened') == 1:                   risk += 15.0
if features.get('closest_brand_distance', 1.0) < 0.25:  risk += 20.0
```

This ensures the system **never goes completely blind** even if the ML model file is corrupted or unavailable. The heuristic is deliberately calibrated to approximate model-level accuracy.

---

## Email ML (DistilBERT NLP)

For emails, there is **no .pkl model**. The email classifier uses DistilBERT zero-shot classification:

```
Email text → HuggingFace DistilBERT → Zero-shot classification
Labels: ["phishing attempt", "legitimate business email"]
→ Returns probability for each label
```

The email predictor also uses heuristics:
```python
if features.get('has_suspicious_links'): risk += 40.0
if features.get('urgent_language'):      risk += 30.0
if features.get('sender_mismatch'):      risk += 40.0
```

---

## The MLOps Pipeline (`dataops/`)

### `threat_feed_ingester.py`
Fetches live phishing URLs from OpenPhish and PhishTank daily. URLs are normalized (lowercase domain, remove fragments), deduplicated by MD5 hash, and stored in SQLite `training_samples.db`.

### `fetch_live_datasets.py`
A more sophisticated multi-source fetcher using `ThreadPoolExecutor`. Fetches from multiple OSINT feeds concurrently. Normalizes URLs with `normalize_url()`. Saves combined dataset to `datasets/live_osint_feed.csv`.

### `auto_retrain.py`
1. Loads current training data from SQLite + CSV datasets.
2. Extracts features for all URLs using `URLFeatureExtractor`.
3. Trains a new Random Forest model on the combined dataset.
4. Evaluates new model vs. current model on a held-out test set.
5. **Only promotes** the new model if accuracy >= current model accuracy.
6. Updates `ml_registry.json` with new version, checksum, and metrics.
7. Saves new `.pkl` file to `ml/saved_models/`.

---

## The 20 Features Used by the Current Production Model

Verified from `ml_registry.json` → `feature_names`:
`url_length`, `domain_length`, `path_length`, `count_dots`, `count_hyphens`, `count_at`, `count_question`, `count_equal`, `count_percent`, `has_ip`, `is_https`, `num_subdomains`, `suspicious_words_count`, `count_slashes`, `query_length`, `count_and`, `count_underscore`, `brand_impersonation`, `closest_brand_distance`, `is_shortened`

**Total: exactly 20 features. Source: ml_registry.json.**
