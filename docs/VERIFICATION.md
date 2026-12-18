# Verification

Last verified: 17 December 2026

## Backend

Environment used in the workspace: Python 3.13. The project target and Docker runtime remain Python 3.12.

Commands:

```bash
ruff check app tests
mypy app
pytest -q
```

Results:

- Ruff: all checks passed.
- mypy strict: no issues in 52 source files.
- pytest: 54 tests passed.
- Measured coverage: 54% across the configured domain and service coverage target.
- PDF tests cover Standard Bank style debits and credits, multiline descriptions, abbreviated dates, year boundaries, password ready extraction, OCR review flags, OCR confidence filtering, selectable and OCR coordinate columns, mixed text and scanned pages, balance reconciliation, reverse chronological safety, generic PDF review enforcement, OCR resource cleanup and adapter metadata.
- Reproducible local model training and prediction tests passed with a fixed seed.
- The test run reports non-failing third party sklearn and joblib warnings under Python 3.13.

## Frontend

Commands:

```bash
npm run build
npm test
```

Results:

- Strict TypeScript compilation passed.
- Vitest: 5 test files and 10 tests passed.
- Tests cover the API client, safe API errors, ZAR display, privacy masking, login form semantics and an axe accessibility baseline.
- Vite production build passed.
- 54 modules transformed.
- Production JavaScript: approximately 216.8 KB, 68.3 KB gzip.
- Production CSS: approximately 13.9 KB, 3.7 KB gzip.

## PDF import verification scope

The current implementation supports selectable text, fully scanned and mixed PDFs. Processing is local. Preview rows include source page and confidence metadata. OCR and generic PDF rows require review acceptance before confirmation. Preview pagination, warning filtering, row correction, duplicate recalculation and preview deletion are implemented.

No real or safely redacted Standard Bank statement fixture was available in the workspace. Controlled parser tests pass, but final layout confidence still requires validation against real statements that remain outside source control.

## Environment limitations

Docker is not installed in the Arena workspace. The user previously confirmed Docker Compose startup and runtime behaviour after the Alembic credential fix. The latest PDF additions have passed local backend and frontend verification but still need a fresh Compose runtime check on a Docker enabled machine.

PostgreSQL API integration tests, browser end to end tests, measured performance targets and a formal WCAG audit remain outstanding. These must be completed before making production readiness claims.
