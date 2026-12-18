import os
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib

# Go up 4 directories from backend/app/ml/training/train_model.py to reach root
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__dirname), '..', '..', '..'))
DATASET_PATH = os.path.join(BASE_DIR, 'datasets', 'dummy_urls.csv')
MODEL_SAVE_PATH = os.path.join(os.path.dirname(__dirname), 'saved_models', 'rf_url_model.pkl')

def train():
    print(f"Loading dataset from {DATASET_PATH}...")
    
    if not os.path.exists(DATASET_PATH):
        print("Dataset not found. Please place dummy_urls.csv in the datasets folder.")
        return

    df = pd.read_csv(DATASET_PATH)

    # In a real scenario, we would run URLFeatureExtractor on df['url'] here.
    # For demonstration, we'll extract dummy features manually for the pipeline:
    df['url_length'] = df['url'].apply(len)
    df['count_hyphens'] = df['url'].apply(lambda x: x.count('-'))
    df['has_ip'] = df['url'].apply(lambda x: 1 if re.search(r'\d+\.\d+\.\d+\.\d+', x) else 0)
    
    import re # Make sure it's imported for the lambda above
    
    X = df[['url_length', 'count_hyphens', 'has_ip']]
    y = df['label']

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print("Training Random Forest Classifier...")
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    predictions = model.predict(X_test)
    acc = accuracy_score(y_test, predictions)
    
    print(f"Model trained! Accuracy: {acc * 100:.2f}%")
    
    # Save the model
    os.makedirs(os.path.dirname(MODEL_SAVE_PATH), exist_ok=True)
    joblib.dump(model, MODEL_SAVE_PATH)
    print(f"Model saved to {MODEL_SAVE_PATH}")

if __name__ == "__main__":
    import re
    train()
