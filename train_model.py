"""
Aegis Phishing Detection - ML Training Pipeline
Uses url_dataset.csv (450k URLs) to train a Random Forest classifier.
Run from backend/ directory: python train_model.py
"""

import os
import sys
import csv
import re
import time
import urllib.parse

print("Loading ML libraries...")
try:
    import pandas as pd
    import numpy as np
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
    import joblib
    print("  [OK] ML libraries loaded\n")
except ImportError as e:
    print(f"  [ERROR] Missing ML library: {e}")
    print("  Run: pip install scikit-learn pandas numpy joblib")
    sys.exit(1)

# ── Paths ─────────────────────────────────────────────────────────────────────
# train_model.py lives at the project root: phishing/
BASE_DIR     = os.path.abspath(os.path.dirname(__file__))
DATASET_PATH = os.path.join(BASE_DIR, 'datasets', 'url_dataset.csv')
MODEL_DIR    = os.path.join(BASE_DIR, 'backend', 'app', 'ml', 'saved_models')
MODEL_PATH   = os.path.join(MODEL_DIR, 'rf_url_model.pkl')

# ── Feature Extraction ────────────────────────────────────────────────────────
SUSPICIOUS_WORDS = ['login', 'secure', 'verify', 'update', 'banking', 'account',
                    'confirm', 'password', 'paypal', 'ebay', 'amazon', 'apple',
                    'microsoft', 'google', 'facebook', 'netflix', 'otp', 'wallet']

IP_PATTERN = re.compile(
    r'(([01]?\d\d?|2[0-4]\d|25[0-5])\.([01]?\d\d?|2[0-4]\d|25[0-5])\.'
    r'([01]?\d\d?|2[0-4]\d|25[0-5])\.([01]?\d\d?|2[0-4]\d|25[0-5]))'
)

def extract_features(url):
    try:
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower()
        path   = parsed.path.lower()
        url_l  = url.lower()
        
        # Count subdomains
        domain_parts = netloc.replace('www.', '').split('.')
        num_subdomains = max(0, len(domain_parts) - 2)
        
        return [
            len(url),                                         # url_length
            len(netloc),                                      # domain_length
            len(path),                                        # path_length
            url.count('.'),                                   # count_dots
            url.count('-'),                                   # count_hyphens
            url.count('@'),                                   # count_at
            url.count('?'),                                   # count_question
            url.count('='),                                   # count_equal
            url.count('%'),                                   # count_percent
            1 if IP_PATTERN.search(netloc) else 0,           # has_ip
            1 if parsed.scheme == 'https' else 0,            # is_https
            num_subdomains,                                   # num_subdomains
            sum(1 for w in SUSPICIOUS_WORDS if w in url_l),  # suspicious_word_count
            url.count('/'),                                   # count_slashes
            len(parsed.query),                               # query_length
        ]
    except Exception:
        return [0] * 15

FEATURE_NAMES = [
    'url_length', 'domain_length', 'path_length', 'count_dots',
    'count_hyphens', 'count_at', 'count_question', 'count_equal',
    'count_percent', 'has_ip', 'is_https', 'num_subdomains',
    'suspicious_word_count', 'count_slashes', 'query_length'
]

# ── Load Dataset ──────────────────────────────────────────────────────────────
print(f"Loading dataset: {DATASET_PATH}")
if not os.path.exists(DATASET_PATH):
    print("[ERROR] Dataset not found!")
    sys.exit(1)

urls, labels = [], []

with open(DATASET_PATH, encoding='utf-8', errors='ignore') as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    print(f"  Columns detected: {fieldnames}")
    
    # Auto-detect label column and values
    label_col = None
    for col in ['type', 'label', 'status', 'class', 'result']:
        if col in fieldnames:
            label_col = col
            break
    
    if not label_col:
        print(f"[ERROR] Could not find label column. Columns: {fieldnames}")
        sys.exit(1)
    
    print(f"  Using label column: '{label_col}'")
    
    for row in reader:
        url = row.get('url', '').strip()
        lbl = row.get(label_col, '').strip().lower()
        if not url or not lbl:
            continue
        # Map labels to binary: 0=safe, 1=phishing/malware
        # NOTE: 'defacement' is EXCLUDED — these are hacked HTTPS legitimate
        # sites and would teach the model wrong patterns about HTTPS.
        if lbl in ('phishing', 'bad', 'malicious', 'malware', '1'):
            labels.append(1)
        elif lbl in ('legitimate', 'good', 'benign', 'safe', '0'):
            labels.append(0)
        else:
            continue  # Skip 'defacement' and any unknown labels
        urls.append(url)

print(f"  Total rows loaded: {len(urls):,}")
print(f"  Phishing (1): {sum(labels):,}")
print(f"  Legitimate (0): {labels.count(0):,}\n")

if len(urls) == 0:
    print("[ERROR] No valid data found in dataset.")
    sys.exit(1)

# ── Feature Extraction ────────────────────────────────────────────────────────
print("Extracting features from URLs (this may take a minute)...")
start = time.time()

X = np.array([extract_features(u) for u in urls], dtype=np.float32)
y = np.array(labels, dtype=np.int32)

elapsed = time.time() - start
print(f"  Done in {elapsed:.1f}s — Feature matrix: {X.shape}\n")

# ── Train/Test Split ──────────────────────────────────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
print(f"Training set: {len(X_train):,} samples")
print(f"Test set:     {len(X_test):,} samples\n")

# ── Train Model ───────────────────────────────────────────────────────────────
print("Training Random Forest Classifier (100 trees, parallel)...")
start = time.time()

model = RandomForestClassifier(
    n_estimators=100,
    max_depth=20,
    min_samples_split=5,
    n_jobs=-1,       # Use all CPU cores
    random_state=42,
    verbose=1
)
model.fit(X_train, y_train)

elapsed = time.time() - start
print(f"\n  Training complete in {elapsed:.1f}s\n")

# ── Evaluate ──────────────────────────────────────────────────────────────────
print("=== MODEL EVALUATION ===")
y_pred = model.predict(X_test)
acc = accuracy_score(y_test, y_pred)
print(f"Accuracy:  {acc * 100:.2f}%\n")
print("Classification Report:")
print(classification_report(y_test, y_pred, target_names=['Legitimate', 'Phishing']))
print("Confusion Matrix (rows=actual, cols=predicted):")
print(confusion_matrix(y_test, y_pred))

# ── Feature Importance ────────────────────────────────────────────────────────
print("\n=== TOP FEATURE IMPORTANCES ===")
importances = model.feature_importances_
indices = np.argsort(importances)[::-1]
for i in range(min(10, len(FEATURE_NAMES))):
    print(f"  {FEATURE_NAMES[indices[i]]}: {importances[indices[i]]:.4f}")

# ── Save Model ────────────────────────────────────────────────────────────────
os.makedirs(MODEL_DIR, exist_ok=True)
joblib.dump(model, MODEL_PATH)
print(f"\n  [OK] Model saved: {MODEL_PATH}")
print("\n=== TRAINING COMPLETE ===")
