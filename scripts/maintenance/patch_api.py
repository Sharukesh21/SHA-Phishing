import os

file_path = 'frontend_legacy/assets/js/aegis_api.js'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_auth = '''        if (!response.ok) {
            // Handle unauthorized (expired token) ?" redirect to login
            if (response.status === 401 && endpoint !== '/auth/login') {'''
            
new_auth = '''        if (!response.ok) {
            // Handle unauthorized (expired token) or 422 (signature failed due to new keys)
            if ((response.status === 401 || response.status === 422) && endpoint !== '/auth/login') {'''

if 'response.status === 401 && endpoint !==' in content:
    content = content.replace(old_auth, new_auth)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("API patched to redirect on 422 signature errors.")
else:
    print("Could not find the exact string to replace. Might already be patched.")
