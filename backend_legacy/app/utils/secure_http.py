"""
secure_http.py — Centralised secure outbound HTTP client for the SHA Phishing Detection System.

This module is the single, canonical security boundary for ALL user-controlled
outbound HTTP requests.  It enforces:

  1. Scheme allowlist (http / https only)
  2. URL length limits
  3. Dangerous-port blocking
  4. SSRF / IP validation (loopback, private, link-local, cloud metadata)
  5. Redirect policy — every hop is re-validated (redirect-to-private blocked)
  6. Redirect loop protection
  7. Explicit connect + read timeouts
  8. Response body size cap (streamed, never .content on untrusted URLs)
  9. Safe error handling — no internal detail leaked to callers

DO NOT call requests.get / requests.post directly for user-controlled URLs.
Use `safe_get(url)` or `safe_post(url, ...)` from this module.

Internal / trusted service calls (ML microservice, Redis, DB) are NOT routed
through this module — they are already restricted by network policy.
"""
import ipaddress
import logging
import socket
from urllib.parse import urlparse, urlunparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

ALLOWED_SCHEMES = frozenset({"http", "https"})

# Explicit scheme blocklist to catch non-http/https attempts
DANGEROUS_SCHEMES = frozenset({
    "file", "ftp", "gopher", "data", "javascript", "blob", "about",
    "dict", "ldap", "ldaps", "ssh", "telnet", "smtp", "imap", "pop3",
})

# Ports that must not be reachable via URL scanning (internal service ports)
# Allows all standard web ports (80, 443, 8080, 8443) and ephemeral ports
BLOCKED_PORTS = frozenset({
    21,    # FTP
    22,    # SSH
    23,    # Telnet
    25,    # SMTP
    53,    # DNS
    110,   # POP3
    143,   # IMAP
    389,   # LDAP
    445,   # SMB
    636,   # LDAPS
    1433,  # MSSQL
    1521,  # Oracle
    3306,  # MySQL
    3389,  # RDP
    5432,  # PostgreSQL
    5900,  # VNC
    6379,  # Redis
    27017, # MongoDB
})

# Response body hard cap — 5MB max for DOM analysis
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB

# Timeouts: (connect, read) in seconds
DEFAULT_TIMEOUT = (5, 10)

# Maximum number of redirects to follow
MAX_REDIRECTS = 5

# Maximum URL length
MAX_URL_LENGTH = 2048


# ── Private Helpers ────────────────────────────────────────────────────────────

def _resolve_ip(hostname: str) -> str | None:
    """Resolve hostname to IPv4 string. Returns None on DNS failure."""
    try:
        return socket.gethostbyname(hostname)
    except (socket.gaierror, socket.herror, UnicodeError):
        return None


def _is_private_ip(ip_str: str) -> bool:
    """
    Returns True when the address should be blocked for user-controlled fetches.
    Covers: loopback, private (RFC1918), link-local, cloud metadata (169.254.*),
    CGNAT (100.64/10), IPv4-mapped IPv6, unique-local IPv6, IPv6 link-local.
    """
    try:
        addr = ipaddress.ip_address(ip_str)
        return (
            addr.is_loopback
            or addr.is_private
            or addr.is_link_local
            or addr.is_reserved
            or addr.is_multicast
            or addr.is_unspecified
        )
    except ValueError:
        return True  # Unparseable — block by default


class SSRFBlockedError(Exception):
    """Raised when a URL resolves to an internal or private destination."""


class UnsafeURLError(Exception):
    """Raised when a URL fails pre-flight validation (scheme, length, port)."""


# ── Public API ────────────────────────────────────────────────────────────────

def validate_url_syntax(url: str) -> str:
    """
    Lightweight pre-detection URL validation — NO DNS resolution.

    Used BEFORE the phishing detection pipeline so that domains that do not
    resolve (typosquat domains, newly-registered phishing domains, or hosts
    blocked by the local network) can still be analysed by ML and heuristics
    instead of being rejected with "Invalid URL".

    Validates:
      - URL is a non-empty string within length limits
      - Scheme is http or https (not file/data/javascript/etc.)
      - Hostname is present
      - Port (if explicit) is not an internal-service port
      - No embedded credentials in the netloc

    Does NOT perform DNS resolution or SSRF checking — that is done by
    validate_url() immediately before any outbound HTTP fetch.
    """
    if not isinstance(url, str):
        raise UnsafeURLError("URL must be a string")

    url = url.strip()

    if not url:
        raise UnsafeURLError("URL is empty")

    if len(url) > MAX_URL_LENGTH:
        raise UnsafeURLError(f"URL exceeds maximum length of {MAX_URL_LENGTH} characters")

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()

    if scheme in DANGEROUS_SCHEMES:
        raise UnsafeURLError(f"Dangerous URL scheme blocked: {scheme}")

    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(
            f"Unsupported URL scheme: '{scheme}'. Only http and https are allowed"
        )

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL has no hostname")

    # Strip embedded credentials
    if parsed.username or parsed.password:
        logger.warning(
            "URL contains embedded credentials — stripping for analysis",
            extra={"event": "url_credential_stripped", "hostname": hostname}
        )
        netloc_clean = hostname
        if parsed.port:
            netloc_clean = f"{hostname}:{parsed.port}"
        url = urlunparse((parsed.scheme, netloc_clean, parsed.path, parsed.params, parsed.query, ""))
        parsed = urlparse(url)

    # Port check (no DNS needed)
    port = parsed.port
    if port is not None and port in BLOCKED_PORTS:
        raise UnsafeURLError(f"Port {port} is blocked (internal service port)")

    return url


