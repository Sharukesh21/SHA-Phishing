import os
import re

env_file = 'backend_legacy/.env'
if os.path.exists(env_file):
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()

    rzp_id = 'rzp_test_TlMknTDD5xtdgV'
    rzp_secret = 'bXBV895eGrP9dMWmegatn5GE'

    # Update or append Razorpay ID
    if 'RAZORPAY_KEY_ID=' in content:
        content = re.sub(r'RAZORPAY_KEY_ID=.*', f'RAZORPAY_KEY_ID={rzp_id}', content)
    else:
        content += f'\nRAZORPAY_KEY_ID={rzp_id}'
        
    # Update or append Razorpay Secret
    if 'RAZORPAY_KEY_SECRET=' in content:
        content = re.sub(r'RAZORPAY_KEY_SECRET=.*', f'RAZORPAY_KEY_SECRET={rzp_secret}', content)
    else:
        content += f'\nRAZORPAY_KEY_SECRET={rzp_secret}'

    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Razorpay keys injected into .env file successfully.")
else:
    print(".env file not found.")
