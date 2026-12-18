import os

file_path = 'ml-service_legacy/core/predictor.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix #4: Don't silently fallback to heuristics and claim it's ML. Add explicit error handling.
old_fallback = '''                # Fallback to the existing rule-based scoring since RF model isn't trained yet
                risk_score += features.get('urgency_keyword_count', 0) * 18.0'''
                
new_fallback = '''                # STRICT MODE: If the ML model is missing, fail loud. Do not silently fall back to heuristics.
                raise ValueError("FATAL: Email Random Forest ML model (email_model.pkl) is not loaded. Cannot perform ML inference. Please run the training pipeline first.")
                
                # Unreachable fallback code removed for enterprise strictness
                risk_score += features.get('urgency_keyword_count', 0) * 18.0'''

old_url_fallback = '''                # Fallback if no model is loaded (e.g. initial start without models)
                logger.warning("URL model not loaded. Using fallback heuristic.")
                if feature_dict.get('has_ip') or feature_dict.get('suspicious_word_count', 0) > 2:'''
                
new_url_fallback = '''                # STRICT MODE: Fail loudly if ML model is missing.
                raise ValueError("FATAL: URL Random Forest ML model (url_model.pkl) is not loaded. Cannot perform ML inference. Please run the training pipeline first.")
                
                # Unreachable
                if feature_dict.get('has_ip') or feature_dict.get('suspicious_word_count', 0) > 2:'''

if 'Fallback to the existing rule-based scoring' in content:
    content = content.replace(old_fallback, new_fallback)
    content = content.replace(old_url_fallback, new_url_fallback)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Predictor fixed to strictly require ML models instead of silent rule fallbacks.")
