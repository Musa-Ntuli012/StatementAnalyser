# Verification

Last verified: 17 December 2026

## Backend

Environment used in the workspace: Python 3.13 (the project target and Docker runtime remain Python 3.12).

Commands:

```bash
ruff check app tests
mypy app
pytest -q
```

Results:

- Ruff: all checks passed.
- mypy strict: no issues in 45 source files.
- pytest: 31 tests passed.
- Reproducible local model training and prediction tests passed with a fixed seed.
- Core pure-domain modules have strong coverage: categorisation 100%, cleaning 100%, insights 100%, money 92%, CSV parsing 86%.
- Overall domain and service coverage is currently 59%; database integration service tests remain to be added.

## Frontend

Command:

```bash
npm run build
```

Results:

- Strict TypeScript compilation passed.
- Vitest: 4 test files and 6 tests passed.
- Tests cover the API client, safe API errors, ZAR display, privacy masking, login form semantics, and an axe accessibility baseline.
- Vite production build passed.
- 54 modules transformed.
- Production JavaScript: approximately 205 KB (65.5 KB gzip).
- Production CSS: approximately 11.4 KB (3.2 KB gzip).

## Environment limitations

Docker is not installed in the Arena workspace, so `docker compose up` could not be executed here. The Compose configuration and CI build job are included for verification on a Docker-enabled machine.

PostgreSQL API integration tests, browser end to end tests, measured performance targets, and a formal WCAG audit are still outstanding. These are now the primary takeover tasks and must be completed before making production readiness claims.
