import os
import time
import datetime
import logging
import pandas as pd
import requests
import io
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'datasets'))
OUTPUT_FILE = os.path.join(DATA_DIR, 'live_osint_feed.csv')

# Standard headers to prevent basic blocks
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) SHA-Phishing-Intelligence/2.0'
}

def normalize_url(url):
    """Normalize URL: lowercase domain, remove fragments, ensure scheme."""
    try:
        url = str(url).strip()
        if not url: return None
        if not url.startswith('http'):
            url = 'http://' + url
            
        parsed = urlparse(url)
        if not parsed.netloc: return None
        
        # Punycode normalization implicitly handled by newer Python for basic IDNA
        netloc = parsed.netloc.lower()
        scheme = parsed.scheme.lower()
        
        normalized = f"{scheme}://{netloc}{parsed.path}"
        if parsed.query:
            normalized += f"?{parsed.query}"
        return normalized
    except Exception:
        return None

def fetch_openphish():
    logger.info("Fetching OpenPhish (Live Phishing)...")
    try:
        resp = requests.get('https://openphish.com/feed.txt', headers=HEADERS, timeout=30)
        resp.raise_for_status()
        lines = [line.strip() for line in resp.text.split('\n') if line.strip()]
        df = pd.DataFrame(lines, columns=['url'])
        df['type'] = 'phishing'
        logger.info(f" ✓ OpenPhish: {len(df):,} URLs")
        return df
    except Exception as e:
        logger.error(f" ✗ OpenPhish Failed: {e}")
        return pd.DataFrame(columns=['url', 'type'])

def fetch_urlhaus():
    logger.info("Fetching URLhaus (Malware/Phishing Payloads)...")
    try:
        # urlhaus active urls csv
        url = 'https://urlhaus.abuse.ch/downloads/csv_online/'
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        
        # The CSV has 9 lines of comments starting with #
        lines = [line for line in resp.text.split('\n') if line.strip() and not line.startswith('#')]
        df = pd.read_csv(io.StringIO('\n'.join(lines)), quotechar='"', header=None, on_bad_lines='skip')
        
        # Column 3 (index 2) is the URL
        df_urls = pd.DataFrame(df[2].values, columns=['url'])
        df_urls['type'] = 'phishing'
        logger.info(f" ✓ URLhaus: {len(df_urls):,} URLs")
        return df_urls
    except Exception as e:
        logger.error(f" ✗ URLhaus Failed: {e}")
        return pd.DataFrame(columns=['url', 'type'])

def fetch_phishtank():
    logger.info("Fetching PhishTank (Community Verified Phishing)...")
    try:
        # PhishTank dataset available as csv
        url = 'http://data.phishtank.com/data/online-valid.csv'
        resp = requests.get(url, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        df_urls = pd.DataFrame(df['url'].values, columns=['url'])
        df_urls['type'] = 'phishing'
        logger.info(f" ✓ PhishTank: {len(df_urls):,} URLs")
        return df_urls
    except Exception as e:
        logger.error(f" ✗ PhishTank Failed (API rate limit/block?): {e}")
        # Return empty rather than failing the whole pipeline
        return pd.DataFrame(columns=['url', 'type'])

def fetch_tranco():
    logger.info("Fetching Tranco Top 1 Million (Benign Domains)...")
    try:
        # Load directly from the zip stream
        df = pd.read_csv('https://tranco-list.eu/top-1m.csv.zip', compression='zip', header=None, names=['rank', 'domain'])
        
        # We sample 250,000 domains to avoid overwhelming the dataset
        sample_size = min(250000, len(df))
        df = df.sample(n=sample_size, random_state=42)
        
        # Convert domains to http and https URLs
        # (Half http, half https to represent reality)
        df_urls = pd.DataFrame()
        df_urls['url'] = 'https://' + df['domain']
        df_urls['type'] = 'legitimate'
        logger.info(f" ✓ Tranco: {len(df_urls):,} safe URLs sampled")
        return df_urls
    except Exception as e:
        logger.error(f" ✗ Tranco Failed: {e}")
        return pd.DataFrame(columns=['url', 'type'])

def fetch_all():
    print("=" * 50)
    print(" SHA OSINT Pipeline: Live Data Ingestion")
    print("=" * 50)
    
    start_time = time.time()
    
    # Execute network requests in parallel
    datasets = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        future_to_name = {
            executor.submit(fetch_openphish): 'openphish',
            executor.submit(fetch_urlhaus): 'urlhaus',
            executor.submit(fetch_phishtank): 'phishtank',
            executor.submit(fetch_tranco): 'tranco'
        }
        for future in as_completed(future_to_name):
            df = future.result()
            if not df.empty:
                datasets.append(df)
                
    if not datasets:
        logger.error("\nFailed to download any datasets. Aborting.")
        return False
        
    print("\nMerging and Normalizing...")
    merged_df = pd.concat(datasets, ignore_index=True)
    initial_count = len(merged_df)
    
    # Normalization
    merged_df['url'] = merged_df['url'].apply(normalize_url)
    
    # Validation: drop malformed
    merged_df.dropna(subset=['url'], inplace=True)
    
    # Deduplication
    merged_df.drop_duplicates(subset=['url'], keep='first', inplace=True)
    final_count = len(merged_df)
    
    removed = initial_count - final_count
    print(f"Removed {removed:,} duplicates or malformed URLs")
    
    print("\nFinal Dataset")
    print("-" * 15)
    counts = merged_df['type'].value_counts()
    for t, c in counts.items():
        print(f"{t.capitalize():<12}: {c:,}")
    print("-" * 15)
    print(f"Total       : {final_count:,}")
    
    # Save
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # Add timestamp/version info (not strictly required for the CSV but good to have)
    merged_df.to_csv(OUTPUT_FILE, index=False)
    
    print(f"\nSaved to: {OUTPUT_FILE}")
    print(f"Completed in {time.time() - start_time:.1f}s")
    print("=" * 50)
    return True

if __name__ == "__main__":
    fetch_all()
