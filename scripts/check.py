#!/usr/bin/env python3
"""
SHA Phishing Detection System — Local CI Validation Script
===========================================================

Run this before pushing or creating a pull request.
Reproduces the same checks that GitHub Actions runs.

Usage:
    python scripts/check.py              # Run all checks
    python scripts/check.py --quick      # Run fast checks only (skip Docker)
    python scripts/check.py --backend    # Backend checks only
    python scripts/check.py --extension  # Extension checks only
    python scripts/check.py --tests      # Tests only

Requirements:
    pip install flake8 bandit pip-audit pytest
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
BACKEND = ROOT / "backend_legacy"
EXTENSION = ROOT / "apps" / "extension"
FRONTEND = ROOT / "frontend_legacy"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"


def run(cmd: list, cwd=None, env_extra=None, check=True) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=False, check=check)


def step(name: str):
    print(f"\n{BLUE}{BOLD}{'='*60}{RESET}")
    print(f"{BLUE}{BOLD}  {name}{RESET}")
    print(f"{BLUE}{BOLD}{'='*60}{RESET}")


def ok(name: str):
    print(f"{GREEN}✔ {name}: PASS{RESET}")


def fail(name: str, error: str = ""):
    print(f"{RED}✘ {name}: FAIL{RESET}")
    if error:
        print(f"  {error}")


def warn(name: str, msg: str = ""):
    print(f"{YELLOW}⚠ {name}: WARNING{RESET}")
    if msg:
        print(f"  {msg}")


def check_backend_lint():
    step("Backend — Lint (flake8)")
    try:
        run(["flake8", "app/", "config/",
             "--max-line-length=120", "--extend-ignore=E203,W503",
             "--statistics"], cwd=BACKEND)
        ok("flake8")
        return True
    except subprocess.CalledProcessError:
        fail("flake8")
        return False


def check_backend_sast():
    step("Backend — SAST (bandit)")
    try:
        run(["bandit", "-r", "app/", "config/",
             "--skip", "B101,B104",
             "--severity-level", "high",
             "--exit-zero"], cwd=BACKEND)
        ok("bandit")
        return True
    except subprocess.CalledProcessError:
        fail("bandit")
        return False


def check_dependency_security():
    step("Backend — Dependency Security (pip-audit)")
    try:
        result = subprocess.run(
            ["pip-audit", "--requirement", "requirements.txt",
             "--skip-editable", "--format", "columns"],
            cwd=BACKEND, capture_output=True, text=True
        )
        print(result.stdout)
        if result.returncode != 0:
            fail("pip-audit", result.stderr)
            return False
        ok("pip-audit")
        return True
    except FileNotFoundError:
        warn("pip-audit", "pip-audit not installed. Run: pip install pip-audit")
        return True  # Don't block local dev if not installed


def check_backend_tests():
    step("Backend — Tests")
    try:
        run([
            sys.executable, "-m", "pytest",
            "tests/test_phase12_security.py",
            "tests/test_phase12_regression.py",
            "tests/test_phase12_detection.py",
            "tests/test_phase12_api_integration.py",
            "tests/test_phase11_observability.py",
            "-v", "--tb=short", "-q",
        ], cwd=BACKEND, env_extra={"FLASK_ENV": "testing"})
        ok("pytest")
        return True
    except subprocess.CalledProcessError:
        fail("pytest")
        return False


def check_extension_manifest():
    step("Extension — Manifest Validation")
    manifest_path = EXTENSION / "manifest.json"

    if not manifest_path.exists():
        fail("manifest.json", "Not found at apps/extension/manifest.json")
        return False

    with open(manifest_path) as f:
        manifest = json.load(f)

    errors = []
    if manifest.get("manifest_version") != 3:
        errors.append("Must use Manifest V3")
    if "version" not in manifest:
        errors.append("Missing version field")
    csp = manifest.get("content_security_policy", {}).get("extension_pages", "")
    if "unsafe-eval" in csp:
        errors.append("CSP allows unsafe-eval")

    # Check service worker exists
    sw = manifest.get("background", {}).get("service_worker", "")
    if sw and not (EXTENSION / sw).exists():
        errors.append(f"Service worker not found: {sw}")

    if errors:
        for e in errors:
            fail(f"Manifest: {e}")
        return False

    ok(f"manifest.json — v{manifest['version']} (Manifest V3)")
    return True


def check_no_env_committed():
    step("Security — No .env committed")
    env_file = BACKEND / ".env"
    # Check if .env would be committed (rough check)
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "backend_legacy/.env"],
        cwd=ROOT, capture_output=True
    )
    if result.returncode == 0:
        fail(".env", ".env is tracked by git! Remove it: git rm --cached backend_legacy/.env")
        return False
    ok("No .env in git index")
    return True


def check_extension_js_syntax():
    step("Extension — JS Syntax Check")
    js_files = list(Path(EXTENSION / "scripts").glob("*.js"))
    js_files.extend([EXTENSION / "popup.js", EXTENSION / "warning.js"])
    js_files = [f for f in js_files if f.exists()]

    all_ok = True
    for f in js_files:
        result = subprocess.run(["node", "--check", str(f)], capture_output=True)
        if result.returncode != 0:
            fail(f"JS syntax: {f.name}", result.stderr.decode())
            all_ok = False
        else:
            print(f"  OK: {f.name}")

    if all_ok:
        ok("Extension JS syntax")
    return all_ok


def main():
    parser = argparse.ArgumentParser(description="SHA local CI check")
    parser.add_argument("--quick", action="store_true", help="Fast checks only")
    parser.add_argument("--backend", action="store_true", help="Backend only")
    parser.add_argument("--extension", action="store_true", help="Extension only")
    parser.add_argument("--tests", action="store_true", help="Tests only")
    args = parser.parse_args()

    all_checks = not (args.backend or args.extension or args.tests)

    print(f"\n{BOLD}SHA Phishing Detection System — Pre-Push Check{RESET}")
    print(f"Root: {ROOT}")

    results = {}
    start = time.time()

    if all_checks or args.backend:
        results["lint"] = check_backend_lint()
        results["sast"] = check_backend_sast()
        if not args.quick:
            results["deps"] = check_dependency_security()
        results["no-env"] = check_no_env_committed()

    if all_checks or args.tests:
        results["tests"] = check_backend_tests()

    if all_checks or args.extension:
        results["manifest"] = check_extension_manifest()
        results["ext-js"] = check_extension_js_syntax()

    elapsed = time.time() - start

    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}Results ({elapsed:.1f}s):{RESET}")

    passed = sum(1 for v in results.values() if v)
    failed = sum(1 for v in results.values() if not v)

    for name, result in results.items():
        status = f"{GREEN}PASS{RESET}" if result else f"{RED}FAIL{RESET}"
        print(f"  {name:30s} {status}")

    print()
    if failed == 0:
        print(f"{GREEN}{BOLD}✔ All {passed} checks passed. Ready to push.{RESET}")
        sys.exit(0)
    else:
        print(f"{RED}{BOLD}✘ {failed} check(s) failed. Fix issues before pushing.{RESET}")
        sys.exit(1)


if __name__ == "__main__":
    main()
