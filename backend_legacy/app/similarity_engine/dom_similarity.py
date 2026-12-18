import requests
from bs4 import BeautifulSoup
import difflib

class SimilarityEngine:
    # Known fingerprints of targeted brands (simplified)
    TARGET_TEMPLATES = {
        "paypal": {
            "title": ["log in to your paypal account", "paypal: summary", "paypal login"],
            "inputs": ["login_email", "login_password", "email", "password"],
            "keywords": ["paypal", "security code", "one-time pin", "wallet"]
        },
        "microsoft": {
            "title": ["sign in to your microsoft account", "microsoft login", "sign in to your account"],
            "inputs": ["loginfmt", "passwd", "credentials", "login_hint"],
            "keywords": ["microsoft", "office 365", "outlook", "azure", "work or school account"]
        },
        "google": {
            "title": ["sign in - google accounts", "google login", "sign in with google", "google account"],
            "inputs": ["identifier", "email", "password", "pass", "totp"],
            "keywords": ["google", "gmail", "workspace", "next", "forgot email"]
        },
        "apple": {
            "title": ["sign in to apple id", "apple id", "icloud login", "sign in with apple"],
            "inputs": ["accountname", "password", "appleid", "applename"],
            "keywords": ["apple id", "icloud", "two-factor", "trusted device", "apple"]
        },
        "amazon": {
            "title": ["amazon sign-in", "amazon.com sign in", "your amazon account"],
            "inputs": ["email", "password", "ap_email", "ap_password"],
            "keywords": ["amazon", "prime", "keep me signed in", "otp", "deliver to"]
        },
        "netflix": {
            "title": ["netflix", "netflix login", "sign in to netflix"],
            "inputs": ["userloginid", "password", "email"],
            "keywords": ["netflix", "sign in", "watch anywhere", "membership", "stream"]
        },
        "facebook": {
            "title": ["log into facebook", "facebook - log in or sign up", "facebook login"],
            "inputs": ["email", "pass", "login_source"],
            "keywords": ["facebook", "meta", "forgot password", "create new account"]
        },
        "banking": {
            "title": ["online banking", "sign on", "log in to your account", "account access"],
            "inputs": ["username", "password", "account_number", "ssn", "user_id"],
            "keywords": ["routing number", "account number", "online banking", "security verification", "wire transfer"]
        }
    }

    @staticmethod
    def analyze_dom(url):
        """
        Fetches the URL and compares its DOM structure against known brand templates
        to detect visual/structural similarity (phishing clones).
        """
        try:
            from app.utils.secure_http import safe_get, UnsafeURLError, SSRFBlockedError

            try:
                response = safe_get(url)
            except (UnsafeURLError, SSRFBlockedError) as e:
                return {"status": "skipped", "reason": str(e)}

            if response is None:
                return {"status": "skipped", "reason": "URL blocked or request failed"}

            if response.status_code != 200:
                return {"status": "skipped", "reason": f"HTTP {response.status_code}"}

            # Treat response body as hostile text — parse as data, never execute
            html_text = response.content.decode("utf-8", errors="replace")
            soup = BeautifulSoup(html_text, 'html.parser')

            # Extract basic DOM features
            page_title = soup.title.string.lower().strip() if soup.title and soup.title.string else ""
            input_names = [inp.get('name', '').lower() for inp in soup.find_all('input') if inp.get('name')]
            page_text = soup.get_text().lower()

            # Check for similarities
            max_similarity_score = 0
            impersonated_brand = None

            for brand, template in SimilarityEngine.TARGET_TEMPLATES.items():
                score = 0

                # 1. Title Similarity (difflib)
                for t_title in template["title"]:
                    if page_title and difflib.SequenceMatcher(None, t_title, page_title).ratio() > 0.8:
                        score += 40
                        break

                # 2. Input Fields Similarity
                matched_inputs = sum(1 for inp in template["inputs"] if inp in input_names)
                if matched_inputs > 0:
                    score += (matched_inputs / len(template["inputs"])) * 30

                # 3. Keyword Presence
                matched_keywords = sum(1 for kw in template["keywords"] if kw in page_text)
                if matched_keywords > 0:
                    score += (matched_keywords / len(template["keywords"])) * 30

                if score > max_similarity_score:
                    max_similarity_score = score
                    impersonated_brand = brand

            return {
                "status": "success",
                "similarity_score": max_similarity_score, # 0 to 100
                "suspected_brand": impersonated_brand if max_similarity_score > 50 else None
            }

        except Exception as e:
            return {"status": "error", "message": str(e)}

similarity_engine = SimilarityEngine()

