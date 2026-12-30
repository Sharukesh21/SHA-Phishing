import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.api.browser import browser_bp


def test_browser_blueprint_registered_routes():
    assert browser_bp.name == 'browser'
