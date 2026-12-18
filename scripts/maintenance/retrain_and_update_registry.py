"""
Retrain script that:
  1. Trains on the same 15-feature schema used by scanner_service.py
  2. Saves the .pkl to backend_legacy/app/ml/saved_models/rf_url_model.pkl
  3. Computes the SHA-256 of the new .pkl
  4. Updates ml_registry.json with the new checksum

Run from project root:
    .\backend_legacy\venv\Scripts\python.exe scripts\maintenance\retrain_and_update_registry.py
"""

import os, sys, csv, re, json, time, hashlib
import urllib.parse

print("Loading ML libraries...")
try:
    import numpy as np
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
    import joblib
    print("  [OK] ML libraries loaded\n")
except ImportError as e:
    print(f"  [ERROR] Missing ML library: {e}")
    sys.exit(1)

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATASET_PATH  = os.path.join(BASE_DIR, 'datasets', 'url_dataset.csv')
MODEL_DIR     = os.path.join(BASE_DIR, 'backend_legacy', 'app', 'ml', 'saved_models')
MODEL_PATH    = os.path.join(MODEL_DIR, 'rf_url_model.pkl')
REGISTRY_PATH = os.path.join(BASE_DIR, 'backend_legacy', 'app', 'ml', 'ml_registry.json')

# ── Feature Extraction (must match scanner_service.py exactly) ─────────────────
SUSPICIOUS_WORDS = ['login', 'secure', 'verify', 'update', 'banking', 'account',
                    'confirm', 'password', 'paypal', 'ebay', 'amazon', 'apple',
                    'microsoft', 'google', 'facebook', 'netflix', 'otp', 'wallet']

SHORTENER_DOMAINS = {'bit.ly', 'tinyurl.com', 'goo.gl', 't.co', 'ow.ly', 'short.io',
                     'rebrand.ly', 'buff.ly', 'adf.ly', 'is.gd', 'snipurl.com', 'su.pr'}

BRAND_DOMAINS = ['paypal', 'microsoft', 'apple', 'google', 'amazon', 'facebook',
                 'netflix', 'chase', 'bankofamerica', 'wellsfargo', 'instagram', 'twitter']

IP_PATTERN = re.compile(
    r"(([01]?\d\d?|2[0-4]\d|25[0-5])\.([01]?\d\d?|2[0-4]\d|25[0-5])\."
    r"([01]?\d\d?|2[0-4]\d|25[0-5])\.([01]?\d\d?|2[0-4]\d|25[0-5]))"
)

def levenshtein(s1, s2):
    """Simple Levenshtein distance."""
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1,
                            prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]

def extract_features(url):
    """
    Extract 20 features — must match the feature_names in ml_registry.json
    and what scanner_service.py sends to predict_url().
    """
    try:
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower()
        path   = parsed.path.lower()
        url_l  = url.lower()
        query  = parsed.query.lower()

        domain_clean = netloc.replace('www.', '')
        domain_parts = domain_clean.split('.')
        domain_name  = domain_parts[0] if domain_parts else ''
        num_subdomains = max(0, len(domain_parts) - 2)

        # Brand impersonation — check edit distance
        min_dist = 1.0
        is_brand_impersonation = 0
        for brand in BRAND_DOMAINS:
            if brand in domain_clean:
                # Exact brand match is fine; check if the real brand TLD is wrong
                if domain_clean.split('.')[0] == brand:
                    min_dist = 0.0  # It IS the brand
                    break
            else:
                ratio = levenshtein(domain_name, brand) / max(len(brand), 1)
                if ratio < min_dist:
                    min_dist = ratio
                if ratio < 0.3:
                    is_brand_impersonation = 1

        is_shortened = 1 if netloc in SHORTENER_DOMAINS else 0

        return [
            len(url),                                          # url_length
            len(netloc),                                       # domain_length
            len(path),                                         # path_length
            url.count('.'),                                    # count_dots
            url.count('-'),                                    # count_hyphens
            url.count('@'),                                    # count_at
            url.count('?'),                                    # count_question
            url.count('='),                                    # count_equal
            url.count('%'),                                    # count_percent
            1 if IP_PATTERN.search(netloc) else 0,            # has_ip
            1 if parsed.scheme == 'https' else 0,             # is_https
            num_subdomains,                                    # num_subdomains
            sum(1 for w in SUSPICIOUS_WORDS if w in url_l),   # suspicious_words_count
            url.count('/'),                                    # count_slashes
            len(query),                                        # query_length
            url.count('&'),                                    # count_and
            url.count('_'),                                    # count_underscore
            is_brand_impersonation,                            # brand_impersonation
            round(min_dist, 4),                                # closest_brand_distance
            is_shortened,                                      # is_shortened
        ]
    except Exception:
        return [0] * 20

