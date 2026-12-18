import requests
import pandas as pd
import logging
from .base import DatasetProvider

logger = logging.getLogger(__name__)

class OpenPhishProvider(DatasetProvider):
    def get_name(self) -> str:
        return "OpenPhish"

    def download_data(self) -> pd.DataFrame:
        logger.info(f"Downloading from {self.get_name()}...")
        url = "https://openphish.com/feed.txt"
        
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            urls = response.text.strip().split('\n')
            df = pd.DataFrame({
                "url": urls,
                "label": [1] * len(urls)  # OpenPhish feed contains only phishing URLs
            })
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to fetch {self.get_name()} data: {e}")
            return pd.DataFrame(columns=["url", "label"])
