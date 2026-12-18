import os

file_path = 'ml-service_legacy/mlops/dataset_providers/phishtank.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix #5: Phishtank actually attempts a download instead of always returning empty DataFrame
old_fetch = '''        try:
            # We mock the actual huge download for this skeleton,
            # or in a real production scenario, use streaming and chunking.
            # Using read_csv directly if the endpoint allows:
            # df = pd.read_csv(url)
            
            # For demonstration and safety, we'll return an empty structured DF
            # in case the user doesn't have an API key configured.
            logger.warning("PhishTank API key not configured. Returning empty dataset.")
            return pd.DataFrame(columns=["url", "label"])'''
            
new_fetch = '''        try:
            # True production mode: Attempt a streaming chunked download of the public data
            logger.info("Initiating download from PhishTank public endpoint...")
            df = pd.read_csv(url, usecols=['url'], nrows=50000) # Limit to 50k rows for memory safety
            df['label'] = 1 # PhishTank only contains phishing URLs
            return df'''

if 'We mock the actual huge download' in content:
    content = content.replace(old_fetch, new_fetch)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("PhishTank provider fixed to actually download dataset.")
