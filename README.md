# Statement Analyser

A privacy-first, local web application that turns South African bank statement CSV exports into understandable spending insights. It imports files without connecting to a bank, learns from category corrections, identifies recurring payments and unusual charges, and keeps statement data on the user's own machine.

> **Project status:** advanced portfolio MVP. The application code, Docker packaging, API, worker, frontend, unit tests and CI configuration are present. Full Docker/PostgreSQL and browser end-to-end verification must still be run on a Docker-enabled machine; see [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

## Highlights

- No bank login, screen scraping, analytics or third-party statement processing
- South African Rand stored as integer cents, never floating point
- CSV preview with row errors, duplicate detection and idempotent confirmation
- Generic column mapping and separate debit/credit support
- Explainable category decisions: user rules → system rules → local model → review
- Private scikit-learn model trained only on the local user's corrections
- Dashboard, category breakdown, trends, recurring payments, anomalies and fees
- Account-specific filtering for cheque, savings and credit-card accounts
- CSV, printable HTML and complete personal-data exports
- Full account erasure, synthetic demo data and privacy-mode amount masking
- Argon2id passwords, opaque hashed sessions, login throttling and ownership checks
- PostgreSQL-backed jobs, worker progress, structured logs and health endpoints
- Responsive React interface with keyboard shortcuts and accessibility foundations

## Screens and workflows

The frontend includes first-run setup, login, dashboard, import wizard, transactions, review queue, categories and rules, model metrics and rollback, recurring payments, insights, reports, account management, privacy export and erasure.

A typical workflow is:

1. Create the single local user.
2. Add an account.
3. Upload a CSV and map or auto-detect its columns.
4. Review new rows, duplicates and errors.
5. Confirm the import; the worker cleans and categorises it in the background.
6. Correct uncertain categories and optionally create reusable rules.
7. Retrain the private model after enough labelled transactions exist.

## Architecture

```text
Browser
  sends JSON with an HttpOnly session cookie to
Nginx frontend
  proxies API requests to
FastAPI API
  reads and writes PostgreSQL 16
  queues work for the background worker
API and worker
  share the protected model and report volume
```

The backend is separated into HTTP routes, application services, pure domain logic, adapters, database models, machine learning and worker handlers. Domain modules do not depend on FastAPI or SQLAlchemy.

## Technology

| Area | Stack |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Database | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Security | Argon2id, opaque server-side sessions, HMAC identifiers |
| Data and ML | scikit-learn, Joblib, RapidFuzz |
| Jobs | PostgreSQL queue using `FOR UPDATE SKIP LOCKED` |
| Frontend | React 18, strict TypeScript, Vite, React Router |
| Web server | Nginx with an internal API reverse proxy |
| Tests | pytest, Hypothesis, Vitest, Testing Library, axe-core |
| Packaging | Docker Compose |
| CI | GitHub Actions: lint, typing, tests and image builds |

# Quick start with Docker

This is the recommended setup and starts PostgreSQL, the API, worker and frontend.

## Requirements

- Docker Engine 24+ or Docker Desktop
- Docker Compose v2 (`docker compose`)
- Approximately 2 GB of free memory
- Ports `3000` and `8000` available on localhost, or change them in `.env`

## 1. Create local configuration

### macOS, Linux or Git Bash

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Windows PowerShell

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `.env` as `SECRET_KEY`. Also replace `POSTGRES_PASSWORD` with a strong local password.

Do not commit `.env`. Changing `SECRET_KEY` later invalidates existing sessions.

## 2. Build and start

```bash
docker compose up --build -d
```

Or, on systems with `make`:

```bash
make up
```

Check container health:

```bash
docker compose ps
```

Follow startup logs:

```bash
docker compose logs -f --tail=200
```

The API waits for PostgreSQL, applies Alembic migrations, and then starts. The worker and frontend wait for the API health check.

## 3. Open the application

- Application: <http://localhost:3000>
- API documentation: <http://localhost:8000/api/docs>
- Health: <http://localhost:8000/api/v1/health>
- Readiness: <http://localhost:8000/api/v1/ready>

The first visit redirects to `/setup`. Create the local user, add an account in **Settings**, then import a CSV or generate synthetic demo data.

## 4. Stop or restart

Stop containers while keeping data:

```bash
docker compose down
```

Start again:

```bash
docker compose up -d
```

Permanently delete the database and model volumes:

```bash
docker compose down -v
```

**Warning:** the final command irreversibly deletes all application data.

# Local development without the full Compose stack

Docker Compose is easiest. The commands below are useful when developing the API or frontend independently.

## Backend development

Requirements:

- Python 3.12+
- A PostgreSQL 16 database

Start only PostgreSQL with Docker:

```bash
docker compose up -d db
```

Create an environment and install development dependencies:

### macOS or Linux

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

### Windows PowerShell

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Set configuration. When the API runs on the host, use `localhost`, not the Compose hostname `db`:

### macOS or Linux

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DATABASE_URL="postgresql+asyncpg://statement:YOUR_PASSWORD@localhost:5432/statement"
export MODEL_DIR="$(pwd)/.local-data/models"
export REPORT_DIR="$(pwd)/.local-data/reports"
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Windows PowerShell

```powershell
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:DATABASE_URL = "postgresql+asyncpg://statement:YOUR_PASSWORD@localhost:5432/statement"
$env:MODEL_DIR = "$PWD\.local-data\models"
$env:REPORT_DIR = "$PWD\.local-data\reports"
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

In a second terminal with the same environment variables, start the worker:

```bash
python -m app.worker.main
```

## Frontend development

Requirements: Node.js 22+ and npm.

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to `http://localhost:8000` by default. Override it when necessary:

```bash
VITE_API_PROXY_TARGET=http://localhost:9000 npm run dev
```

PowerShell equivalent:

```powershell
$env:VITE_API_PROXY_TARGET = "http://localhost:9000"
npm run dev
```

# Tests and quality checks

## Backend

From `backend/` with the virtual environment active:

```bash
pytest
ruff check app tests
mypy app
```

The suite includes unit and property tests for money parsing, CSV handling, adapters, cleaning, categorisation, system rules, insights and model training.

## Frontend

From `frontend/`:

```bash
npm test
npm run build
```

The build includes strict TypeScript checking. Tests cover the API client, error handling, money presentation, privacy mode, authentication semantics and an axe accessibility baseline.

## All local checks

After creating `backend/.venv` and installing frontend dependencies:

```bash
make test
make lint
```

The exact latest results and known environment limitations are recorded in [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

# Statement file support

The importer accepts CSV and PDF statement files up to 10 MB.

## PDF statements

PDF processing stays inside the backend container. Selectable text is extracted directly. Fully scanned pages and pages whose selectable layer contains no transactions are rendered locally and processed with Tesseract OCR. No document pages, passwords or extracted text are sent to an external service.

The first named PDF adapter targets common Standard Bank transaction layouts. It recognises transaction dates, multiline descriptions, debit and credit columns, balances, year boundaries and source page numbers. Unknown layouts use the generic PDF label and every extracted row requires review. OCR uses word coordinates and confidence filtering, with coordinate based table reconstruction before line parsing fallback.

The staged preview identifies the selected adapter and whether OCR was used. Users can browse all rows, filter warnings, correct extracted values and discard an unconfirmed preview. OCR and generic PDF rows require explicit review acceptance, which is enforced by both the interface and API. Corrected rows are fingerprinted again so duplicate safeguards remain active.

Password protected PDFs can be imported by entering the document password in the import form. The password is used only during extraction and is never stored. Limits include 10 MB per file, 30 PDF pages, 10 OCR pages, bounded page dimensions and a 30 second Tesseract timeout per OCR page. Because bank layouts change, always compare warning rows with the original statement before confirmation. A PDF with an unsupported layout is rejected instead of importing uncertain rows silently.

Docker installs Poppler and Tesseract automatically. Native backend development requires both tools to be installed separately and available on the system path.

## CSV statements

The CSV importer accepts one text CSV up to 10 MB. Supported encodings are UTF-8, UTF-8 with BOM and Windows-1252. Delimiters can be comma, semicolon, tab or pipe.

Supported money examples include:

```text
1 234,56
1,234.56
R1234.56
-R50.00
50.00-
(50.00)
```

A statement may contain either:

- One signed amount column, or
- Separate debit and credit / money-out and money-in columns

Dates can be mapped with a `strptime` format. The current interface defaults to `YYYY-MM-DD`. Original descriptions are retained; cleaned descriptions are stored separately.

Never add a real statement to `tests/`, `data/`, screenshots or source control. Use the synthetic generator for public demonstrations.

# Data and privacy

- PostgreSQL data is stored in the `pgdata` Docker volume.
- Model and report files are stored in the `appdata` Docker volume.
- Browser authentication uses an HttpOnly, SameSite=Strict cookie.
- Raw session tokens are never stored; only SHA-256 token hashes are persisted.
- Passwords use Argon2id.
- Every user-owned database query is scoped by `user_id`.
- Login throttling stores an HMAC identifier instead of an email address.
- Export and other sensitive actions create hash-chained audit events.
- The default build contains no analytics or tracking.

See [`docs/POPIA.md`](docs/POPIA.md) for the privacy mapping and the supplied requirements under [`docs/`](docs/).

# Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `g`, then `d` | Dashboard |
| `g`, then `t` | Transactions |
| `g`, then `r` | Review queue |
| `g`, then `i` | Import |
| `/` | Open transactions and focus search |
| `p` | Toggle privacy mode |
| `?` | Shortcut help |

Shortcuts are ignored while typing in a form field.

# Useful operational commands

```bash
# Service status
docker compose ps

# Follow only API and worker logs
docker compose logs -f api worker

# Restart the worker
docker compose restart worker

# Open a PostgreSQL shell
docker compose exec db psql -U statement -d statement

# Run migrations manually
docker compose exec api alembic upgrade head

# Inspect API health
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/api/v1/ready').read().decode())"
```

## Backing up local Docker data

Create a SQL dump:

```bash
docker compose exec -T db pg_dump -U statement statement > statement-backup.sql
```

Restore into an empty local database:

```bash
cat statement-backup.sql | docker compose exec -T db psql -U statement statement
```

Model files live in the separate `appdata` volume. Back up that volume as well if model history must be retained.

# Troubleshooting

## `SECRET_KEY` is not set

Copy `.env.example` to `.env`, generate a random value, and replace the placeholder. Compose intentionally refuses to start without it.

## The database is unhealthy

```bash
docker compose logs db
```

Confirm that `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` are consistent. If you changed them after the volume was first created, PostgreSQL retains the original values. Restore the old settings or delete the local volume with `docker compose down -v`.

## API is unhealthy

```bash
docker compose logs api
docker compose exec api alembic current
```

Typical causes are migration errors, an invalid database URL or an undersized `SECRET_KEY`.

## Imports stay in “analysing”

```bash
docker compose ps worker
docker compose logs worker
```

The API can confirm imports while the separate worker performs categorisation. Restarting the worker is safe; queued jobs remain in PostgreSQL.

## Port already in use

Change the host-side values in `.env`:

```text
FRONTEND_PORT=3001
API_PORT=8001
```

Then run `docker compose up -d` again.

## Reset the local installation

```bash
docker compose down -v --remove-orphans
docker compose up --build -d
```

This deletes all data and should only be used for a deliberate clean start.

# Repository structure

```text
statement_analyser/
  backend/
    app/
      api/          Routes and schemas
      services/     Application use cases
      domain/       Pure money and insight logic
      adapters/     Statement format detection
      ml/           Training and prediction
      db/           SQLAlchemy models and sessions
      worker/       PostgreSQL job worker
      core/         Configuration, security and logging
    migrations/
    tests/
  frontend/
    src/
      api/
      components/
      pages/
      styles/
    nginx.conf
  docs/
  .github/workflows/ci.yml
  docker-compose.yml
  Makefile
  README.md
```

# Current limitations

The codebase is an advanced MVP, not a production banking product. Before making a production-readiness claim, run and document:

- Docker Compose startup on Windows, macOS and Linux
- PostgreSQL integration and cross-user isolation tests
- Browser end-to-end tests
- Performance tests for 5,000-row imports and 100,000-row lists
- OWASP ZAP and dependency/security scans
- A complete WCAG 2.2 AA audit
- Backup and restore drills

Persisted anomaly resolution, missed recurring-payment state, more named-bank golden fixtures, PDF generation and incremental migration history are also future hardening work. The application does not connect to banks and should not be presented as doing so.

# Documentation

- [`docs/01_Main_Requirements.md`](docs/01_Main_Requirements.md)
- [`docs/02_Backend_Requirements.md`](docs/02_Backend_Requirements.md)
- [`docs/03_Frontend_Requirements.md`](docs/03_Frontend_Requirements.md)
- [`docs/DEVELOPER-coding-standards.md`](docs/DEVELOPER-coding-standards.md)
- [`docs/POPIA.md`](docs/POPIA.md)
- [`docs/VERIFICATION.md`](docs/VERIFICATION.md)

# License

No license has been selected yet. Add a license before accepting external contributions or distributing the project beyond portfolio use.
