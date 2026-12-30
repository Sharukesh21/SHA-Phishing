import email
import hashlib
import re
from email import policy
from typing import Any
from urllib.parse import urlparse
from app.feature_extractors.url_normalizer import inspect_url_indicators, detect_brand_impersonation
from app.services.sandbox_guard import validate_sandbox_upload

MAX_EMAIL_BYTES = 2 * 1024 * 1024  # 2 MB
URL_RE = re.compile(r'https?://[^\s<>"\']+', re.IGNORECASE)


def _extract_domain(addr: str) -> str:
    match = re.search(r'@([A-Za-z0-9.-]+)', addr or '')
    return match.group(1).lower() if match else ''


def analyze_raw_email(raw_bytes: bytes) -> dict[str, Any]:
    """Safely parse raw .eml bytes, run URL indicator checks, and avoid trusting supplied auth headers."""
    if len(raw_bytes) > MAX_EMAIL_BYTES:
        raise ValueError('Email exceeds 2 MB size limit')

    msg = email.message_from_bytes(raw_bytes, policy=policy.default)
    sender = str(msg.get('From', ''))
    reply_to = str(msg.get('Reply-To', ''))
    subject = str(msg.get('Subject', ''))
    auth_header = str(msg.get('Authentication-Results', '')).lower()

    sender_domain = _extract_domain(sender)
    reply_domain = _extract_domain(reply_to)
    reply_to_mismatch = bool(reply_domain and sender_domain and reply_domain != sender_domain)

    urls: list[str] = []
    attachments: list[dict[str, Any]] = []

    for part in msg.walk():
        disp = part.get_content_disposition()
        if disp == 'attachment':
            payload = part.get_payload(decode=True) or b''
            fname = part.get_filename() or 'unnamed'
            ok_att, att_msg, _ = validate_sandbox_upload(fname, payload)
            attachments.append({
                'filename': fname,
                'content_type': part.get_content_type(),
                'size_bytes': len(payload),
                'sha256': hashlib.sha256(payload).hexdigest(),
                'safe_for_upload': ok_att,
                'safety_note': att_msg,
            })
        elif part.get_content_type() in ('text/plain', 'text/html'):
            try:
                text = part.get_content()
                urls.extend(URL_RE.findall(str(text)))
            except Exception:
                pass

    unique_urls = list(dict.fromkeys(urls))[:50]
    url_findings = []
    for u in unique_urls:
        inds = inspect_url_indicators(u)
        brand_hit = detect_brand_impersonation(urlparse(u).hostname or '')
        if brand_hit:
            inds.append(brand_hit)
        url_findings.append({'url': u, 'indicators': inds})

    return {
        'sender': sender,
        'reply_to': reply_to,
        'subject': subject,
        'reply_to_mismatch': reply_to_mismatch,
        'spf': 'unverified' if 'spf=' in auth_header else 'unknown',
        'dkim': 'unverified' if 'dkim=' in auth_header else 'unknown',
        'dmarc': 'unverified' if 'dmarc=' in auth_header else 'unknown',
        'urls': unique_urls,
        'url_findings': url_findings,
        'attachments': attachments[:20],
    }
