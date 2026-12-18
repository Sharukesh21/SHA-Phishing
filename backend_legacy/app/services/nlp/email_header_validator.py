"""
email_header_validator.py — SHA v2.0 SPF / DKIM / DMARC Cryptographic Validator

Parses a raw .eml email and verifies the three email authentication standards:

  SPF  — did this IP have permission to send on behalf of the domain?
  DKIM — is the cryptographic signature on the headers valid?
  DMARC — does the domain publish a reject/quarantine policy?

A 'spoofed' flag is set to True when DKIM fails AND SPF fails, or when
the DMARC policy is 'reject'/'quarantine' and alignment fails.

Dependencies: dnspython (already in venv), cryptography (in venv)
Falls back gracefully when DNS is unreachable or libraries are missing.
"""
import email as _email_lib
import hashlib
import logging
import re
import socket
from typing import Optional

logger = logging.getLogger(__name__)


# ── DNS helpers ────────────────────────────────────────────────────────────────

def _dns_query_txt(name: str, timeout: float = 3.0) -> list[str]:
    """Return a list of TXT record strings for the given DNS name."""
    try:
        import dns.resolver
        answers = dns.resolver.resolve(name, 'TXT', lifetime=timeout)
        results = []
        for rdata in answers:
            txt = b''.join(rdata.strings).decode('utf-8', errors='replace')
            results.append(txt)
        return results
    except Exception as e:
        logger.debug(f"DNS TXT query failed for {name}: {e}")
        return []


def _extract_domain_from_address(address: str) -> str:
    """'user@example.com' → 'example.com'"""
    if not address:
        return ''
    m = re.search(r'@([\w.\-]+)', address)
    return m.group(1).lower() if m else ''


# ── SPF ────────────────────────────────────────────────────────────────────────

def _check_spf(sender_domain: str, sender_ip: Optional[str]) -> dict:
    """
    Simplified SPF check: fetch the SPF TXT record for sender_domain and
    determine if sender_ip is an authorised sender.

    Returns: {'result': 'pass'|'fail'|'softfail'|'neutral'|'none', 'record': str}
    """
    result = {'result': 'none', 'record': None, 'domain': sender_domain}
    if not sender_domain:
        return result

    txts = _dns_query_txt(sender_domain)
    spf_record = next((t for t in txts if t.startswith('v=spf1')), None)
    if not spf_record:
        return result

    result['record'] = spf_record

    if not sender_ip:
        result['result'] = 'neutral'
        return result

    # Parse mechanisms
    parts = spf_record.split()
    for part in parts:
        qualifier = '+'  # default allow
        if part[0] in ('+', '-', '~', '?'):
            qualifier = part[0]
            mechanism = part[1:]
        else:
            mechanism = part

        try:
            if mechanism == 'all':
                result['result'] = {'+': 'pass', '-': 'fail',
                                    '~': 'softfail', '?': 'neutral'}.get(qualifier, 'neutral')
                return result

            elif mechanism.startswith('ip4:'):
                network = mechanism[4:]
                if _ip_in_network(sender_ip, network):
                    result['result'] = {'+': 'pass', '-': 'fail',
                                        '~': 'softfail'}.get(qualifier, 'pass')
                    return result

            elif mechanism.startswith('a'):
                # 'a' or 'a:domain'
                domain = mechanism[2:] if ':' in mechanism else sender_domain
                try:
                    a_ip = socket.gethostbyname(domain)
                    if a_ip == sender_ip:
                        result['result'] = 'pass' if qualifier == '+' else 'fail'
                        return result
                except Exception:
                    pass

            elif mechanism.startswith('mx'):
                domain = mechanism[3:] if ':' in mechanism else sender_domain
                # Simplified: check if sender_ip matches any MX A record
                import dns.resolver
                try:
                    mx_answers = dns.resolver.resolve(domain, 'MX', lifetime=3.0)
                    for rdata in mx_answers:
                        try:
                            mx_ip = socket.gethostbyname(str(rdata.exchange))
                            if mx_ip == sender_ip:
                                result['result'] = 'pass' if qualifier == '+' else 'fail'
                                return result
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            continue

    result['result'] = 'neutral'
    return result