def validate_url(url: str) -> str:
    """
    Full pre-fetch URL validation with DNS resolution and SSRF checking.

    Call this immediately BEFORE making any outbound HTTP request to a
    user-supplied URL.  It performs all the checks in validate_url_syntax()
    PLUS:
      - DNS resolution of the hostname
      - SSRF protection: blocks private/loopback/link-local/cloud-metadata IPs

    Raises UnsafeURLError or SSRFBlockedError on failure.
    """
    # Run syntax checks first (no DNS)
    url = validate_url_syntax(url)

    parsed = urlparse(url)
    hostname = parsed.hostname

    # Resolve and check IP — this is the SSRF boundary
    resolved_ip = _resolve_ip(hostname)
    if resolved_ip is None:
        # DNS failure on a fetch path is a hard block — we cannot safely fetch
        raise UnsafeURLError(f"DNS resolution failed for hostname: {hostname}")

    if _is_private_ip(resolved_ip):
        raise SSRFBlockedError(
            f"SSRF Protection: '{hostname}' resolves to private/internal IP ({resolved_ip})"
        )

    return url


def safe_get(
    url: str,
    headers: dict | None = None,
    timeout: tuple = DEFAULT_TIMEOUT,
    allow_redirects: bool = True,
) -> requests.Response | None:
    """
    Perform a safe GET to a user-controlled URL.

    Security guarantees:
    - URL validated before any connection attempt
    - Every redirect destination is re-validated (SSRF through redirect)
    - Maximum redirect hops enforced
    - Response body capped at MAX_RESPONSE_BYTES
    - Explicit timeouts
    - No exceptions leak sensitive internal details to callers (returns None)

    Returns the Response object on success, or None if blocked / errored.
    """
    try:
        clean_url = validate_url(url)
    except (UnsafeURLError, SSRFBlockedError) as e:
        logger.warning(
            "URL blocked at pre-flight validation",
            extra={"event": "url_blocked", "reason": str(e), "url_length": len(url)}
        )
        return None

    _default_headers = {
        "User-Agent": "Mozilla/5.0 (compatible; AegisPhishingScanner/2.0)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    if headers:
        _default_headers.update(headers)

    # Build a session with NO automatic redirects so we can validate each hop
    session = requests.Session()
    # No retries on user-controlled URLs — one attempt only
    adapter = HTTPAdapter(max_retries=Retry(total=0))
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    current_url = clean_url
    visited = set()
    hops = 0

    try:
        while hops <= MAX_REDIRECTS:
            if current_url in visited:
                logger.warning(
                    "Redirect loop detected",
                    extra={"event": "redirect_loop", "url": current_url}
                )
                return None

            visited.add(current_url)
            hops += 1

            try:
                resp = session.get(
                    current_url,
                    headers=_default_headers,
                    timeout=timeout,
                    allow_redirects=False,  # Manual redirect following
                    stream=True,  # Stream to enforce body size cap
                )
            except requests.exceptions.Timeout:
                logger.warning(
                    "Outbound request timed out",
                    extra={"event": "request_timeout", "hop": hops}
                )
                return None
            except requests.exceptions.ConnectionError as e:
                logger.warning(
                    "Outbound connection error",
                    extra={"event": "connection_error", "error": type(e).__name__, "hop": hops}
                )
                return None

            # Redirect handling
            if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location", "")
                if not location:
                    logger.warning("Redirect with empty Location header", extra={"event": "bad_redirect"})
                    return None

                # Resolve relative redirects
                if location.startswith("/"):
                    p = urlparse(current_url)
                    location = f"{p.scheme}://{p.netloc}{location}"

                # Re-validate the redirect destination — critical SSRF protection
                try:
                    location = validate_url(location)
                except (UnsafeURLError, SSRFBlockedError) as e:
                    logger.warning(
                        "Redirect destination blocked",
                        extra={"event": "redirect_blocked", "reason": str(e), "hop": hops}
                    )
                    return None

                current_url = location
                continue  # Follow the validated redirect

            # Non-redirect: consume body with size cap
            body = b""
            for chunk in resp.iter_content(chunk_size=65536):
                body += chunk
                if len(body) > MAX_RESPONSE_BYTES:
                    logger.warning(
                        "Response body exceeded size cap — truncating",
                        extra={
                            "event": "response_size_exceeded",
                            "cap_bytes": MAX_RESPONSE_BYTES,
                            "url": current_url
                        }
                    )
                    resp._content = body[:MAX_RESPONSE_BYTES]
                    resp._content_consumed = True
                    return resp

            resp._content = body
            resp._content_consumed = True
            return resp

        # Exceeded max redirects
        logger.warning(
            "Maximum redirect count exceeded",
            extra={"event": "max_redirects_exceeded", "max": MAX_REDIRECTS, "url": url}
        )
        return None

    except Exception as e:
        # Catch-all — never leak internal errors to callers
        logger.error(
            "Unexpected error in safe_get",
            extra={"event": "safe_get_error", "error": type(e).__name__}
        )
        return None
    finally:
        session.close()
