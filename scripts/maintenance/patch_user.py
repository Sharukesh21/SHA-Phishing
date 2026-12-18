import os
import re

file_path = 'backend_legacy/app/models/user.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Make sure we don't patch twice
if "'is_admin':" not in content:
    # Find the return dictionary in to_dict
    old_code = '''            'role': self.role,
            'tier': self.tier,'''
            
    new_code = '''            'role': self.role,
            'tier': self.tier,
            'is_admin': self.email == os.environ.get('ADMIN_EMAIL'),'''
            
    content = content.replace(old_code, new_code)
    
    # ensure os is imported if not already
    if 'import os' not in content:
        content = 'import os\n' + content
        
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Patched user.py to include is_admin")
else:
    print("user.py already patched")