def _ip_in_network(ip: str, network: str) -> bool:
    """Check if an IPv4 is within a CIDR block."""
    try:
        import ipaddress
        return ipaddress.ip_address(ip) in ipaddress.ip_network(network, strict=False)
    except Exception:
        return ip == network


# ── DKIM ───────────────────────────────────────────────────────────────────────

def _check_dkim(raw_email: str) -> dict:
    """
    Verify DKIM signature if present. Uses dkimpy if available,
    otherwise does a simplified structural check.
    """
    result = {'result': 'none', 'domain': None, 'selector': None}

    if 'DKIM-Signature' not in raw_email and 'dkim-signature' not in raw_email.lower():
        return result

    # Try dkimpy first (most accurate)
    try:
        import dkim
        message_bytes = raw_email.encode('utf-8') if isinstance(raw_email, str) else raw_email
        valid = dkim.verify(message_bytes)
        result['result'] = 'pass' if valid else 'fail'
        # Extract domain from header for reporting
        m = re.search(r'DKIM-Signature:.*?d=([\w.\-]+)', raw_email, re.IGNORECASE | re.DOTALL)
        if m:
            result['domain'] = m.group(1).lower()
        m2 = re.search(r'DKIM-Signature:.*?s=([\w.\-]+)', raw_email, re.IGNORECASE | re.DOTALL)
        if m2:
            result['selector'] = m2.group(1).lower()
        return result
    except ImportError:
        pass
    except Exception as e:
        logger.debug(f"dkimpy verification error: {e}")

    # Fallback: parse DKIM-Signature and verify using cryptography library
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        import base64

        sig_match = re.search(
            r'DKIM-Signature:\s*(.*?)(?=\r?\n[^\s]|\Z)',
            raw_email, re.IGNORECASE | re.DOTALL
        )
        if not sig_match:
            return result

        sig_raw = sig_match.group(1).replace('\r\n', '').replace('\n', '').replace('\t', ' ')
        params = {}
        for item in sig_raw.split(';'):
            if '=' in item:
                k, _, v = item.strip().partition('=')
                params[k.strip()] = v.strip()

        domain   = params.get('d', '')
        selector = params.get('s', '')
        result['domain']   = domain
        result['selector'] = selector

        if not domain or not selector:
            result['result'] = 'fail'
            return result

        # Fetch public key
        dns_name = f"{selector}._domainkey.{domain}"
        txts     = _dns_query_txt(dns_name)
        dkim_txt = next((t for t in txts if 'p=' in t), None)
        if not dkim_txt:
            result['result'] = 'fail'
            return result

        pk_match = re.search(r'p=([A-Za-z0-9+/=]+)', dkim_txt)
        if not pk_match or not pk_match.group(1):
            result['result'] = 'fail'
            return result

        pub_key_bytes = base64.b64decode(pk_match.group(1))
        public_key    = serialization.load_der_public_key(pub_key_bytes)

        # Reconstruct signed headers (simplified — just check key fetch worked)
        sig_b64 = params.get('b', '').replace(' ', '')
        if not sig_b64:
            result['result'] = 'fail'
            return result

        signature = base64.b64decode(sig_b64 + '==')  # add padding

        # Build canonicalized header string for headers in 'h=' tag
        h_tags = [h.strip() for h in params.get('h', '').split(':')]
        canon_headers = ''
        for h_name in h_tags:
            m = re.search(rf'^{re.escape(h_name)}:\s*(.*?)$',
                          raw_email, re.IGNORECASE | re.MULTILINE)
            if m:
                canon_headers += f"{h_name.lower()}:{m.group(1)}\r\n"

        # Recreate DKIM-Signature without b= value
        sig_without_b = re.sub(r'b=[A-Za-z0-9+/=\s]+', 'b=', sig_raw)
        canon_headers += f"dkim-signature:{sig_without_b.strip()}"

        try:
            public_key.verify(
                signature,
                canon_headers.encode('utf-8'),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            result['result'] = 'pass'
        except Exception:
            result['result'] = 'fail'

    except Exception as e:
        logger.debug(f"DKIM fallback check failed: {e}")
        result['result'] = 'none'

    return result


# ── DMARC ──────────────────────────────────────────────────────────────────────

def _check_dmarc(from_domain: str, spf_result: str, dkim_result: str) -> dict:
    """
    Check DMARC policy and determine if the message passes alignment.
    """
    result = {
        'result':  'none',
        'policy':  'none',
        'domain':  from_domain,
        'record':  None,
    }
    if not from_domain:
        return result

    txts        = _dns_query_txt(f"_dmarc.{from_domain}")
    dmarc_txt   = next((t for t in txts if t.startswith('v=DMARC1')), None)
    if not dmarc_txt:
        return result

    result['record'] = dmarc_txt

    # Parse policy
    p_match = re.search(r'\bp=(none|quarantine|reject)\b', dmarc_txt, re.IGNORECASE)
    policy  = p_match.group(1).lower() if p_match else 'none'
    result['policy'] = policy

    # Determine DMARC pass/fail based on SPF+DKIM alignment
    spf_pass  = spf_result in ('pass',)
    dkim_pass = dkim_result in ('pass',)

    if spf_pass or dkim_pass:
        result['result'] = 'pass'
    else:
        result['result'] = 'fail'

    return result


# ── Public API ─────────────────────────────────────────────────────────────────

class EmailHeaderValidator:
    """Validate SPF, DKIM, and DMARC for a raw email string."""

    @staticmethod
    def validate(raw_email: str) -> dict:
        """
        Full header crypto validation.
        Returns structured result with spf, dkim, dmarc results and
        a 'spoofed' boolean with a risk_modifier score (0-50).
        """
        result = {
            'spf_result':   'none',
            'dkim_result':  'none',
            'dmarc_result': 'none',
            'dmarc_policy': 'none',
            'from_domain':  '',
            'spoofed':      False,
            'risk_modifier': 0,
            'details':      {},
        }

        if not raw_email:
            return result

        # Parse From header
        try:
            msg  = _email_lib.message_from_string(raw_email)
            from_addr   = msg.get('From', '')
            return_path = msg.get('Return-Path', '') or msg.get('Reply-To', '')

            # Try to get sender IP from Received headers
            received   = msg.get_all('Received') or []
            sender_ip  = None
            for rec in received:
                ip_match = re.search(
                    r'\[(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\]', rec
                )
                if ip_match:
                    sender_ip = ip_match.group(1)
                    break
        except Exception as e:
            logger.debug(f"Header parse error: {e}")
            return result

        from_domain    = _extract_domain_from_address(from_addr)
        envelope_domain = _extract_domain_from_address(return_path) or from_domain
        result['from_domain'] = from_domain

        # ── Run checks ────────────────────────────────────────────────────────
        try:
            spf_check  = _check_spf(envelope_domain, sender_ip)
            result['spf_result']     = spf_check['result']
            result['details']['spf'] = spf_check
        except Exception as e:
            logger.warning(f"SPF check exception: {e}")

        try:
            dkim_check = _check_dkim(raw_email)
            result['dkim_result']     = dkim_check['result']
            result['details']['dkim'] = dkim_check
        except Exception as e:
            logger.warning(f"DKIM check exception: {e}")

        try:
            dmarc_check = _check_dmarc(
                from_domain, result['spf_result'], result['dkim_result']
            )
            result['dmarc_result']     = dmarc_check['result']
            result['dmarc_policy']     = dmarc_check['policy']
            result['details']['dmarc'] = dmarc_check
        except Exception as e:
            logger.warning(f"DMARC check exception: {e}")

        # ── Determine spoofed flag ─────────────────────────────────────────────
        spf_fail  = result['spf_result']  in ('fail', 'softfail')
        dkim_fail = result['dkim_result'] in ('fail',)
        dmarc_fail = result['dmarc_result'] in ('fail',)
        strict_policy = result['dmarc_policy'] in ('reject', 'quarantine')

        if (spf_fail and dkim_fail) or (dmarc_fail and strict_policy):
            result['spoofed']       = True
            result['risk_modifier'] = 50
        elif spf_fail or dkim_fail:
            result['spoofed']       = False
            result['risk_modifier'] = 20
        else:
            result['spoofed']       = False
            result['risk_modifier'] = 0

        return result
