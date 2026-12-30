import ipaddress
import re
from urllib.parse import urlparse

URL_SHORTENERS = {
    'bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'ow.ly', 'is.gd', 'buff.ly', 'rb.gy',
}


def normalize_url(raw_url: str) -> str:
    """Normalize whitespace, scheme, and lowercase hostname for consistent scanning."""
    cleaned = (raw_url or '').strip()
    if not cleaned:
        return ''
    if not re.match(r'^https?://', cleaned, re.IGNORECASE):
        cleaned = f'https://{cleaned}'
    parsed = urlparse(cleaned)
    host = (parsed.hostname or '').lower()
    if not host:
        return ''
    port = f':{parsed.port}' if parsed.port else ''
    path = parsed.path or '/'
    query = f'?{parsed.query}' if parsed.query else ''
    return f'{parsed.scheme.lower()}://{host}{port}{path}{query}'


def inspect_url_indicators(raw_url: str) -> list[str]:
    """Return deterministic structural phishing indicators for a URL."""
    normalized = normalize_url(raw_url)
    if not normalized:
        return ['Invalid or empty URL']
    parsed = urlparse(normalized)
    host = parsed.hostname or ''
    indicators: list[str] = []

    try:
        ipaddress.ip_address(host)
        indicators.append('IP-based URL host')
    except ValueError:
        pass

    if host.startswith('xn--') or '.xn--' in host:
        indicators.append('Internationalized domain name (punycode)')

    if host in URL_SHORTENERS:
        indicators.append(f'URL shortener domain ({host})')

    if host.count('.') >= 3:
        indicators.append('Excessive subdomain depth')

    if '@' in (urlparse(raw_url.strip()).netloc or '') or '@' in (parsed.netloc or ''):
        indicators.append('Embedded @ credential/redirect trick')

    return indicators


PROTECTED_BRANDS = ('paypal', 'microsoft', 'google', 'apple', 'amazon', 'netflix', 'github')


def detect_brand_impersonation(hostname: str) -> str | None:
    """Detect common brand impersonation / lookalike domains (e.g. paypa1, g00gle)."""
    normalized = (
        (hostname or '')
        .lower()
        .replace('0', 'o')
        .replace('1', 'l')
        .replace('3', 'e')
        .replace('5', 's')
    )
    for brand in PROTECTED_BRANDS:
        if brand in normalized and not (hostname or '').lower().endswith(f'{brand}.com'):
            return f'Potential brand impersonation ({brand})'
    return None
