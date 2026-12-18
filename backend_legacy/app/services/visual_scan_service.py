"""
visual_scan_service.py — Phase 8: Computer Vision Zero-Day Detection

Captures a headless screenshot of a URL using Playwright, then uses perceptual
hashing (pHash) to compare it against a library of known-legitimate brand login 
pages (Microsoft, Google, PayPal, Amazon, etc.).

If a page looks visually identical to a known brand but the domain doesn't belong
to that brand → it's a visual spoofing attack (zero-day phishing).

This service gracefully degrades — if Playwright isn't installed or the browser
isn't available, it returns a neutral result and logs a warning. The core ML
scanner always continues to work.
"""

import os
import io
import base64
import logging
import hashlib
import time
import threading
from typing import Optional

logger = logging.getLogger(__name__)

# Bounded browser concurrency: Prevent OOM on multi-core servers
_BROWSER_SEMAPHORE = threading.Semaphore(2)

# Brand domains to protect — domain must match or be a known subdomain
BRAND_DOMAINS = {
    "microsoft": ["microsoft.com", "live.com", "outlook.com", "microsoftonline.com"],
    "google": ["google.com", "accounts.google.com", "gmail.com"],
    "paypal": ["paypal.com"],
    "amazon": ["amazon.com", "amazon.in", "amazon.co.uk"],
    "apple": ["apple.com", "icloud.com", "me.com"],
    "facebook": ["facebook.com", "fb.com"],
    "linkedin": ["linkedin.com"],
    "dropbox": ["dropbox.com"],
    "github": ["github.com"],
}

# Similarity threshold — if pHash distance < this, pages look the same visually
PHASH_SIMILARITY_THRESHOLD = 12  # Hamming distance (0=identical, 64=total diff)

# Directory where reference brand screenshots are stored
REFERENCES_DIR = os.path.join(os.path.dirname(__file__), "..", "ml", "visual_references")


def _get_domain(url: str) -> str:
    """Extract the root domain from a URL."""
    try:
        from urllib.parse import urlparse
        import tldextract
        parsed = urlparse(url)
        ext = tldextract.extract(parsed.netloc or url)
        return f"{ext.domain}.{ext.suffix}".lower()
    except Exception:
        return ""


def _is_trusted_domain(url: str, brand: str) -> bool:
    """Check if the URL's domain is a legitimate domain for the brand."""
    domain = _get_domain(url)
    trusted = BRAND_DOMAINS.get(brand, [])
    return any(domain == td or domain.endswith(f".{td}") for td in trusted)


