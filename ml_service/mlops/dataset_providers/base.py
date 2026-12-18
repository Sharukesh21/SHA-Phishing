from abc import ABC, abstractmethod
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class DatasetProvider(ABC):
    """
    Abstract base class for all phishing dataset providers.
    """
    @abstractmethod
    def get_name(self) -> str:
        pass

    @abstractmethod
    def download_data(self) -> pd.DataFrame:
        """
        Downloads data and returns a pandas DataFrame with at least two columns:
        - url: str
        - label: int (1 for phishing, 0 for legitimate)
        """
        pass

    def validate_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Validates integrity and removes duplicates/malformed entries.
        """
        if df is None or df.empty:
            logger.warning(f"{self.get_name()}: Empty dataset.")
            return pd.DataFrame(columns=["url", "label"])

        # Ensure correct columns
        if "url" not in df.columns or "label" not in df.columns:
            logger.error(f"{self.get_name()}: Missing required columns.")
            return pd.DataFrame(columns=["url", "label"])

        # Drop NaNs
        df = df.dropna(subset=["url", "label"])
        
        # Convert to string and int
        df["url"] = df["url"].astype(str).str.strip()
        df["label"] = pd.to_numeric(df["label"], errors='coerce')
        df = df.dropna(subset=["label"])
        df["label"] = df["label"].astype(int)

        # Basic length validation
        df = df[df["url"].str.len() > 5]

        # Deduplicate
        initial_count = len(df)
        df = df.drop_duplicates(subset=["url"], keep="last")
        final_count = len(df)

        logger.info(f"{self.get_name()}: Validated {final_count} records (dropped {initial_count - final_count} duplicates/malformed).")
        return df
