import hashlib
import hmac
import ipaddress
import socket
from urllib.parse import urlparse


def validate_webhook_destination(url: str) -> tuple[bool, str]:
    """Validate webhook URL scheme and reject private/loopback/link-local/reserved IPs."""
    parsed = urlparse((url or '').strip())
    if parsed.scheme != 'https' or not parsed.hostname:
        return False, 'Webhook URL must use HTTPS with a valid hostname'
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, f'Destination IP {ip} is not allowed'
    except Exception:
        return False, 'Unable to resolve webhook hostname'
    return True, 'ok'


def sign_webhook_payload(secret: str, payload_bytes: bytes) -> str:
    """Return HMAC-SHA256 signature header value for webhook delivery."""
    digest = hmac.new(secret.encode('utf-8'), payload_bytes, hashlib.sha256).hexdigest()
    return f'sha256={digest}'
