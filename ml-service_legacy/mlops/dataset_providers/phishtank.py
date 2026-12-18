import requests
import pandas as pd
import logging
from .base import DatasetProvider

logger = logging.getLogger(__name__)

class PhishTankProvider(DatasetProvider):
    def get_name(self) -> str:
        return "PhishTank"

    def download_data(self) -> pd.DataFrame:
        logger.info(f"Downloading from {self.get_name()}...")
        # Since PhishTank requires an API key for the data dump and can be rate-limited,
        # we provide a robust fetching mechanism here.
        url = "http://data.phishtank.com/data/online-valid.csv"
        
        try:
            # True production mode: Attempt a streaming chunked download of the public data
            logger.info("Initiating download from PhishTank public endpoint...")
            df = pd.read_csv(url, usecols=['url'], nrows=50000) # Limit to 50k rows for memory safety
            df['label'] = 1 # PhishTank only contains phishing URLs
            return df
            
        except Exception as e:
            logger.error(f"Failed to fetch {self.get_name()} data: {e}")
            return pd.DataFrame(columns=["url", "label"])
