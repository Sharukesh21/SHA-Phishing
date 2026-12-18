import socket
import ipaddress
from urllib.parse import urlparse

class SSRFError(Exception):
    pass

def is_safe_url(url: str) -> bool:
    """
    Validates a URL to prevent SSRF (Server-Side Request Forgery).
    Blocks requests to localhost, loopback, private networks, and link-local.
    """
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return False
            
        hostname = parsed.hostname
        if not hostname:
            return False

        # Resolve IP to catch DNS rebinding/obfuscation attempts (simplified for Phase 4)
        ip_addr_str = socket.gethostbyname(hostname)
        ip_addr = ipaddress.ip_address(ip_addr_str)

        # Block private and loopback IPs
        if ip_addr.is_private or ip_addr.is_loopback or ip_addr.is_link_local:
            return False
            
        return True
    except Exception:
        return False
