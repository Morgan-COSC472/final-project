# Local orchestration and CI

From the root with shared Python/frontend dependencies installed:

```sh
python infra/dev.py --demo
```

`--real` instead trains the team's models from `data/mammographic_masses.data`, registers and deploys them, and posts their test scores (`infra/seed_real.py`). `--demo` enables explicitly labeled synthetic fixtures and a deterministic, metrics-grounded assistant. Omit it for OpenAI mode. `--no-frontend` starts only the APIs. `.env` at repository root is loaded without overriding variables already in the shell. Use `REGISTRY_PORT`, `MONITORING_PORT`, `INSIGHTS_PORT`, and `FRONTEND_PORT` to change ports; Vite and the backend monitoring client are wired to match them. Child processes stop together when the launcher exits.

For disposable tests, set `REGISTRY_DATA_DIR`, `REGISTRY_INCOMING_DIR`, and `MONITORING_DATABASE` to temporary paths. The default paths are inside the service folders. `REGISTRY_GIT_REPO` defaults to this checkout; the Git commit must be available locally. Frontend settings are supplied by the launcher so it cannot silently stay in mock mode.

`infra/check.py` runs isolated service tests and cross-service HTTP tests. `.github/workflows/integration.yml` adds backend checks plus Chrome and Firefox Selenium jobs with disposable state. No OpenAI secret is needed for these jobs.

The launcher is a local development tool, not a cloud deployment script. The team's repository has no AWS infrastructure or cloud credentials configured. Production work requires a gateway for TLS/auth, a WSGI server for each Python service, persistent storage, and shared deployment configuration. SQLite targets one host/local disk; scale storage before multi-host deployment.

The local launcher allows up to 120 seconds per service health check (`MLAA_STARTUP_TIMEOUT_SECONDS`, bounded to 1–600). CI allows extra time for cold macOS scientific-library/server startup; failure still stops the stack and keeps its logs.
