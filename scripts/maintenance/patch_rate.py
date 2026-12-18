import os

file_path = 'backend_legacy/app/api/scanner.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace hardcoded limits with references to config
old_limit = '''def get_scan_limit():
    \"\"\"Dynamic rate limit based on user tier and role.\"\"\"
    user_id = get_jwt_identity()
    if not user_id:
        return "10 per day"  # Unauthenticated or extension fallback limit
        
    user = db.session.get(User, user_id)
    if not user:
        return "10 per day"'''
        
new_limit = '''def get_scan_limit():
    \"\"\"Dynamic rate limit based on user tier and role.\"\"\"
    from flask import current_app
    default_limit = current_app.config.get('RATE_LIMIT_DEFAULT', '10 per day')
    
    user_id = get_jwt_identity()
    if not user_id:
        return default_limit  # Unauthenticated or extension fallback limit
        
    user = db.session.get(User, user_id)
    if not user:
        return default_limit'''
        
old_bottom = '''    # Default free plan: 10 per day
    return "10 per day"'''
    
new_bottom = '''    # Default free plan
    return default_limit'''
    
if 'RATE_LIMIT_DEFAULT' not in content:
    content = content.replace(old_limit, new_limit)
    content = content.replace(old_bottom, new_bottom)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Scanner hardcoded rate limits moved to config variables.")
