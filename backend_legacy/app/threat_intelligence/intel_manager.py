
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

"""
intel_manager.py — Threat Intelligence with caching and explicit timeouts.

Each source is cached independently with its own TTL:
  VirusTotal:       24 hours  (stable threat data)
  Google Safe Browsing: 1 hour (threats can be delisted quickly)
  API failures:     5 minutes (retry failing APIs after short backoff)
"""
import os
import logging
import time
import requests
import json
import base64

logger = logging.getLogger(__name__)

# Import metrics lazily to avoid circular imports at module-load time
def _get_threat_intel_metrics():
    try:
        from app.utils.metrics import SHA_THREAT_INTEL_REQUESTS, SHA_THREAT_INTEL_DURATION
        return SHA_THREAT_INTEL_REQUESTS, SHA_THREAT_INTEL_DURATION
    except Exception:
        return None, None


class ThreatIntelManager:
    def __init__(self):
        self.vt_api_key  = os.environ.get('VIRUSTOTAL_API_KEY')
        self.gsb_api_key = os.environ.get('GOOGLE_SAFE_BROWSING_API_KEY')
        self.vt_timeout  = int(os.environ.get('VT_TIMEOUT',  5))   # fits inside 6s intel budget
        self.gsb_timeout = int(os.environ.get('GSB_TIMEOUT',  3))

    def check_virustotal(self, url: str, ttl_success: int = 86400, ttl_fail: int = 300) -> dict:
        """Check URL against VirusTotal v3. Uses Redis cache to avoid repeated calls."""
        from app.services.cache_service import cache_service
        from flask import current_app

        # Override TTLs from Flask config if available
        try:
            ttl_success = current_app.config.get('CACHE_TTL_VIRUSTOTAL', ttl_success)
            ttl_fail    = current_app.config.get('CACHE_TTL_API_FAIL',    ttl_fail)
        except RuntimeError:
            pass  # No app context in tests

        # ── Cache check ───────────────────────────────────────────────────────
        cached = cache_service.get_vt_result(url)
        if cached:
            logger.info("VT cache hit", extra={"event": "cache_hit", "layer": "virustotal"})
            return cached

        if not self.vt_api_key or 'your_vt' in str(self.vt_api_key):
            return {"status": "skipped", "reason": "No API key", "risk_modifier": 0}

        url_id   = base64.urlsafe_b64encode(url.encode()).decode().strip("=")
        endpoint = f"https://www.virustotal.com/api/v3/urls/{url_id}"
        headers  = {"accept": "application/json", "x-apikey": self.vt_api_key}

        vt_start = time.time()
        try:
            response = requests.get(endpoint, headers=headers, timeout=self.vt_timeout)
            vt_latency = round(time.time() - vt_start, 3)
            logger.info(
                "VT API response",
                extra={"event": "vt_response", "status": response.status_code,
                       "latency_s": vt_latency}
            )

            if response.status_code == 200:
                try:
                    data  = response.json()
                    attrs = data.get('data', {}).get('attributes', {})
                    stats = attrs.get('last_analysis_stats', {})
                    if not isinstance(stats, dict):
                        raise ValueError("Unexpected VT response schema: stats is not a dict")
                    malicious  = int(stats.get('malicious',  0))
                    suspicious = int(stats.get('suspicious', 0))
                    total      = sum(int(v) for v in stats.values() if isinstance(v, (int, float)))
                except (ValueError, TypeError, AttributeError) as parse_err:
                    logger.warning(
                        "VT response schema validation failed",
                        extra={"event": "vt_schema_error", "error": str(parse_err)}
                    )
                    return {"status": "error", "risk_modifier": 0, "message": "VT response parse error"}

                result = {
                    "status":           "success",
                    "malicious_votes":  malicious,
                    "suspicious_votes": suspicious,
                    "total_votes":      total,
                    "risk_modifier":    (malicious * 10) + (suspicious * 5),
                    "latency_s":        vt_latency,
                }
                cache_service.set_vt_result(url, result, ttl_success)
                m_req, m_dur = _get_threat_intel_metrics()
                if m_req: m_req.labels(provider='virustotal', status='success').inc()
                if m_dur: m_dur.labels(provider='virustotal').observe(vt_latency)
                return result

            elif response.status_code == 404:
                result = {"status": "success", "malicious_votes": 0,
                          "risk_modifier": 0, "message": "Not in VT database"}
                cache_service.set_vt_result(url, result, ttl_success)
                m_req, _ = _get_threat_intel_metrics()
                if m_req: m_req.labels(provider='virustotal', status='success').inc()
                return result

            elif response.status_code in (401, 403):
                # Invalid API key — disable VT for this process so we stop wasting time
                logger.warning("VT API key is invalid or expired. Disabling VT checks.")
                self.vt_api_key = None
                m_req, _ = _get_threat_intel_metrics()
                if m_req: m_req.labels(provider='virustotal', status='auth_error').inc()
                return {"status": "skipped", "reason": "Invalid API key", "risk_modifier": 0}

            else:
                # Cache the failure briefly to avoid hammering a degraded API
                result = {"status": "error", "message": f"VT API {response.status_code}",
                          "risk_modifier": 0}
                cache_service.set_vt_result(url, result, ttl_fail)
                m_req, m_dur = _get_threat_intel_metrics()
                if m_req: m_req.labels(provider='virustotal', status='error').inc()
                if m_dur: m_dur.labels(provider='virustotal').observe(round(time.time() - vt_start, 3))
                return result

        except requests.Timeout:
            logger.warning(
                "VT API timeout",
                extra={"event": "vt_timeout", "timeout_s": self.vt_timeout}
            )
            result = {"status": "timeout", "risk_modifier": 0, "message": "VT API timed out"}
            cache_service.set_vt_result(url, result, ttl_fail)
            m_req, _ = _get_threat_intel_metrics()
            if m_req: m_req.labels(provider='virustotal', status='timeout').inc()
            return result
        except Exception as e:
            logger.error("VT API error", extra={"event": "vt_error", "error": str(e)})
            result = {"status": "error", "risk_modifier": 0, "message": str(e)}
            cache_service.set_vt_result(url, result, ttl_fail)
            m_req, _ = _get_threat_intel_metrics()
            if m_req: m_req.labels(provider='virustotal', status='error').inc()
            return result

    def check_google_safe_browsing(self, url: str, ttl_success: int = 3600, ttl_fail: int = 300) -> dict:
        """Check URL against Google Safe Browsing v4. Uses Redis cache."""
        from app.services.cache_service import cache_service
        from flask import current_app

        try:
            ttl_success = current_app.config.get('CACHE_TTL_GSB',      ttl_success)
            ttl_fail    = current_app.config.get('CACHE_TTL_API_FAIL',  ttl_fail)
        except RuntimeError:
            pass

        # ── Cache check ───────────────────────────────────────────────────────
        cached = cache_service.get_gsb_result(url)
        if cached:
            logger.info("GSB cache hit", extra={"event": "cache_hit", "layer": "gsb"})
            return cached

        if not self.gsb_api_key or 'your_gsb' in str(self.gsb_api_key):
            return {"status": "skipped", "reason": "No API key", "risk_modifier": 0}

        endpoint = (
            f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={self.gsb_api_key}"
        )
        payload = {
            "client": {"clientId": "sha-phishing-detector", "clientVersion": "2.0.0"},
            "threatInfo": {
                "threatTypes":      ["MALWARE", "SOCIAL_ENGINEERING",
                                     "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
                "platformTypes":    ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries":    [{"url": url}]
            }
        }

        gsb_start = time.time()
        try:
            response = requests.post(endpoint, json=payload, timeout=self.gsb_timeout)
            gsb_latency = round(time.time() - gsb_start, 3)
            logger.info(
                "GSB API response",
                extra={"event": "gsb_response", "status": response.status_code,
                       "latency_s": gsb_latency}
            )

            if response.status_code == 200:
                data = response.json()
                if 'matches' in data and len(data['matches']) > 0:
                    result = {
                        "status":      "success",
                        "is_threat":   True,
                        "threat_type": data['matches'][0]['threatType'],
                        "risk_modifier": 80,
                        "latency_s":   gsb_latency,
                    }
                else:
                    result = {"status": "success", "is_threat": False,
                              "risk_modifier": 0, "latency_s": gsb_latency}

                cache_service.set_gsb_result(url, result, ttl_success)
                return result

            elif response.status_code in (400, 401, 403):
                # Invalid or missing API key — disable GSB for this process
                logger.warning(f"GSB API key invalid (HTTP {response.status_code}). Disabling GSB checks.")
                self.gsb_api_key = None
                return {"status": "skipped", "reason": "Invalid API key", "risk_modifier": 0}

            else:
                result = {"status": "error", "message": f"GSB HTTP {response.status_code}",
                          "risk_modifier": 0}
                cache_service.set_gsb_result(url, result, ttl_fail)
                return result

        except requests.Timeout:
            logger.warning("GSB API timeout", extra={"event": "gsb_timeout"})
            result = {"status": "timeout", "risk_modifier": 0, "message": "GSB API timed out"}
            cache_service.set_gsb_result(url, result, ttl_fail)
            return result
        except Exception as e:
            logger.error("GSB API error", extra={"event": "gsb_error", "error": str(e)})
            result = {"status": "error", "risk_modifier": 0, "message": str(e)}
            cache_service.set_gsb_result(url, result, ttl_fail)
            return result

    def gather_intelligence(self, url: str) -> dict:
        """Run all intelligence sources concurrently and return a summary report."""
        import concurrent.futures

        # VirusTotal and GSB are fully independent — run them in parallel.
        # Previously sequential: worst case = vt_timeout + gsb_timeout = 15 s.
        # Now concurrent:        worst case = max(vt_timeout, gsb_timeout) = 10 s.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f_vt  = ex.submit(self.check_virustotal, url)
            f_gsb = ex.submit(self.check_google_safe_browsing, url)

            try:
                vt_result = f_vt.result(timeout=self.vt_timeout + 1)
            except Exception as e:
                logger.warning(f"VirusTotal future failed: {e}")
                vt_result = {"status": "error", "risk_modifier": 0}

            try:
                gsb_result = f_gsb.result(timeout=self.gsb_timeout + 1)
            except Exception as e:
                logger.warning(f"Google Safe Browsing future failed: {e}")
                gsb_result = {"status": "error", "risk_modifier": 0}

        intel_report = {
            "virustotal":           vt_result,
            "google_safe_browsing": gsb_result,
        }

        total = 0
        if intel_report['virustotal'].get('status') == 'success':
            total += intel_report['virustotal'].get('risk_modifier', 0)
        if intel_report['google_safe_browsing'].get('status') == 'success':
            total += intel_report['google_safe_browsing'].get('risk_modifier', 0)

        intel_report['total_risk_modifier'] = min(total, 100)
        return intel_report


intel_manager = ThreatIntelManager()

# QA FIX: Handle VT Queued Status
# Ensure the intel parser checks for status == "queued" to avoid false negatives.
