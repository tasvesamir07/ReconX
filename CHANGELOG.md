# Changelog

All notable changes to ReconX will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- GitHub Actions CI pipeline (`backend`, `frontend`, `security` jobs).
- `backend/requirements-dev.txt` and `backend/pyproject.toml` (Ruff + pytest configuration).
- Root `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, and `CHANGELOG.md`.
- Platform-guarded `resource` import in `backend/app/workers/secure_runner.py` so tests run natively on Windows as well as Linux.
- Isolated `reconx_test` database harness in `backend/tests/conftest.py`.
