
def advanced_normalize_text(text):
    if not text: return ""
    import re
    # Remove Zero-width spaces, non-joiners, etc (Common hacker evasion)
    text = re.sub(r'[\u200B-\u200D\uFEFF]', '', text)
    # Remove invisible formatting characters
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
    return text.lower().strip()

