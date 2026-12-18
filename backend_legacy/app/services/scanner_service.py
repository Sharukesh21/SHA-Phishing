"""
scanner_service.py — Core scanning logic for SHA Phishing Detection System.

ML Prediction priority:
  1. FastAPI ML microservice (ML_SERVICE_URL, default localhost:8000) — preferred
  2. Inline local fallback — loads .pkl from app/ml/saved_models/ directly in Flask

This ensures scanning ALWAYS works even without Redis / Celery / ML microservice running.
All imports are internal to the backend package — no cross-package dependencies.
"""
import os
import logging
import threading
import requests
import math
import concurrent.futures
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from flask import current_app

from app import db
from app.models.scan import Scan

logger = logging.getLogger(__name__)



def _predict_url_local(url: str) -> dict:
    """Run URL risk prediction using the validated local model registry."""
    from app.feature_extractors.url_features import URLFeatureExtractor
    from app.ml.inference.predictor import predictor
    
    feature_dict = URLFeatureExtractor.extract_features(url)
    if not feature_dict:
        raise ValueError(f"Could not extract features from URL: {url!r}")

    risk_score, model_version, source = predictor.predict_url(feature_dict)

    return {
        "risk_score":         risk_score,
        "features":           feature_dict,
        "features_extracted": len(feature_dict),
        "source":             source,
        "model_version":      model_version,
    }


def _predict_email_local(content: str) -> dict:
    """Run email risk prediction using local model or rule-based heuristic."""
    from app.feature_extractors.email_features import EmailFeatureExtractor
    from app.ml.inference.predictor import predictor
    
    features = EmailFeatureExtractor.extract_features(content)
    
    risk_score, model_version, source = predictor.predict_email(features)
    
    status = "safe"
    if risk_score > 75:
        status = "phishing"
    elif risk_score > 35:
        status = "suspicious"

    return {
        "risk_score":         risk_score,
        "status":             status,
        "features":           features,
        "features_extracted": len(features),
        "source":             source,
        "model_version":      model_version,
    }


# ── HTTP session for ML microservice ──────────────────────────────────────────

