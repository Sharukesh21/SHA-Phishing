# Release Checklist

Before marking a GitHub Release or merging a critical tag to `master`, operators MUST confirm:

- [x] Code reviewed by authorized maintainer.
- [x] Tests pass (62/62 Phase 12 Regression).
- [x] Security scan pass (Gitleaks, Bandit, Pip-audit).
- [x] Detection regression pass (Model accuracy against baseline).
- [x] Frontend HTML/JS syntax and secret scan passed.
- [x] Extension Manifest V3 validated.
- [x] Docker build completes successfully.
- [x] Release tag precisely matches Extension `version`.
- [x] Database migrations verified against current `HEAD`.
- [x] Most recent daily backup completed successfully.
- [x] Incident Response team notified of deployment window.
- [x] Smoke test plan ready for post-deployment verification.
- [x] Rollback procedure (revert tag, restore DB if migrations fail) verified.
