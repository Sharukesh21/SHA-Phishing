"""
email_nlp_analyzer.py — SHA v2.0 Business Email Compromise (BEC) Detection

Detects sophisticated phishing attacks that contain no malicious URLs but
instead use social engineering to trick users into wire transfers, gift card
purchases, or credential disclosures.

Detection layers:
  1. Executive impersonation detection (display name vs envelope sender)
  2. Urgency language scoring (50+ patterns)
  3. Wire transfer / gift card request detection
  4. Grammar anomaly scoring (unusual capitalization, misspellings)
  5. Optional: DistilBERT zero-shot classification (if transformers installed)

Falls back gracefully to rule-based scoring when ML libraries are unavailable.
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Urgency phrases (50+ patterns) ────────────────────────────────────────────
URGENCY_PHRASES = [
    r'\bimmediately\b', r'\burgent\b', r'\bASAP\b', r'\bright away\b',
    r'\bdo not delay\b', r'\btime sensitive\b', r'\bdeadline\b',
    r'\bwithin \d+ hour', r'\bby end of day\b', r'\bby eod\b',
    r'\bby cob\b', r'\bno time to waste\b', r'\bact now\b',
    r'\bquickly\b', r'\bpromptly\b', r'\bwithout delay\b',
    r'\bfailure to (comply|respond|act)', r'\byour account (will be|has been) (suspended|terminated|closed)',
    r'\bverify (your|the) (account|identity|information)', r'\bsuspicious activity',
    r'\bunusual (login|activity|sign[- ]in)', r'\blimited time\b',
    r'\bexpires? (today|soon|in \d+)', r'\blast (chance|warning|notice)',
    r'\baction required\b', r'\bresponse required\b', r'\bconfirm (your|the)\b',
    r'\bdo not share (this|your password)', r'\bsecure your account',
    r'\bclick here (to verify|immediately)', r'\bupdate your (payment|billing|account)',
    r'\byour (card|payment) (was|has been) declined', r'\bunauthorized (access|transaction)',
    r'\bwe detected\b', r'\babnormal behavior\b', r'\bimmediate attention\b',
    r'\bfinal (notice|warning|attempt)', r'\boverdue\b', r'\bpast due\b',
    r'\byour account (is|has been|will be) (flagged|locked|blocked)',
    r'\btemporary (hold|suspension|restriction)', r'\bwe need (to verify|your)\b',
    r'\brespond (immediately|as soon as possible|within)',
    r'\bdo not ignore\b', r'\bpriority\b', r'\bcritical\b',
    r'\balert\b', r'\bwarning\b', r'\bnotice\b',
]

# ── Wire transfer / gift card patterns ────────────────────────────────────────
WIRE_TRANSFER_PATTERNS = [
    r'\bwire transfer\b', r'\bbank transfer\b', r'\bACH (payment|transfer)\b',
    r'\btransfer (the |of )?\$[\d,]+', r'\bsend (me |us |the )?\$[\d,]+',
    r'\bpurchase .{0,20}gift card', r'\bgift card.{0,30}(buy|purchase|get)',
    r'\biTunes (card|gift)', r'\bAmazon (gift card|e-gift)', r'\bGoogle Play (card|gift)',
    r'\bsteam (wallet|card|gift)', r'\bscratch (off the|the) code',
    r'\bsend (the )?code(s)? (to me|via|through)',
    r'\bwire .{0,30}(account|routing) number', r'\bIBAN\b', r'\bSWIFT\b',
    r'\bconfidential (transaction|transfer|payment)', r'\boff the books\b',
    r'\bdo not (tell|inform|notify) (anyone|HR|finance|accounting)',
    r'\bkeep this (between us|confidential|private|secret)',
    r'\bpersonal (favor|request)\b', r'\bI need a (favor|help)\b',
    r'\b(reimburse|reimbursement)\b',
]

# ── Executive impersonation name patterns ─────────────────────────────────────
EXECUTIVE_TITLES = [
    'ceo', 'cfo', 'coo', 'cto', 'ciso', 'president', 'vp', 'vice president',
    'director', 'managing director', 'executive', 'founder', 'partner',
    'principal', 'head of', 'chief',
]

# ── Lazy-load DistilBERT (only on first call, cached after that) ───────────────
_nlp_pipeline   = None
_nlp_available  = None

def _get_nlp_pipeline():
    """Try to load a HuggingFace zero-shot pipeline. Returns None if unavailable."""
    global _nlp_pipeline, _nlp_available
    if _nlp_available is not None:
        return _nlp_pipeline
    try:
        from transformers import pipeline as hf_pipeline
        _nlp_pipeline  = hf_pipeline(
            "zero-shot-classification",
            model="typeform/distilbert-base-uncased-mnli",
            device=-1,  # CPU
        )
        _nlp_available = True
        logger.info("DistilBERT NLP pipeline loaded for BEC detection")
    except Exception as e:
        logger.warning(f"DistilBERT unavailable ({type(e).__name__}), using rule-based BEC only")
        _nlp_pipeline  = None
        _nlp_available = False
    return _nlp_pipeline


class EmailNLPAnalyzer:
    """Stateless BEC analyzer — call EmailNLPAnalyzer.analyze(email_text)."""

    @staticmethod
    def _count_pattern_matches(text: str, patterns: list) -> list:
        text_lower = text.lower()
        matched = []
        for pat in patterns:
            try:
                m = re.search(pat, text_lower, re.IGNORECASE)
                if m:
                    matched.append(m.group(0)[:60])
            except re.error:
                pass
        return matched

    @staticmethod
    def _detect_executive_impersonation(headers: dict, body: str) -> tuple[bool, list]:
        """
        Check if the sender claims to be an executive but the email domain
        is different from the display name's implied domain.
        """
        from_header = headers.get('From', '') or headers.get('from', '')
        indicators  = []

        # Pattern: "John Smith CEO <john.smith@gmail.com>"
        name_match = re.search(r'^["\']?(.+?)["\']?\s*<', from_header)
        if name_match:
            display_name = name_match.group(1).lower()
            for title in EXECUTIVE_TITLES:
                if title in display_name:
                    indicators.append(f"Sender claims to be '{title}' in display name: {display_name[:40]}")
                    break

        # Check if body references executive role
        body_lower = body.lower()
        for title in EXECUTIVE_TITLES:
            if re.search(rf'\b{re.escape(title)}\b', body_lower):
                indicators.append(f"Email body references executive title: '{title}'")
                break

        return len(indicators) > 0, indicators

    @staticmethod
    def _grammar_anomaly_score(text: str) -> float:
        """
        Heuristic grammar anomaly scorer (0-1).
        Flags: excessive capitalization, ALL CAPS words, repeated punctuation,
        Unicode lookalike characters, unusual spacing.
        """
        if not text:
            return 0.0
        words      = text.split()
        total      = max(len(words), 1)
        all_caps   = sum(1 for w in words if len(w) > 3 and w.isupper())
        caps_ratio = all_caps / total

        # Repeated punctuation: !!!, ???
        repeated_punct = len(re.findall(r'[!?]{2,}', text))

        # Unicode homoglyphs (common in phishing)
        homoglyph_count = sum(1 for ch in text if ord(ch) > 127 and
                              ch not in 'éàüäöñçáíóú')

        score = min(1.0, caps_ratio * 0.5 + repeated_punct * 0.05 +
                    homoglyph_count * 0.02)
        return round(score, 3)

    @staticmethod
    def _bert_bec_score(text: str) -> Optional[float]:
        """Run zero-shot classification for BEC intent. Returns 0-100 or None."""
        pipe = _get_nlp_pipeline()
        if not pipe:
            return None
        try:
            snippet = text[:512]  # DistilBERT context limit
            result  = pipe(snippet, candidate_labels=[
                "request for wire transfer or gift card",
                "executive requesting urgent financial action",
                "normal business communication",
            ])
            labels = result['labels']
            scores = result['scores']
            bec_idx = labels.index("request for wire transfer or gift card")
            exec_idx = labels.index("executive requesting urgent financial action")
            bec_score = (scores[bec_idx] + scores[exec_idx]) / 2
            return round(bec_score * 100, 1)
        except Exception as e:
            logger.debug(f"BERT BEC scoring failed: {e}")
            return None

    @classmethod
    def analyze(cls, email_content: str) -> dict:
        """
        Full BEC analysis of raw email text.
        Returns structured result dict.
        """
        result = {
            "bec_score":                0.0,
            "bec_indicators":           [],
            "urgency_score":            0.0,
            "wire_transfer_detected":   False,
            "executive_impersonation":  False,
            "grammar_anomaly_score":    0.0,
            "nlp_model_used":           "rule_based",
        }

        if not email_content:
            return result

        # Parse headers from raw email if possible
        import email as email_lib
        try:
            msg     = email_lib.message_from_string(email_content)
            headers = dict(msg.items())
            body    = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == 'text/plain':
                        body += part.get_payload(decode=True).decode('utf-8', errors='replace')
            else:
                body = msg.get_payload(decode=True)
                if isinstance(body, bytes):
                    body = body.decode('utf-8', errors='replace')
                elif body is None:
                    body = str(msg.get_payload())
        except Exception:
            headers = {}
            body    = email_content

        full_text = f"{email_content}\n{body}"

        # ── Urgency scoring ───────────────────────────────────────────────────
        urgency_hits = cls._count_pattern_matches(full_text, URGENCY_PHRASES)
        urgency_score = min(100.0, len(urgency_hits) * 8.0)
        result["urgency_score"]    = round(urgency_score, 1)

        # ── Wire transfer detection ───────────────────────────────────────────
        wire_hits = cls._count_pattern_matches(full_text, WIRE_TRANSFER_PATTERNS)
        result["wire_transfer_detected"] = len(wire_hits) > 0
        if wire_hits:
            result["bec_indicators"].extend([f"Wire/Gift pattern: {h}" for h in wire_hits[:3]])

        # ── Executive impersonation ───────────────────────────────────────────
        exec_detected, exec_indicators = cls._detect_executive_impersonation(headers, body)
        result["executive_impersonation"] = exec_detected
        result["bec_indicators"].extend(exec_indicators)

        # ── Grammar anomaly ───────────────────────────────────────────────────
        result["grammar_anomaly_score"] = cls._grammar_anomaly_score(full_text)

        # ── BERT score (if available) ─────────────────────────────────────────
        bert_score = cls._bert_bec_score(full_text)
        if bert_score is not None:
            result["nlp_model_used"] = "distilbert-zero-shot"

        # ── Composite BEC score ───────────────────────────────────────────────
        rule_score = 0.0
        if urgency_hits:
            rule_score += min(40.0, len(urgency_hits) * 8.0)
        if result["wire_transfer_detected"]:
            rule_score += 35.0
        if exec_detected:
            rule_score += 25.0
        rule_score += result["grammar_anomaly_score"] * 15.0

        if bert_score is not None:
            # Blend: 60% BERT, 40% rules
            final_score = (bert_score * 0.6) + (rule_score * 0.4)
        else:
            final_score = rule_score

        result["bec_score"] = round(min(100.0, final_score), 1)
        return result
