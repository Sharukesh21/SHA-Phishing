import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.feature_extractors.url_normalizer import normalize_url, inspect_url_indicators


def test_normalize_url_adds_scheme_and_lowercases_host():
    assert normalize_url('  Example.COM/login?a=1  ') == 'https://example.com/login?a=1'


def test_inspect_url_indicators_detects_ip_punycode_and_shortener():
    assert 'IP-based URL host' in inspect_url_indicators('http://192.168.1.1/login')
    assert 'Internationalized domain name (punycode)' in inspect_url_indicators('https://xn--pple-43d.com')
    assert 'URL shortener domain (bit.ly)' in inspect_url_indicators('https://bit.ly/3abc')
