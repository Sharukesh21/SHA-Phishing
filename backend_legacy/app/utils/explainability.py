import math

def build_url_explanation(status, ml_risk_score, ml_result, features, intel_report, sim_report, visual_report, sim_penalty, visual_penalty, risk_score, confidence):
    evidence = []
    
    # 1. Threat Intel
    if intel_report.get('total_risk_modifier', 0) > 0:
        evidence.append({
            "category": "THREAT_INTELLIGENCE",
            "signal": "reputation_flag",
            "description": "Known malicious reputation detected by threat intelligence providers.",
            "severity": "CRITICAL",
            "source": "intel_manager"
        })
        
    # 2. Visual Spoofing
    if visual_penalty > 0:
        brand = visual_report.get('brand_match', 'unknown brand')
        evidence.append({
            "category": "BRAND_IMPERSONATION",
            "signal": "visual_spoofing",
            "description": f"Visual spoofing detected: interface closely matches {brand}.",
            "severity": "HIGH",
            "source": "visual_scan"
        })
        
    # 3. DOM Similarity
    if sim_penalty > 0:
        sim_score = sim_report.get('similarity_score', 0)
        evidence.append({
            "category": "CONTENT",
            "signal": "dom_similarity",
            "description": f"DOM structure matches known phishing templates (similarity: {sim_score}%).",
            "severity": "HIGH",
            "source": "similarity_engine"
        })

    # 4. ML Model / Heuristics
    ml_source = ml_result.get("source", "model")
    if ml_risk_score > 75:
        evidence.append({
            "category": "ML",
            "signal": "high_model_risk",
            "description": "Machine learning model classified the structural features as highly suspicious.",
            "severity": "HIGH",
            "source": ml_source
        })
    elif ml_risk_score > 40:
        evidence.append({
            "category": "ML",
            "signal": "medium_model_risk",
            "description": "Machine learning model detected suspicious structural features.",
            "severity": "MEDIUM",
            "source": ml_source
        })

    # Heuristic specific details from feature dictionary if available:
    has_ip = features.get('has_ip', False)
    if has_ip:
        evidence.append({
            "category": "URL_STRUCTURE",
            "signal": "ip_hostname",
            "description": "The URL uses an IP address instead of a conventional domain name.",
            "severity": "HIGH",
            "source": "feature_extractor"
        })

    sus_words = features.get('suspicious_words_count', 0)
    if sus_words > 0:
        evidence.append({
            "category": "URL_STRUCTURE",
            "signal": "suspicious_words",
            "description": f"URL contains {sus_words} suspicious keywords commonly used in phishing.",
            "severity": "MEDIUM",
            "source": "feature_extractor"
        })

    if not features.get('is_https', True):
        evidence.append({
            "category": "NETWORK",
            "signal": "unencrypted_http",
            "description": "The URL uses unencrypted HTTP.",
            "severity": "LOW",
            "source": "feature_extractor"
        })

    if features.get('url_length', 0) > 75:
        evidence.append({
            "category": "URL_STRUCTURE",
            "signal": "excessive_length",
            "description": "The URL is unusually long, which can be used to obfuscate its true destination.",
            "severity": "LOW",
            "source": "feature_extractor"
        })
        
    if not evidence and status == "safe":
        evidence.append({
            "category": "INFO",
            "signal": "no_threat_found",
            "description": "No suspicious indicators were found during analysis.",
            "severity": "INFO",
            "source": "system"
        })
        
    return {
        "summary": f"The URL was classified as {status.upper()}.",
        "evidence": evidence,
        "sources": list(set(e["source"] for e in evidence)),
        "model_confidence": round(confidence, 1)
    }

def build_email_explanation(status, risk_score, ml_result, features):
    evidence = []
    ml_source = ml_result.get("source", "model")
    
    if risk_score > 75:
        evidence.append({
            "category": "ML",
            "signal": "high_model_risk",
            "description": "Email content was classified as highly suspicious phishing attempt.",
            "severity": "HIGH",
            "source": ml_source
        })
    elif risk_score > 35:
        evidence.append({
            "category": "ML",
            "signal": "medium_model_risk",
            "description": "Email content contains suspicious indicators.",
            "severity": "MEDIUM",
            "source": ml_source
        })
        
    if features.get('has_suspicious_links', False):
        evidence.append({
            "category": "CONTENT",
            "signal": "suspicious_links",
            "description": "The email contains known suspicious or obscured links.",
            "severity": "HIGH",
            "source": "feature_extractor"
        })
        
    if features.get('urgent_language', False):
        evidence.append({
            "category": "CONTENT",
            "signal": "urgent_language",
            "description": "The email uses manipulative urgency or threat language.",
            "severity": "MEDIUM",
            "source": "feature_extractor"
        })
        
    if features.get('sender_mismatch', False):
        evidence.append({
            "category": "EMAIL",
            "signal": "sender_mismatch",
            "description": "The visible sender name does not match the underlying email address.",
            "severity": "HIGH",
            "source": "feature_extractor"
        })
        
    if not evidence and status == "safe":
        evidence.append({
            "category": "INFO",
            "signal": "no_threat_found",
            "description": "No suspicious indicators were found in the email.",
            "severity": "INFO",
            "source": "system"
        })
        
    return {
        "summary": f"The email was classified as {status.upper()}.",
        "evidence": evidence,
        "sources": list(set(e["source"] for e in evidence)),
        "model_confidence": round(min(100.0, max(0.0, risk_score + (15 if status == 'phishing' else 0))), 1) if status != 'safe' else 90.0
    }
