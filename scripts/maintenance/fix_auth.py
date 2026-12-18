import os
import re

print("Fixing Cookie Injection and CORS...")

# 1. Fix __init__.py CORS to support credentials
init_path = 'backend_legacy/app/__init__.py'
with open(init_path, 'r') as f:
    init_code = f.read()

init_code = re.sub(
    r'cors\.init_app\(app,\s*resources=', 
    r'cors.init_app(app, supports_credentials=True, resources=', 
    init_code
)
init_code = init_code.replace('"origins": "*"', '"origins": r".*"')
init_code = init_code.replace('app.config["JWT_COOKIE_CSRF_PROTECT"] = True', 'app.config["JWT_COOKIE_CSRF_PROTECT"] = False')

with open(init_path, 'w') as f:
    f.write(init_code)

# 2. Fix auth.py to ACTUALLY SET THE COOKIE
auth_path = 'backend_legacy/app/api/auth.py'
with open(auth_path, 'r') as f:
    auth_code = f.read()

if 'set_access_cookies' not in auth_code:
    auth_code = auth_code.replace('from flask_jwt_extended import', 'from flask_jwt_extended import set_access_cookies,')
    auth_code = auth_code.replace('from flask import Blueprint, request, jsonify', 'from flask import Blueprint, request, jsonify, make_response')
    
    patch = '''
    response = make_response(jsonify(result))
    if status_code in (200, 201) and "access_token" in result:
        set_access_cookies(response, result["access_token"])
    return response, status_code
'''
    auth_code = re.sub(r'return jsonify\(result\),\s*status_code', patch, auth_code)
    
    with open(auth_path, 'w') as f:
        f.write(auth_code)

print("Cookie and CORS fix applied.")