FEATURE_NAMES = [
    'url_length', 'domain_length', 'path_length', 'count_dots',
    'count_hyphens', 'count_at', 'count_question', 'count_equal',
    'count_percent', 'has_ip', 'is_https', 'num_subdomains',
    'suspicious_words_count', 'count_slashes', 'query_length',
    'count_and', 'count_underscore', 'brand_impersonation',
    'closest_brand_distance', 'is_shortened'
]

# ── Load Dataset ───────────────────────────────────────────────────────────────
print(f"Loading dataset: {DATASET_PATH}")
if not os.path.exists(DATASET_PATH):
    print("[ERROR] Dataset not found. Cannot retrain.")
    sys.exit(1)

urls, labels = [], []

with open(DATASET_PATH, encoding='utf-8', errors='ignore') as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames or []
    print(f"  Columns detected: {fieldnames}")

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
        if lbl in ('phishing', 'bad', 'malicious', 'malware', '1'):
            labels.append(1)
        elif lbl in ('legitimate', 'good', 'benign', 'safe', '0'):
            labels.append(0)
        else:
            continue
        urls.append(url)

print(f"  Total rows: {len(urls):,}  |  Phishing: {sum(labels):,}  |  Legitimate: {labels.count(0):,}\n")

if len(urls) == 0:
    print("[ERROR] No valid rows in dataset.")
    sys.exit(1)

# ── Feature Extraction ─────────────────────────────────────────────────────────
print("Extracting features (this may take 1-2 minutes for large datasets)...")
start = time.time()
X = np.array([extract_features(u) for u in urls], dtype=np.float32)
y = np.array(labels, dtype=np.int32)
print(f"  Done in {time.time()-start:.1f}s  |  Feature matrix: {X.shape}\n")

# ── Train ──────────────────────────────────────────────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
print(f"Train: {len(X_train):,}  |  Test: {len(X_test):,}\n")
print("Training Random Forest (100 trees, all CPU cores)...")
start = time.time()

model = RandomForestClassifier(
    n_estimators=100,
    max_depth=20,
    min_samples_split=5,
    n_jobs=-1,
    random_state=42,
    verbose=1,
)
model.fit(X_train, y_train)
print(f"\n  Training done in {time.time()-start:.1f}s\n")

# ── Evaluate ───────────────────────────────────────────────────────────────────
y_pred = model.predict(X_test)
acc    = accuracy_score(y_test, y_pred)
print(f"=== EVALUATION ===\nAccuracy: {acc*100:.2f}%\n")
print(classification_report(y_test, y_pred, target_names=['Legitimate', 'Phishing']))
print("Confusion Matrix:\n", confusion_matrix(y_test, y_pred))

# ── Save model ─────────────────────────────────────────────────────────────────
os.makedirs(MODEL_DIR, exist_ok=True)
joblib.dump(model, MODEL_PATH)
print(f"\n[OK] Model saved → {MODEL_PATH}")

# ── Compute SHA-256 ────────────────────────────────────────────────────────────
sha256 = hashlib.sha256()
with open(MODEL_PATH, 'rb') as f:
    for chunk in iter(lambda: f.read(4096), b''):
        sha256.update(chunk)
new_hash = sha256.hexdigest()
print(f"[OK] SHA-256: {new_hash}")

# ── Update ml_registry.json ────────────────────────────────────────────────────
from datetime import datetime, timezone

with open(REGISTRY_PATH, 'r') as f:
    registry = json.load(f)

url_meta = registry['active_models']['url_classifier']
old_hash = url_meta.get('checksum_sha256', 'NONE')
url_meta['checksum_sha256'] = new_hash
url_meta['feature_names']   = FEATURE_NAMES
url_meta['created_at']      = datetime.now(timezone.utc).isoformat()
url_meta['training_samples'] = len(X_train)

with open(REGISTRY_PATH, 'w') as f:
    json.dump(registry, f, indent=4)

print(f"[OK] Registry updated")
print(f"     Old hash: {old_hash}")
print(f"     New hash: {new_hash}")
print("\n=== RETRAIN COMPLETE ===")
