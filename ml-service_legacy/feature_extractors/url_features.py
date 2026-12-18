import urllib.parse
import re
import difflib

# Use tldextract with a fixed snapshot to prevent network calls and ensure
# consistent behaviour across Flask reloader restarts.
import tldextract as _tldext
try:
    _TLD = _tldext.TLDExtract(cache_dir=None)
except Exception:
    _TLD = _tldext.TLDExtract()

class URLFeatureExtractor:

    TARGET_BRANDS    = ['paypal', 'apple', 'google', 'microsoft', 'facebook', 'amazon', 'netflix', 'bank']
    SUSPICIOUS_WORDS = ['login', 'secure', 'verify', 'update', 'banking', 'account',
                        'confirm', 'password', 'otp', 'wallet', 'signin', 'webscr']
    IP_PATTERN = re.compile(
        r'^(([01]?\d\d?|2[0-4]\d|25[0-5])\.){3}([01]?\d\d?|2[0-4]\d|25[0-5])$'
    )

    @staticmethod
    def _safe_tld(url):
        try:
            return _TLD(url)
        except Exception:
            return None

    @staticmethod
    def extract_features(url):
        features = {}

        try:
            parsed = urllib.parse.urlparse(url)
            netloc = parsed.hostname or ''          # e.g. 'www.google.com'
            path   = parsed.path   or ''
            query  = parsed.query  or ''

            # Use tldextract for brand-related features only
            ext = URLFeatureExtractor._safe_tld(url)

            features['scheme']    = parsed.scheme
            features['domain']    = ext.domain    if ext else netloc.split('.')[-2] if netloc.count('.') >= 1 else netloc
            features['subdomain'] = ext.subdomain if ext else ''
            features['suffix']    = ext.suffix    if ext else netloc.split('.')[-1] if '.' in netloc else ''
            features['path']      = path
        except Exception:
            return None

        # --- 1. Length & Basic Structure ---
        features['url_length']    = len(url)
        features['domain_length'] = len(features['domain'])
        features['path_length']   = len(path)
        features['query_length']  = len(query)

        # --- 2. Character Counts (all from raw string — always reliable) ---
        features['count_dots']       = url.count('.')
        features['count_hyphens']    = url.count('-')
        features['count_at']         = url.count('@')
        features['count_question']   = url.count('?')
        features['count_and']        = url.count('&')
        features['count_equal']      = url.count('=')
        features['count_underscore'] = url.count('_')
        features['count_percent']    = url.count('%')
        features['count_slashes']    = url.count('/')

        # --- 3. Protocol & Subdomain ---
        features['is_https']       = 1 if parsed.scheme == 'https' else 0
        subdomain_parts            = features['subdomain'].split('.') if features['subdomain'] else []
        features['num_subdomains'] = len([s for s in subdomain_parts if s])

        # --- 4. Suspicious Patterns ---
        features['has_ip']       = 1 if URLFeatureExtractor.IP_PATTERN.match(netloc) else 0
        shorteners               = ['bit.ly', 't.co', 'goo.gl', 'tinyurl.com', 'is.gd', 'ow.ly']
        features['is_shortened'] = 1 if any(s in netloc for s in shorteners) else 0

        # --- 5. Brand Impersonation & Typo-squatting ---
        features['brand_impersonation'] = 0
        min_distance = 1.0
        url_lower = url.lower()
        for brand in URLFeatureExtractor.TARGET_BRANDS:
            if brand in url_lower and brand != features['domain']:
                features['brand_impersonation'] = 1
            if features['domain']:
                ratio = difflib.SequenceMatcher(None, brand, features['domain']).ratio()
                if 0.7 < ratio < 1.0:
                    features['brand_impersonation'] = 1
                min_distance = min(min_distance, 1.0 - ratio)
        features['closest_brand_distance'] = min_distance

        # --- 6. Suspicious Keywords ---
        features['suspicious_words_count'] = sum(
            1 for word in URLFeatureExtractor.SUSPICIOUS_WORDS if word in url_lower
        )

        return features
