import pandas as pd
import logging
from .base import DatasetProvider

logger = logging.getLogger(__name__)

class BenignProvider(DatasetProvider):
    def get_name(self) -> str:
        return "Benign-Top-Sites"

    def download_data(self) -> pd.DataFrame:
        logger.info(f"Generating benign sample dataset...")
        
        # In a real enterprise app this would download the Tranco Top 1M list.
        # For this demonstration, we'll use a fast static list of popular benign domains 
        # and augment them to provide enough variance for the classifier to learn safe patterns.
        
        safe_domains = [
            "google.com", "youtube.com", "facebook.com", "twitter.com", "instagram.com",
            "linkedin.com", "apple.com", "microsoft.com", "wikipedia.org", "wordpress.org",
            "github.com", "stackoverflow.com", "amazon.com", "netflix.com", "reddit.com",
            "bing.com", "yahoo.com", "zoom.us", "cloudflare.com", "mozilla.org"
        ]
        
        urls = []
        for d in safe_domains:
            urls.extend([
                f"https://{d}/",
                f"http://{d}/",
                f"https://www.{d}/login",
                f"https://{d}/about-us",
                f"https://{d}/contact",
                f"https://{d}/app/dashboard",
                f"https://api.{d}/v1/health",
                f"https://support.{d}/help",
                f"http://blog.{d}/2026/news",
                f"https://{d}/search?q=test"
            ])
            
        # Also let's just multiply them to balance out the 50,000 phishing ones so the model doesn't overfit
        # If we have 50,000 phishing, we need roughly 50,000 benign
        multiplier = 50000 // len(urls) + 1
        urls = (urls * multiplier)[:50000]
            
        df = pd.DataFrame({"url": urls, "label": 0})
        return df
