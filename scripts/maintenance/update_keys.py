import os
import re

env_file = 'backend_legacy/.env'
if os.path.exists(env_file):
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()

    vt_key = 'f30fd0499ddda0b87242f7988a7ba1a97db280d7fea4f0dda0eb14ab11714540'
    gsb_key = 'AIzaSyCmje1jRrPWnppD3hplvJWZ0k1GNdxNBC0'

    content = re.sub(r'VT_API_KEY=.*', f'VT_API_KEY={vt_key}', content)
    content = re.sub(r'GSB_API_KEY=.*', f'GSB_API_KEY={gsb_key}', content)

    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("API Keys injected into .env file successfully.")
else:
    print(".env file not found.")