def _get_ml_session():
    session = requests.Session()
    # Single retry only — we want fast failover to local model
    retries = Retry(total=1, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('http://', HTTPAdapter(max_retries=retries))
    session.mount('https://', HTTPAdapter(max_retries=retries))
    return session


# ── Main Service Class ─────────────────────────────────────────────────────────

class ScannerService:

    @staticmethod
    def _call_ml_service(endpoint: str, payload: dict):
        """
        Try the FastAPI ML microservice.
        Returns None immediately if unreachable — callers use local model fallback.
        """
        # Unit-test mock — deterministic, no network calls
        if current_app.config.get('TESTING'):
            if endpoint == "/predict/url":
                url   = payload.get('url', '')
                score = 99.0 if any(w in url for w in ['evil', 'fake', 'phish', 'verify', 'login-']) else 10.0
                return {"risk_score": score, "features": {}, "features_extracted": 15, "source": "mock"}
            if endpoint == "/predict/email":
                score  = 60.0 if "URGENT" in payload.get('content', '') else 10.0
                status = "suspicious" if score > 50 else "safe"
                return {"risk_score": score, "status": status, "features": {}, "features_extracted": 5, "source": "mock"}

        ml_url = f"{current_app.config.get('ML_SERVICE_URL', 'http://localhost:8000')}{endpoint}"
        try:
            # Use a very short connect timeout (0.3s) — localhost either responds instantly
            # or isn't running. Read timeout is longer to allow inference to complete.
            resp = _get_ml_session().post(ml_url, json=payload, timeout=(0.3, 15.0))
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            logger.warning(f"ML microservice unreachable ({type(e).__name__}). Switching to local model.")
            return None

    # ── URL Scan ──────────────────────────────────────────────────────────────

    @staticmethod
    def scan_url(url: str, user_id=None):
        import time
        from app.utils.metrics import SHA_SCANS_TOTAL, SHA_SCAN_FAILURES, SHA_SCAN_DURATION
        start_time = time.time()

        # ── Fix 2: ML runs concurrently with all 4 sub-scans ──────────────────
        # Previously: ML call blocked sequentially BEFORE the ThreadPoolExecutor,
        # so sub-scans couldn't start until ML finished (up to 15s wasted).
        # Now: all 5 futures launch simultaneously; wall-clock time = slowest
        # single task instead of ML + slowest sub-scan.

        def run_ml():
            try:
                result = ScannerService._call_ml_service("/predict/url", {"url": url})
                if result is None:
                    result = _predict_url_local(url)   # local .pkl fallback
                return result
            except Exception as e:
                logger.warning(f"run_ml failed: {e}")
                return None   # handled after executor exits

        def run_intel():
            try:
                from app.threat_intelligence.intel_manager import intel_manager
                return intel_manager.gather_intelligence(url)
            except Exception as e:
                logger.warning(f"Threat intel failed: {e}")
                return {"total_risk_modifier": 0}

        def run_sim():
            try:
                from app.similarity_engine.dom_similarity import similarity_engine
                sim_report = similarity_engine.analyze_dom(url)
                sim_penalty = sim_report.get('similarity_score', 0) if sim_report.get('status') == 'success' else 0
                return sim_report, (sim_penalty if sim_penalty > 60 else 0)
            except Exception as e:
                logger.warning(f"Similarity engine failed: {e}")
                return {}, 0

        def run_visual():
            """v2.0: Dispatch to dedicated sha.visual Celery queue when available."""
            try:
                # Import lazily at call time — avoids circular import at module load.
                # scanner.py imports scanner_service.py; importing scanner inside a
                # function body (not at module level) is safe.
                import importlib
                _scanner_mod = importlib.import_module('app.api.scanner')
                celery_ok = _scanner_mod._celery_available()
                if celery_ok:
                    from celery import current_app as celery_current
                    vtask = celery_current.send_task(
                        'tasks.visual_scan', args=[url], queue='sha.visual'
                    )
                    visual_report = vtask.get(timeout=15)
                else:
                    from app.services.visual_scan_service import VisualScanService
                    visual_report = VisualScanService.analyze(url)
                visual_penalty = 35.0 if visual_report.get('status') == 'spoofing_detected' else 0
                return visual_report, visual_penalty
            except Exception as e:
                logger.warning(f"Visual scan failed: {e}")
                return {"status": "skipped", "message": str(e)}, 0

        def run_js_sandbox():
            """v2.0: Dynamic JavaScript execution sandbox."""
            try:
                from app.sandbox.js_sandbox import JSSandbox
                js_report  = JSSandbox.analyze(url)
                js_penalty = js_report.get('risk_modifier', 0)
                return js_report, js_penalty
            except Exception as e:
                logger.warning(f"JS sandbox failed: {e}")
                return {"engine": "skipped", "js_behaviors": [],
                        "risk_modifier": 0, "credential_harvest_detected": False,
                        "obfuscation_score": 0.0}, 0

        # ── Fix 3: Collect results via as_completed() ─────────────────────────
        # Previously: .result(timeout=10) then .result(timeout=10) then … called
        # sequentially. If intel hit its 10 s cap, the clock didn't start on
        # sim until after — stacking up to 10+10+20+22 = 62 s worst case.
        # Now: as_completed() waits only as long as the SLOWEST single task.
        # Each future has its own wall-clock deadline via the TASK_TIMEOUTS map.
        # Wall-clock worst case = max(10, 10, 20, 22) = 22 s (js_sandbox).

        TASK_TIMEOUTS = {
            'ml':     3,    # local model = <50ms; microservice connect = 0.3s; total << 1s
            'intel':  6,    # VT+GSB concurrent: each capped at 5s read timeout; no keys = instant
            'sim':    7,    # safe_get has (5,10) timeout; DOM parse is fast
            'visual': 8,    # Playwright goto = 6s internally; startup + screenshot ≤ 8s
            'js':     8,    # Playwright goto = 7s internally; startup + analysis ≤ 8s
        }
        GLOBAL_DEADLINE = 10  # Hard ceiling — response ALWAYS returns within 10s

        ml_result     = None
        intel_report  = {"total_risk_modifier": 0}
        sim_report    = {}
        sim_penalty   = 0
        visual_report = {"status": "skipped"}
        visual_penalty= 0
        js_report     = {"engine": "skipped", "js_behaviors": [], "risk_modifier": 0,
                         "credential_harvest_detected": False, "obfuscation_score": 0.0}
        js_penalty    = 0

        deadline = time.monotonic() + GLOBAL_DEADLINE

        # Use explicit shutdown(wait=False) — do NOT use 'with' context manager.
        # 'with ThreadPoolExecutor' calls shutdown(wait=True) on __exit__, which
        # blocks until every thread finishes — including Playwright browsers that
        # take 10-25 s to start. This was causing 40+ s scans even after our
        # as_completed() ceiling fired. With wait=False, lingering threads finish
        # in the background while the HTTP response is returned immediately.
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=5)
        try:
            futures = {
                executor.submit(run_ml):         'ml',
                executor.submit(run_intel):      'intel',
                executor.submit(run_sim):        'sim',
                executor.submit(run_visual):     'visual',
                executor.submit(run_js_sandbox): 'js',
            }

            try:
                for future in concurrent.futures.as_completed(futures, timeout=GLOBAL_DEADLINE):
                    name = futures[future]
                    remaining = max(0.0, deadline - time.monotonic())
                    try:
                        value = future.result(timeout=min(TASK_TIMEOUTS[name], remaining))
                        if name == 'ml':
                            ml_result = value
                        elif name == 'intel':
                            intel_report = value
                        elif name == 'sim':
                            sim_report, sim_penalty = value
                        elif name == 'visual':
                            visual_report, visual_penalty = value
                        elif name == 'js':
                            js_report, js_penalty = value
                    except concurrent.futures.TimeoutError:
                        logger.warning(f"{name} sub-scan timed out after {TASK_TIMEOUTS[name]}s — skipping")
                    except Exception as e:
                        logger.warning(f"{name} sub-scan raised an error — skipping: {e}")
            except concurrent.futures.TimeoutError:
                # Global 23 s ceiling hit — some futures are still running.
                # Use whatever results were collected so far; safe defaults are
                # already set above. Futures in-flight continue in daemon threads
                # but their results are discarded.
                logger.warning(
                    "Global scan deadline (23 s) exceeded — returning partial results",
                    extra={"event": "scan_global_timeout", "url_len": len(url)}
                )
        finally:
            # CRITICAL: wait=False — don't block on Playwright threads still running.
            # Chromium startup alone takes 5-15 s. Without this, the response is
            # held until every browser finishes even after our deadline fires.
            executor.shutdown(wait=False)

        # ML is the only required result — fail fast if both paths failed
        if ml_result is None:
            try:
                ml_result = _predict_url_local(url)
            except Exception as e:
                logger.error(f"Local URL prediction error: {e}")
                SHA_SCAN_FAILURES.labels(scan_type='url', error_type='local_prediction_error').inc()
                return {"error": f"Scan error: {e}"}, 500

        ml_risk_score = float(ml_result.get("risk_score", 0.0))
        features      = ml_result.get("features", {})

        # 5. Combine scores: ML + threat intel + DOM similarity + visual CV + JS sandbox
        risk_score = min(
            ml_risk_score
            + intel_report.get('total_risk_modifier', 0)
            + sim_penalty
            + visual_penalty
            + js_penalty,
            100.0
        )
        if math.isnan(risk_score):
            risk_score = 0.0



        status = "safe"
        if risk_score > 75:
            status = "phishing"
        elif risk_score > 40:
            status = "suspicious"

        # Explainable AI: Build structured evidence explanation
        from app.utils.explainability import build_url_explanation
        explanation = build_url_explanation(
            status=status,
            ml_risk_score=ml_risk_score,
            ml_result=ml_result,
            features=features,
            intel_report=intel_report,
            sim_report=sim_report,
            visual_report=visual_report,
            sim_penalty=sim_penalty,
            visual_penalty=visual_penalty,
            risk_score=risk_score,
            confidence=min(100.0, 50.0 + (risk_score * 0.3) + 20.0) if status != 'safe' else 90.0
        )
        
        confidence = explanation["model_confidence"]
        
        # Determine threat category
        threat_category = "unknown"
        if js_report.get('credential_harvest_detected'):
            threat_category = "credential_harvesting"
        elif sim_penalty > 0 or visual_penalty > 0:
            threat_category = "brand_impersonation"
        elif status == "phishing":
            threat_category = "credential_phishing"

        # 6. Persist (user-scoped — no cross-user leakage)
        from app.models.user import User
        user = db.session.get(User, user_id) if user_id else None
        org_id = user.organization_id if user else None

        scan = Scan(
            user_id   = user_id,
            organization_id = org_id,
            target    = url,
            scan_type = 'url',
            risk_score= risk_score,
            status    = status,
            details   = {
                "ml_score":          ml_risk_score,
                "ml_source":         ml_result.get("source", "microservice"),
                "features":          features,
                "threat_intel":      intel_report,
                "similarity_engine": sim_report,
                "explanation":       explanation,
                "confidence":        confidence,
                "threat_category":   threat_category,
                "model_version":     ml_result.get("model_version"),
                "js_sandbox":        {
                    "engine":                   js_report.get("engine"),
                    "credential_harvest":        js_report.get("credential_harvest_detected", False),
                    "obfuscation_score":         js_report.get("obfuscation_score", 0.0),
                    "behaviors":                 js_report.get("js_behaviors", [])[:10],
                    "risk_modifier":             js_penalty,
                },
                "visual_scan":       {
                    "status":           visual_report.get("status"),
                    "brand_match":      visual_report.get("brand_match"),

                    "similarity_score": visual_report.get("similarity_score"),
                    "is_trusted":       visual_report.get("is_trusted_domain"),
                    "message":          visual_report.get("message"),
                    # Store screenshot as b64 for display in dashboard
                    "screenshot_b64":   visual_report.get("screenshot_b64"),
                },
            }
        )
        db.session.add(scan)
        db.session.commit()

        # 6B. Operations: Create Incident (Phase 9)
        if org_id and status in ('phishing', 'suspicious'):
            try:
                from app.services.incident_service import IncidentService
                IncidentService.create_incident_from_scan(scan.id)
            except Exception as e:
                logger.error(f"Failed to create incident from scan {scan.id}: {e}")

        # 7. Dispatch SIEM Webhook (Phase 10B)
        if org_id:
            from app.services.siem_service import SiemService
            event_type = f"scan.{status}"  # e.g., 'scan.phishing', 'scan.suspicious', 'scan.safe'
            SiemService.dispatch_event(org_id, event_type, {
                "scan_id": scan.id,
                "target": url,
                "type": "url",
                "risk_score": risk_score,
                "status": status,
                "user_id": user_id
            })

        # Record Operational Metrics (Phase 11)
        duration = time.time() - start_time
        SHA_SCAN_DURATION.labels(scan_type='url').observe(duration)
        SHA_SCANS_TOTAL.labels(scan_type='url', status=status, ml_source=ml_result.get("source", "microservice")).inc()

        return {
            "message": "URL Scan complete",
            "scan_id": scan.id,
            "result":  {
                "risk_score":         risk_score,
                "status":             status,
                "confidence":         confidence,
                "explanation":        explanation,
                "threat_category":    threat_category,
                "ml_source":          ml_result.get("source", "microservice"),
                "model_version":      ml_result.get("model_version"),
                "features_extracted": ml_result.get("features_extracted", 0),
                "cache_hit":          False,   # True only when served from cache (see cache_service)
                "visual_scan":        {
                    "status":           visual_report.get("status"),
                    "brand_match":      visual_report.get("brand_match"),
                    "similarity_score": visual_report.get("similarity_score"),
                    "is_trusted":       visual_report.get("is_trusted_domain"),
                    "message":          visual_report.get("message"),
                    "screenshot_b64":   visual_report.get("screenshot_b64"),
                },
            }
        }, 200

    # ── Email Scan ────────────────────────────────────────────────────────────

    @staticmethod
    def scan_email(content: str, user_id=None):
        import time
        from app.utils.metrics import SHA_SCANS_TOTAL, SHA_SCAN_FAILURES, SHA_SCAN_DURATION
        start_time = time.time()
        
        # 1. ML prediction (microservice → local fallback)
        ml_result = ScannerService._call_ml_service("/predict/email", {"content": content})
        if ml_result is None:
            try:
                ml_result = _predict_email_local(content)
            except Exception as e:
                logger.error(f"Local email prediction error: {e}")
                SHA_SCAN_FAILURES.labels(scan_type='email', error_type='local_prediction_error').inc()
                return {"error": f"Email scan error: {e}"}, 500

        risk_score = float(ml_result.get("risk_score", 0.0))
        if math.isnan(risk_score):
            risk_score = 0.0
        features   = ml_result.get("features", {})

        # Derive status if not provided by ML service
        status = ml_result.get("status") or (
            "phishing" if risk_score > 75 else
            "suspicious" if risk_score > 35 else
            "safe"
        )

        # ── V2.0: Deep Email Analysis (NLP & Crypto) ──────────────────────────
        # BEC and header validation are independent — run them concurrently.
        # Previously ran sequentially (BEC then header), stacking latency.
        bec_result    = {}
        bec_penalty   = 0.0
        header_result  = {}
        header_penalty = 0.0

        def run_bec():
            from app.services.nlp.email_nlp_analyzer import EmailNLPAnalyzer
            return EmailNLPAnalyzer.analyze(content)

        def run_header():
            from app.services.nlp.email_header_validator import EmailHeaderValidator
            return EmailHeaderValidator.validate(content)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f_bec    = ex.submit(run_bec)
            f_header = ex.submit(run_header)
            try:
                bec_result  = f_bec.result(timeout=10)
                bec_penalty = float(bec_result.get('bec_score', 0)) * 0.4
            except Exception as e:
                logger.warning(f"BEC analysis failed: {e}")
            try:
                header_result  = f_header.result(timeout=10)
                header_penalty = 30.0 if header_result.get('spoofed') else 0.0
            except Exception as e:
                logger.warning(f"Header validation failed: {e}")

        risk_score = min(risk_score + bec_penalty + header_penalty, 100.0)
        if risk_score > 75:
            status = "phishing"
        elif risk_score > 35:
            status = "suspicious"
        # ──────────────────────────────────────────────────────────────────────

        # Explainable AI: Build structured evidence explanation
        from app.utils.explainability import build_email_explanation
        explanation = build_email_explanation(status, risk_score, ml_result, features)
        confidence = explanation["model_confidence"]

        # 2. Persist (user-scoped)
        from app.models.user import User
        user = db.session.get(User, user_id) if user_id else None
        org_id = user.organization_id if user else None

        target_label = content.strip().replace('\n', ' ')[:120] or "Email Submission"
        scan = Scan(
            user_id   = user_id,
            organization_id = org_id,
            target    = target_label,
            scan_type = 'email',
            risk_score= risk_score,
            status    = status,
            details   = {
                "features":  features,
                "ml_source": ml_result.get("source", "microservice"),
                "model_version": ml_result.get("model_version"),
                "explanation": explanation,
                "confidence": confidence,
                "bec_analysis": bec_result,
                "header_validation": header_result
            }
        )
        db.session.add(scan)
        db.session.commit()

        # 2B. Operations: Create Incident (Phase 9)
        if org_id and status in ('phishing', 'suspicious'):
            try:
                from app.services.incident_service import IncidentService
                IncidentService.create_incident_from_scan(scan.id)
            except Exception as e:
                logger.error(f"Failed to create incident from email scan {scan.id}: {e}")

        # 3. Dispatch SIEM Webhook (Phase 10B)
        if org_id:
            from app.services.siem_service import SiemService
            event_type = f"scan.{status}"
            SiemService.dispatch_event(org_id, event_type, {
                "scan_id": scan.id,
                "target": target_label,
                "type": "email",
                "risk_score": risk_score,
                "status": status,
                "user_id": user_id
            })

        # Record Operational Metrics (Phase 11)
        duration = time.time() - start_time
        SHA_SCAN_DURATION.labels(scan_type='email').observe(duration)
        SHA_SCANS_TOTAL.labels(scan_type='email', status=status, ml_source=ml_result.get("source", "microservice")).inc()

        return {
            "message": "Email Scan complete",
            "scan_id": scan.id,
            "result":  {
                "risk_score":         risk_score,
                "status":             status,
                "confidence":         confidence,
                "explanation":        explanation,
                "ml_source":          ml_result.get("source", "microservice"),
                "model_version":      ml_result.get("model_version"),
                "features_extracted": ml_result.get("features_extracted", 0),
                "features":           features,
            }
        }, 200

