import os
import re
import sys

project_dir = r'c:\Users\kesh5\Downloads\projects\phishing'
ignore_dirs = {'.git', 'venv', 'node_modules', '__pycache__', 'env', '.pytest_cache', 'test_emails'}
ignore_exts = {'.pyc', '.png', '.jpg', '.gif', '.ico', '.pdf', '.db'}

keywords = ['mock', 'fake', 'dummy', 'hardcod', 'todo', 'placeholder', 'test@', 'fallback']

findings = []

for root, dirs, files in os.walk(project_dir):
    dirs[:] = [d for d in dirs if d not in ignore_dirs]
    
    for file in files:
        ext = os.path.splitext(file)[1].lower()
        if ext in ignore_exts:
            continue
            
        file_path = os.path.join(root, file)
        rel_path = os.path.relpath(file_path, project_dir)
        
        # Don't flag the audit scripts themselves
        if 'deep_audit.py' in rel_path or 'revert' in rel_path or 'patch_' in rel_path:
            continue
            
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            for i, line in enumerate(lines):
                line_lower = line.lower()
                for kw in keywords:
                    if kw in line_lower:
                        # Clean string before storing to avoid print errors
                        clean_line = line.strip().encode('ascii', 'ignore').decode('ascii')
                        findings.append(f"[{rel_path}:{i+1}] [{kw}] -> {clean_line[:100]}")
                        break
        except UnicodeDecodeError:
            pass # Skip binaries
        except Exception as e:
            pass

print(f"Total findings: {len(findings)}")
for f in findings:
    try:
        print(f)
    except:
        pass

