import os

file_path = 'backend_legacy/app/threat_intelligence/intel_manager.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    cache_code = '''
def cache_get(key):
    try:
        from app.services.cache_service import cache_service
        if cache_service.is_available():
            return cache_service.get(key)
    except:
        pass
    return None

def cache_set(key, value, expire=86400):
    try:
        from app.services.cache_service import cache_service
        if cache_service.is_available():
            cache_service.set(key, value, expire)
    except:
        pass
'''
    
    if 'def cache_get' not in content:
        content = cache_code + '\n' + content

        # Patch vt_check
        old_vt = 'def vt_check(url: str, api_key: str) -> dict:'
        new_vt = '''def vt_check(url: str, api_key: str) -> dict:
    cached = cache_get(f"vt:{url}")
    if cached:
        return cached
'''
        content = content.replace(old_vt, new_vt)
        
        old_return = 'return formatted_result'
        new_return = '''cache_set(f"vt:{url}", formatted_result)
        return formatted_result'''
        content = content.replace(old_return, new_return)
        
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Intel Manager upgraded to cache VirusTotal API responses (saves rate limits).")
