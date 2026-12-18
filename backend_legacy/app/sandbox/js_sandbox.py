"""
js_sandbox.py — SHA v2.0 Dynamic JavaScript Execution Sandbox

Loads a URL in an instrumented headless browser and intercepts all JavaScript
runtime behaviors that indicate phishing or malware:

  ✓ Credential harvesting (form POST to non-brand domain)
  ✓ Obfuscated JS (eval+base64, String.fromCharCode mass usage)
  ✓ Anti-debugging tricks (debugger statements, devtools detection loops)
  ✓ Browser fingerprinting (canvas, navigator, screen probes)
  ✓ Redirect chains (window.location mutations)
  ✓ All network requests made by the page's JS

Falls back to a static HTML analysis if Playwright is unavailable.
Hard timeout: 20 seconds.
"""
import logging
import re
import time
import threading
from typing import Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Bounded JS sandbox concurrency to prevent memory exhaustion
_JS_SEMAPHORE = threading.Semaphore(2)

# ── Obfuscation signatures ─────────────────────────────────────────────────────
OBFUSCATION_PATTERNS = [
    (r'eval\s*\(\s*atob\s*\(',          'eval+atob (base64 obfuscation)'),
    (r'eval\s*\(\s*unescape\s*\(',      'eval+unescape obfuscation'),
    (r'String\.fromCharCode\s*\(.{20,}','String.fromCharCode mass decode'),
    (r'\\x[0-9a-fA-F]{2}(?:\\x[0-9a-fA-F]{2}){10,}', 'Hex-encoded JS string'),
    (r'document\.write\s*\(\s*unescape', 'document.write unescape'),
    (r'window\[.{0,20}\]\s*=\s*function', 'Dynamic window property assignment'),
    (r'(?:var|let|const)\s+\w+\s*=\s*\[\s*\d+\s*(?:,\s*\d+\s*){20,}\]',
     'Large integer array (charCode obfuscation)'),
]

ANTIDBG_PATTERNS = [
    (r'\bdebugger\b',                  'debugger statement detected'),
    (r'setInterval.*devtools',         'devtools detection interval'),
    (r'performance\.now\(\).*\-.*performance\.now\(\)', 'timing-based debug detection'),
    (r'toString\(\)\.length\s*[>!=]=?\s*\d+', 'function toString length check'),
]

FINGERPRINT_PATTERNS = [
    (r'canvas.*getImageData|getImageData.*canvas', 'Canvas fingerprinting'),
    (r'navigator\.(plugins|platform|languages|deviceMemory|hardwareConcurrency)',
     'Navigator fingerprinting'),
    (r'screen\.(width|height|colorDepth|pixelDepth)', 'Screen fingerprinting'),
    (r'WebGLRenderingContext|webgl', 'WebGL fingerprinting'),
    (r'AudioContext|createOscillator', 'Audio fingerprinting'),
    (r'RTCPeerConnection', 'WebRTC IP leak probe'),
]


import json
import os

def _brand_domains():
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'trusted_brands.json')
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {} # Fallback


def _is_trusted_domain(domain: str) -> bool:
    domain = domain.lower()
    for brand_domains in _brand_domains().values():
        for bd in brand_domains:
            if domain == bd or domain.endswith(f'.{bd}'):
                return True
    return False


def _score_obfuscation(js_text: str) -> tuple[float, list]:
    """Score JS text for obfuscation patterns. Returns (score 0-100, [indicators])."""
    indicators = []
    score = 0.0
    for pattern, label in OBFUSCATION_PATTERNS:
        if re.search(pattern, js_text, re.IGNORECASE):
            indicators.append(label)
            score += 20.0
    for pattern, label in ANTIDBG_PATTERNS:
        if re.search(pattern, js_text, re.IGNORECASE):
            indicators.append(label)
            score += 15.0
    return min(100.0, score), indicators