def _take_screenshot(url: str, timeout_ms: int = 6000) -> Optional[bytes]:
    """
    Use Playwright sync API to take a full-page screenshot.
    Returns raw PNG bytes or None if capture fails.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning("Playwright not installed. Visual scanning skipped.")
        return None

    acquired = _BROWSER_SEMAPHORE.acquire(timeout=2.0)
    if not acquired:
        logger.warning(f"Browser pool busy, skipping visual screenshot for {url}")
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-default-apps",
                "--disable-sync",
                "--no-first-run",
                "--blink-settings=imagesEnabled=true"
            ])
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url, timeout=timeout_ms, wait_until="load")
            time.sleep(0.2)  # brief wait for late JS
            screenshot_bytes = page.screenshot(type="png", full_page=False)
            browser.close()
            return screenshot_bytes
    except Exception as e:
        logger.warning(f"Playwright screenshot failed for {url}: {e}")
        return None
    finally:
        _BROWSER_SEMAPHORE.release()


def _compute_phash(image_bytes: bytes) -> Optional[object]:
    """Compute perceptual hash from PNG bytes."""
    try:
        import imagehash
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return imagehash.phash(img)
    except Exception as e:
        logger.warning(f"pHash computation failed: {e}")
        return None


def _load_reference_hashes() -> dict:
    """
    Load pre-computed pHash values from the visual references directory.
    Each file is named like: microsoft_login.phash (contains hash string)
    """
    refs = {}
    if not os.path.isdir(REFERENCES_DIR):
        return refs

    for fname in os.listdir(REFERENCES_DIR):
        if not fname.endswith(".phash"):
            continue
        brand = fname.replace(".phash", "").split("_")[0].lower()
        fpath = os.path.join(REFERENCES_DIR, fname)
        try:
            import imagehash
            with open(fpath, "r") as f:
                hash_str = f.read().strip()
            refs[brand] = refs.get(brand, [])
            refs[brand].append(imagehash.hex_to_hash(hash_str))
        except Exception as e:
            logger.warning(f"Could not load reference hash {fname}: {e}")

    return refs


def capture_and_compare(url: str) -> dict:
    """
    Main entry point — capture screenshot and compare to brand references.
    
    Returns a dict:
    {
        "status": "ok" | "spoofing_detected" | "skipped" | "error",
        "brand_match": "microsoft" | None,
        "similarity_score": 0.0–100.0,
        "is_trusted_domain": True | False,
        "screenshot_b64": "<base64 PNG>" | None,
        "message": "..."
    }
    """
    result = {
        "status": "skipped",
        "brand_match": None,
        "similarity_score": 0.0,
        "is_trusted_domain": True,
        "screenshot_b64": None,
        "message": "Visual scan not performed",
    }

    # Pre-flight validation before Playwright opens the URL
    from app.utils.secure_http import validate_url, UnsafeURLError, SSRFBlockedError
    try:
        url = validate_url(url)
    except (UnsafeURLError, SSRFBlockedError) as e:
        result["message"] = f"URL blocked: {e}"
        return result

    # Step 1: Take the screenshot
    screenshot_bytes = _take_screenshot(url)
    if screenshot_bytes is None:
        result["message"] = "Screenshot capture failed or Playwright unavailable"
        return result

    # Step 2: Encode for storage/display
    result["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode("utf-8")

    # Step 3: Compute pHash of the captured screenshot
    page_hash = _compute_phash(screenshot_bytes)
    if page_hash is None:
        result["status"] = "error"
        result["message"] = "Failed to compute visual hash"
        return result

    # Step 4: Load reference hashes and compare
    reference_hashes = _load_reference_hashes()
    if not reference_hashes:
        result["status"] = "ok"
        result["message"] = "No brand reference hashes available — visual comparison skipped"
        return result

    best_match_brand = None
    best_hamming = 64  # Max hamming distance

    for brand, hashes in reference_hashes.items():
        for ref_hash in hashes:
            try:
                distance = page_hash - ref_hash
                if distance < best_hamming:
                    best_hamming = distance
                    best_match_brand = brand
            except Exception:
                continue

    # Step 5: Evaluate match
    similarity_pct = max(0, round((1 - best_hamming / 64.0) * 100, 1))
    result["similarity_score"] = similarity_pct

    if best_hamming < PHASH_SIMILARITY_THRESHOLD and best_match_brand:
        result["brand_match"] = best_match_brand
        trusted = _is_trusted_domain(url, best_match_brand)
        result["is_trusted_domain"] = trusted

        if not trusted:
            result["status"] = "spoofing_detected"
            result["message"] = (
                f"VISUAL SPOOFING DETECTED: This page looks like {best_match_brand.title()} "
                f"({similarity_pct}% visual similarity) but is hosted on an untrusted domain."
            )
        else:
            result["status"] = "ok"
            result["message"] = f"Page visually matches {best_match_brand.title()} on a trusted domain."
    else:
        result["status"] = "ok"
        result["message"] = "No visual brand match detected."

    return result


class VisualScanService:
    """Thin wrapper for import convenience."""

    @staticmethod
    def analyze(url: str) -> dict:
        """
        Run visual scan. Always returns a result dict — never raises.
        """
        try:
            return capture_and_compare(url)
        except Exception as e:
            logger.error(f"VisualScanService.analyze error for {url}: {e}")
            return {
                "status": "error",
                "brand_match": None,
                "similarity_score": 0.0,
                "is_trusted_domain": True,
                "screenshot_b64": None,
                "message": f"Visual scan error: {str(e)}",
            }
