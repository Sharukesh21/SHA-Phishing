import re
import os

file_path = 'backend_legacy/app/feature_extractors/email_features.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Anti-Evasion: Strip zero-width characters and normalize
    anti_evasion_code = '''
def advanced_normalize_text(text):
    if not text: return ""
    import re
    # Remove Zero-width spaces, non-joiners, etc (Common hacker evasion)
    text = re.sub(r'[\\u200B-\\u200D\\uFEFF]', '', text)
    # Remove invisible formatting characters
    text = re.sub(r'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f-\\x9f]', '', text)
    return text.lower().strip()
'''
    if 'advanced_normalize_text' not in content:
        content = anti_evasion_code + '\n' + content

    content = content.replace('body_text.lower()', 'advanced_normalize_text(body_text)')
    
    # 2. Add Dangerous Attachment Detection
    attachment_code = '''
    # --- Advanced Attachment Scanning ---
    dangerous_extensions = {'.exe', '.vbs', '.scr', '.bat', '.cmd', '.ps1', '.jar', '.wsf', '.pif'}
    attachment_names = []
    has_dangerous_attachment = 0
    
    for part in msg.walk():
        if part.get_content_maintype() == 'multipart':
            continue
        if part.get('Content-Disposition') is None:
            continue
            
        filename = part.get_filename()
        if filename:
            attachment_names.append(filename)
            import os
            ext = os.path.splitext(filename)[1].lower()
            if ext in dangerous_extensions:
                has_dangerous_attachment = 1
                features['suspicious_keywords_count'] += 15  # Massive penalty for bad attachments
                
    features['has_attachments'] = 1 if attachment_names else 0
    features['dangerous_attachment'] = has_dangerous_attachment
'''
    
    if 'Advanced Attachment Scanning' not in content:
        content = content.replace('return features', attachment_code + '\n    return features')

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Email Analyzer upgraded.")
