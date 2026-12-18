# CI/CD & DevSecOps Pipeline

This document defines the automated software delivery pipeline for the SHA Phishing Detection System.

## 1. Architecture Overview

The system uses **GitHub Actions** as the canonical CI/CD platform. The pipeline is designed around a strict quality and security gate model.

### Key Workflows

1. **Pull Request Gate** (`pr-gate.yml`)
   - Runs automatically on PR creation or update.
   - Detects which components changed (backend, frontend, extension, docker, ML).
   - Only runs the relevant checks to save time, but enforces mandatory detection regressions if the core scanner logic is modified.

2. **Continuous Integration** (`backend.yml`, `frontend.yml`)
   - Full matrix of tests, security scanning (Gitleaks, Pip-Audit, Bandit, Trivy), and artifact builds.
   - Runs on merges to `master`.

3. **Release Gate** (`release.yml`)
   - Triggered when pushing a tag (e.g., `v1.2.0`).
   - Re-runs **all** validations (flake8, bandit, pip-audit, pytest).
   - Packages the browser extension.
   - Builds the production Docker image.
   - Creates a GitHub Release with the validated artifacts.

## 2. Security Gates

- **Secret Scanning**: Handled by `gitleaks` via `.gitleaks.toml`. Pipeline fails if credentials, API keys, or JWT secrets are detected.
- **SAST**: Handled by `bandit`. Scans Python code for injection flaws, weak crypto, and bad subprocess calls.
- **Dependency Security**: Handled by `pip-audit`. Prevents merging code that introduces high/critical vulnerability packages.
- **Container Scanning**: Handled by `Trivy`. Scans built images for OS-level vulnerabilities.

## 3. Test & Regression Gates

The pipeline stands up a full ephemeral environment including Redis (for Celery mock/cache).
- `FLASK_ENV=testing`
- In-memory SQLite database
- In-memory rate limiting storage

**Mandatory Gate:** The Detection Regression suite (`test_phase12_regression.py` and `test_phase12_detection.py`) runs on every commit affecting ML or backend logic. This prevents developers from accidentally bypassing the core heuristic logic.

## 4. Local Developer Validation

Before pushing to GitHub, developers should run the local validation script:

```bash
python scripts/check.py
```

Options:
- `--quick`: Skip slow checks.
- `--backend`: Only backend checks.
- `--extension`: Only extension manifest and JS checks.

## 5. Artifact Security

- The CI pipeline explicitly verifies that no `.env` files are tracked in the repository.
- Manifest V3 rules are asserted for the Extension.
- Unsafe `eval()` and `unsafe-inline` are blocked by the CI checks for the frontend/extension.

## 6. Release Process

1. Developer merges PR to `master`.
2. Developer tags the commit: `git tag v5.0.0 && git push origin v5.0.0`
3. The `release.yml` pipeline triggers.
4. If ALL gates pass, the release is created automatically on GitHub.
5. If ANY gate fails (e.g. failing test, security vulnerability), the release is aborted.