def _analyze_with_playwright(url: str, timeout_ms: int = 7000) -> dict:
    """Full dynamic analysis using Playwright instrumentation."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None  # Signal caller to fall back

    acquired = _JS_SEMAPHORE.acquire(timeout=2.0)
    if not acquired:
        logger.warning(f"JS sandbox pool busy, skipping dynamic execution for {url}")
        return None

    network_requests = []
    js_behaviors     = []
    redirects        = []
    form_posts       = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox', '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage', '--disable-gpu',
                    '--disable-extensions',
                ]
            )
            context = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                           'AppleWebKit/537.36 (KHTML, like Gecko) '
                           'Chrome/120.0.0.0 Safari/537.36'
            )
            page = context.new_page()

            # ── Network interception ──────────────────────────────────────────
            def on_request(req):
                try:
                    r_url    = req.url
                    r_domain = urlparse(r_url).netloc
                    network_requests.append({
                        'url':    r_url[:200],
                        'method': req.method,
                        'domain': r_domain,
                    })
                    # Check form POST to external domain
                    if req.method == 'POST':
                        page_domain = urlparse(url).netloc
                        if r_domain and r_domain != page_domain and not _is_trusted_domain(r_domain):
                            form_posts.append({
                                'post_url':    r_url[:200],
                                'post_domain': r_domain,
                            })
                            js_behaviors.append(
                                f'CREDENTIAL_HARVEST: form POST to external domain: {r_domain}'
                            )
                except Exception:
                    pass

            page.on('request', on_request)

            # ── Inject JS instrumentation ─────────────────────────────────────
            INTERCEPT_JS = """
            () => {
                // Track window.location changes
                const origAssign   = window.location.assign.bind(window.location);
                const origReplace  = window.location.replace.bind(window.location);
                window.__sha_redirects = [];
                window.location.assign  = function(u) { window.__sha_redirects.push(u); origAssign(u);  };
                window.location.replace = function(u) { window.__sha_redirects.push(u); origReplace(u); };

                // Track localStorage writes
                window.__sha_storage_writes = 0;
                const origSetItem = localStorage.setItem.bind(localStorage);
                localStorage.setItem = function(k, v) {
                    window.__sha_storage_writes++;
                    return origSetItem(k, v);
                };
            }
            """

            try:
                page.add_init_script(INTERCEPT_JS)
            except Exception:
                pass

            # ── Navigate ──────────────────────────────────────────────────────
            try:
                page.goto(url, timeout=timeout_ms, wait_until='load')
                time.sleep(0.5)
            except Exception as nav_err:
                logger.debug(f"JS sandbox navigation error: {nav_err}")

            # ── Extract instrumentation results ───────────────────────────────
            try:
                redir_list = page.evaluate('window.__sha_redirects || []')
                redirects.extend(redir_list)
                if redir_list:
                    js_behaviors.append(f'JS_REDIRECT: {len(redir_list)} location change(s)')
            except Exception:
                pass

            try:
                storage_writes = page.evaluate('window.__sha_storage_writes || 0')
                if storage_writes > 5:
                    js_behaviors.append(f'STORAGE_ABUSE: {storage_writes} localStorage writes')
            except Exception:
                pass

            # ── Collect inline JS for static analysis ─────────────────────────
            try:
                all_js = page.evaluate("""
                    () => Array.from(document.querySelectorAll('script'))
                              .map(s => s.textContent)
                              .join('\\n')
                """)
                obf_score, obf_indicators = _score_obfuscation(all_js)
                js_behaviors.extend(obf_indicators)
            except Exception:
                all_js    = ''
                obf_score = 0.0

            # ── Fingerprint detection in inline JS ────────────────────────────
            for pattern, label in FINGERPRINT_PATTERNS:
                if re.search(pattern, all_js, re.IGNORECASE):
                    js_behaviors.append(f'FINGERPRINT: {label}')

            context.close()
            browser.close()

        # ── Compute risk modifier ─────────────────────────────────────────────
        risk_modifier = 0
        credential_harvest = any('CREDENTIAL_HARVEST' in b for b in js_behaviors)
        if credential_harvest:      risk_modifier += 40
        if obf_score > 40:          risk_modifier += 20
        if redirects:               risk_modifier += 10
        if len(js_behaviors) > 5:   risk_modifier += 10
        risk_modifier = min(70, risk_modifier)

        return {
            'engine':                   'playwright',
            'js_behaviors':             js_behaviors,
            'credential_harvest_detected': credential_harvest,
            'obfuscation_score':        round(obf_score, 1),
            'redirect_count':           len(redirects),
            'network_requests':         network_requests[:30],  # cap for storage
            'form_posts':               form_posts,
            'risk_modifier':            risk_modifier,
        }

    except Exception as e:
        logger.error(f"Playwright JS sandbox error for {url}: {e}")
        return {
            'engine':                   'playwright_error',
            'js_behaviors':             [f'sandbox_error: {type(e).__name__}'],
            'credential_harvest_detected': False,
            'obfuscation_score':        0.0,
            'redirect_count':           0,
            'network_requests':         [],
            'form_posts':               [],
            'risk_modifier':            0,
        }
    finally:
        _JS_SEMAPHORE.release()


def _analyze_static_fallback(url: str) -> dict:
    """
    Static fallback: download HTML and scan inline scripts without executing them.
    Used when Playwright is unavailable.
    """
    try:
        from app.utils.secure_http import safe_get
        resp = safe_get(url)
        if not resp or resp.status_code != 200:
            raise ValueError("Could not fetch page")
        html = resp.content.decode('utf-8', errors='replace')
    except Exception as e:
        return {
            'engine':                   'static_failed',
            'js_behaviors':             [],
            'credential_harvest_detected': False,
            'obfuscation_score':        0.0,
            'redirect_count':           0,
            'network_requests':         [],
            'form_posts':               [],
            'risk_modifier':            0,
            'note':                     str(e),
        }

    # Extract <script> tags
    scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL | re.IGNORECASE)
    all_js  = '\n'.join(scripts)
    obf_score, obf_indicators = _score_obfuscation(all_js)

    fingerprints = []
    for pattern, label in FINGERPRINT_PATTERNS:
        if re.search(pattern, all_js, re.IGNORECASE):
            fingerprints.append(f'FINGERPRINT: {label}')

    risk_modifier = min(40, int(obf_score * 0.4) + len(fingerprints) * 5)

    return {
        'engine':                   'static_analysis',
        'js_behaviors':             obf_indicators + fingerprints,
        'credential_harvest_detected': False,  # Cannot determine without execution
        'obfuscation_score':        round(obf_score, 1),
        'redirect_count':           0,
        'network_requests':         [],
        'form_posts':               [],
        'risk_modifier':            risk_modifier,
    }


class JSSandbox:
    """Stateless JS sandbox — call JSSandbox.analyze(url)."""

    @staticmethod
    def analyze(url: str) -> dict:
        """
        Dynamically execute the page's JS and detect phishing behaviors.
        Falls back to static analysis if Playwright is unavailable.
        """
        result = _analyze_with_playwright(url)
        if result is None:
            logger.info("Playwright unavailable — using static JS analysis")
            result = _analyze_static_fallback(url)
        return result

