# Statement Analyser: Backend Requirements

Version: 0.1 (draft)
Date: 17 December 2026
Companion documents: `01_Main_Requirements.md` and `03_Frontend_Requirements.md`

Requirement IDs (FR and NFR) refer to the main requirements document.

---

## 1. Scope

The backend is a Python 3.12 service made of three parts that share one codebase:

* **API**: FastAPI application serving JSON under `/api/v1`.
* **Worker**: a separate process that runs background jobs (post import processing, retraining, reports).
* **Database**: PostgreSQL 16, the only store of record. Trained model files live on a protected volume.

## 2. Architecture

```
api/            HTTP layer: routers, request and response schemas, dependencies
services/       Use cases: ImportService, CategoriseService, InsightService, PrivacyService
domain/         Pure logic: money, cleaning, rules, recurring, anomalies (no I/O)
adapters/       Bank CSV adapters and the generic mapper
ml/             Features, training, evaluation, model registry
db/             SQLAlchemy models, repositories, migrations
worker/         Job runner and job handlers
core/           Config, logging, security, errors
```

Rules of the design:

* The `domain` package imports nothing from FastAPI or SQLAlchemy. It is tested with plain unit tests.
* Routers are thin. They validate input, call one service, and shape the output.
* Every service method takes a `user_id` and every repository query filters by it.
* All time values are stored in UTC and returned as ISO 8601. Transaction dates are plain dates in the account's local calendar (Africa/Johannesburg).

## 3. Money handling

* Amounts are stored as `BIGINT` cents. Negative means money out, positive means money in.
* In Python, parsing uses `decimal.Decimal` and converts to cents with explicit rounding (`ROUND_HALF_EVEN`). Floats are never used for money.
* South African formats must be accepted: `1 234,56`, `1,234.56`, `R1234.56`, `-R50.00`, `50.00-`, `(50.00)`, and separate debit and credit columns.
* The API returns money as an object: `{ "cents": -12345, "currency": "ZAR" }`. The frontend formats it.
* Property tests (Hypothesis) check that parse then format then parse returns the original cents for all supported formats.

## 4. Data model

All tables have `id` (UUID, primary key), `created_at` and `updated_at` unless stated. All user owned tables have `user_id`.

### 4.1 users

| Column | Type | Notes |
| --- | --- | --- |
| email | citext, unique | Login name |
| password_hash | text | Argon2id |
| display_name | text | |
| settings | jsonb | Privacy mode default, idle lock minutes |
| last_login_at | timestamptz | |

### 4.2 accounts

| Column | Type | Notes |
| --- | --- | --- |
| name | text | For example "Cheque account" |
| kind | enum | `cheque`, `savings`, `credit_card` |
| bank_label | text | Free text, shown in the interface |
| adapter_id | text, nullable | Remembered adapter for this account |
| opening_balance_cents | bigint, nullable | Optional |

### 4.3 imports

| Column | Type | Notes |
| --- | --- | --- |
| account_id | uuid | |
| file_name | text | Original name, sanitised |
| file_sha256 | text | Detects the same file uploaded again |
| adapter_id | text | Detected or chosen |
| status | enum | `uploaded`, `previewed`, `confirmed`, `failed`, `rolled_back` |
| row_count, new_count, duplicate_count, error_count | int | |
| date_from, date_to | date | Range found in the file |
| idempotency_key | text, unique per user | Makes confirm safe to retry |
| confirmed_at | timestamptz | |

### 4.4 import_rows (staging)

| Column | Type | Notes |
| --- | --- | --- |
| import_id | uuid | |
| row_number | int | Line in the source file |
| raw | jsonb | Original fields |
| parsed | jsonb | Date, amount_cents, description, balance_cents |
| state | enum | `new`, `duplicate`, `error` |
| error_code, error_message | text | For example `bad_date`, `bad_amount` |

Staging rows are deleted 24 hours after confirm or abandonment by a cleanup job.

### 4.5 transactions

| Column | Type | Notes |
| --- | --- | --- |
| account_id | uuid | |
| import_id | uuid | Allows rollback |
| posted_on | date | |
| amount_cents | bigint | Signed |
| balance_cents | bigint, nullable | If the bank provides it |
| raw_description | text | Never modified |
| clean_description | text | Output of the cleaner |
| merchant_id | uuid, nullable | |
| category_id | uuid, nullable | Null means uncategorised |
| category_source | enum | `user`, `user_rule`, `system_rule`, `model`, `none` |
| confidence | numeric(4,3), nullable | 0 to 1, only for `model` |
| needs_review | boolean | |
| explanation | jsonb | Which rule matched or top model terms |
| dedupe_hash | text | See section 6.5 |
| occurrence | int | Counter for genuinely identical rows on one day |
| is_transfer | boolean | Money between the user's own accounts |
| note | text, nullable | User note |

Unique constraint: `(account_id, dedupe_hash, occurrence)`.

Indexes:

* `(user_id, posted_on DESC)` for the list.
* `(user_id, category_id, posted_on)` for summaries.
* `(user_id, merchant_id, posted_on)` for recurring detection.
* GIN trigram index (`pg_trgm`) on `clean_description` for search.
* Partial index on `(user_id) WHERE needs_review` for the review queue.

### 4.6 merchants

| Column | Type | Notes |
| --- | --- | --- |
| canonical_name | text | For example "Woolworths" |
| aliases | text[] | Cleaned variants that map here |
| default_category_id | uuid, nullable | |

### 4.7 categories

| Column | Type | Notes |
| --- | --- | --- |
| name | text | |
| parent_id | uuid, nullable | Two levels at most |
| kind | enum | `expense`, `income`, `transfer` |
| colour_token | text | Token name, not a hex value |
| is_system | boolean | System categories cannot be deleted, only hidden |

Seeded categories: Groceries, Eating out, Transport, Fuel, Utilities, Rent and bond, Insurance, Medical, Education, Entertainment, Subscriptions, Shopping, Cash withdrawals, Bank fees, Interest, Salary, Other income, Transfers, Savings, Uncategorised.

### 4.8 rules

| Column | Type | Notes |
| --- | --- | --- |
| scope | enum | `user`, `system` |
| match_type | enum | `contains`, `starts_with`, `regex`, `merchant` |
| pattern | text | Regex patterns are length limited and compiled with a timeout |
| min_amount_cents, max_amount_cents | bigint, nullable | Optional amount band |
| category_id | uuid | |
| priority | int | Lower runs first within a scope |
| enabled | boolean | |
| hit_count | int | |

### 4.9 category_corrections

Each manual change by the user. Columns: `transaction_id`, `previous_category_id`, `new_category_id`, `features_snapshot` (jsonb, the cleaned text and amount band), `used_in_model_version` (nullable). This table is the training set for the user's model.

### 4.10 model_versions

Columns: `version` (int), `trained_at`, `n_samples`, `n_classes`, `metrics` (jsonb with accuracy, macro F1, per class F1, baseline accuracy), `artifact_path`, `artifact_sha256`, `is_active`, `seed`.

### 4.11 recurring_series

Columns: `merchant_id`, `category_id`, `cadence` (`weekly`, `fortnightly`, `monthly`, `quarterly`, `annual`), `typical_amount_cents`, `last_amount_cents`, `first_seen`, `last_seen`, `next_expected_on`, `status` (`active`, `price_changed`, `missed`, `ended`), `occurrences`, `confidence`, `user_state` (`auto`, `confirmed`, `dismissed`).

A link table `recurring_series_transactions` holds the member transactions.

### 4.12 anomalies

Columns: `transaction_id`, `kind` (`amount_outlier`, `new_merchant_large`, `possible_duplicate`, `fee_spike`), `score`, `reason` (plain English, generated), `status` (`open`, `dismissed`, `confirmed`).

### 4.13 audit_events

Columns: `user_id`, `at`, `action` (for example `login`, `import_confirm`, `export_data`, `erase_data`, `rollback`), `detail` (jsonb, no personal content), `prev_hash`, `hash`. The hash is SHA 256 over the previous hash and this event's canonical JSON. A verify endpoint walks the chain.

### 4.14 jobs

Columns: `kind`, `payload` (jsonb), `status` (`queued`, `running`, `succeeded`, `failed`, `cancelled`), `progress` (0 to 100), `message`, `attempts`, `max_attempts`, `run_after`, `locked_by`, `locked_at`, `result` (jsonb), `error`.

## 5. Accounts

* FR03: a user can create, rename and delete accounts. Deleting an account that has transactions requires an explicit confirmation flag and removes its transactions and imports.
* An account must have a unique name per user.

## 6. Import pipeline (FR04 to FR08)

### 6.1 Upload validation

* Accepted type: `.csv` only in v1. Check the extension, the sniffed content (no binary bytes) and size (default limit 10 MB, configurable).
* The file is read in memory or a private temp directory with a random name. The original name is only stored as a sanitised label.
* Reject files with more than 100,000 rows in v1.
* Reject with a clear error code and message, never a stack trace.

### 6.2 Encoding and dialect

* Detect encoding (UTF 8 with or without BOM, Windows 1252) and delimiter (comma, semicolon, tab).
* Handle quoted fields with embedded newlines.
* Strip leading and trailing metadata lines before the header when an adapter declares them.

### 6.3 Adapter interface

```python
class StatementAdapter(Protocol):
    id: str
    label: str

    def fingerprint(self, header: list[str], sample: list[list[str]]) -> float:
        """Return a score from 0 to 1 for how well this file matches."""

    def parse(self, rows: Iterable[list[str]]) -> Iterator[ParsedRow | RowError]:
        """Yield parsed rows or row level errors. Never raise for one bad row."""
```

* The importer asks each adapter for a fingerprint and uses the best score above 0.8.
* **Generic mapper** (always available): the user picks which column is the date, description, amount (or debit and credit), and optionally balance, plus the date format. The mapping can be saved to the account as a custom adapter.
* Which named bank adapter ships first is an open question in the main document. The architecture does not depend on it. Each adapter must ship with golden files made from synthetic data in that bank's layout.

### 6.4 Preview

* The API returns counts (new, duplicate, error), the date range, the first 50 rows of each state, and a list of errors with row numbers.
* Preview is read only and can be repeated.

### 6.5 Duplicate detection

* `dedupe_hash = sha256(account_id | posted_on | amount_cents | normalised_description)` where the description is lowercased with collapsed whitespace.
* Two genuinely identical transactions on the same day (for example two coffees) are legitimate. The importer counts identical hashes inside one file and assigns `occurrence` 1, 2, and so on.
* Importing an overlapping file: a row is a duplicate if `(hash, occurrence)` already exists for the account. The same file uploaded twice therefore adds nothing.
* Edge case to test: a file with two identical rows imported after a file that had one. Exactly one new row is added.

### 6.6 Confirm

* `POST /imports/{id}/confirm` requires an `Idempotency-Key` header.
* Inserts all `new` rows in one database transaction. On any failure, nothing is written.
* Repeating the same request with the same key returns the original result.
* After commit, a `post_import` job is queued.

### 6.7 Rollback (FR08)

* A confirmed import can be rolled back while no later import depends on its rows. Rollback deletes the import's transactions, any series and anomalies that become empty, and records an audit event.
* Corrections made on those transactions are deleted with them, and the user is warned before confirming.

## 7. Cleaning and categorisation (FR09 to FR14, FR28)

### 7.1 Description cleaning

Steps, in order, each a pure function with tests:

1. Unicode normalise and lowercase for matching (keep original casing for display).
2. Remove card and reference noise: long digit runs, dates inside the text, "POS PURCHASE", "CARD", "DEBIT ORDER", "IB PAYMENT", "ATM", terminal ids.
3. Remove trailing location tokens (known South African city and suburb list).
4. Collapse whitespace and trim.
5. Resolve merchant: exact alias match, then fuzzy match with `rapidfuzz` (token set ratio at or above 90), then create a new merchant candidate.

### 7.2 Layered categorisation

For each transaction, the first layer that decides wins:

| Order | Layer | Source value | Confidence | Review needed |
| --- | --- | --- | --- | --- |
| 1 | User corrections on this exact transaction | `user` | 1.0 | No |
| 2 | User rules (by priority) | `user_rule` | 1.0 | No |
| 3 | System rules (seeded patterns) | `system_rule` | 0.95 | No |
| 4 | Model prediction | `model` | model probability | Depends on threshold |
| 5 | Nothing matched | `none` | null | Yes |

Model thresholds:

* Probability at or above 0.85: categorise automatically.
* Between 0.50 and 0.85: assign the suggestion and set `needs_review`.
* Below 0.50: leave uncategorised and set `needs_review`.

Transfers: a transaction whose description matches the user's own account names, or two opposite amounts of equal size within 3 days across two accounts, is marked `is_transfer` and excluded from spending summaries.

### 7.3 The model

* Features: TF IDF on cleaned description (word and character n grams), amount band (log bucketed), sign, day of month bucket.
* Classifier: logistic regression (`saga` solver, class weights balanced), probabilities calibrated if enough data exists.
* Cold start: until the user has at least 200 labelled transactions (corrections plus confirmed rule matches), the model is not used and only rules apply. This is stated in the interface.
* Training data: the user's own corrections and rule matched transactions. No data from other users.
* Retraining is queued after every 25 new corrections, or on demand.
* Evaluation: stratified split with a fixed seed, accuracy and macro F1, compared with the rules only baseline. A new version becomes active only if its macro F1 is not worse than the active version by more than 2 percentage points.
* Registry: every version is stored with metrics and a checksum. Rollback to a previous version is one call (FR28).
* The explanation for a model decision lists the three most influential terms (coefficient times TF IDF value).

### 7.4 Learning from a correction

* Saving a correction stores a `category_corrections` row.
* The API response offers "create a rule from this" with a suggested pattern (the cleaned merchant name) and how many other transactions it would affect.
* If the user accepts, the rule is created and applied to existing matching, non user transactions in the same request, and a count is returned.

## 8. Insights (FR17 to FR21)

### 8.1 Summaries

* Monthly totals: money in, money out, net, by category, with a comparison to the previous month and a 12 month trend.
* Transfers and the `transfer` category are excluded from totals.
* Month boundaries use the account calendar. A configurable "month starts on day" setting (default 1) supports people paid on the 25th.

### 8.2 Recurring detection

Runs per merchant after each import:

1. Take the merchant's transactions sorted by date. Require at least 3 occurrences.
2. Compute gaps in days. Match the median gap to a cadence with tolerance: weekly 7 (plus or minus 1), fortnightly 14 (plus or minus 2), monthly 30 (plus or minus 4, with allowance for month end), quarterly 91 (plus or minus 7), annual 365 (plus or minus 10).
3. At least 70 percent of gaps must fall inside the tolerance.
4. The amount coefficient of variation must be at most 15 percent, or the merchant has a category known to vary (for example utilities), in which case amount is not required to be stable.
5. Set `next_expected_on` from the last date plus the cadence.
6. Status rules:
   * `price_changed`: latest amount differs from the previous typical amount by more than 5 percent.
   * `missed`: today is more than 7 days past `next_expected_on` and a later import covers that date.
   * `ended`: missed for three cycles.

### 8.3 Unusual charge detection

| Kind | Rule |
| --- | --- |
| `amount_outlier` | Within a category, the robust z score (median and MAD) is above 3.5 |
| `new_merchant_large` | First time seen merchant with an amount above the user's 95th percentile for that category |
| `possible_duplicate` | Same merchant and amount within 48 hours, not part of a recurring series |
| `fee_spike` | Monthly fees above twice the median of the previous six months |

Each anomaly stores a plain English reason, for example: "This is 4.2 times your usual spend on Fuel." Dismissed anomalies are not raised again for the same transaction.

### 8.4 Bank fees

* Fees are transactions in the Bank fees category (seeded rules cover monthly account fees, ATM and cash handling fees, card fees, and SMS notification fees).
* The insight returns monthly totals, a line item list grouped by fee type, and the change against the previous month.

## 9. Authentication and sessions (FR01, FR02)

* First run: if no user exists, `POST /auth/setup` creates one. After that, the endpoint returns 409.
* Passwords: minimum 12 characters, checked against a small common password list. Hashed with Argon2id.
* Sessions: short lived access token (15 minutes) and rotating refresh token (7 days), both in `httpOnly`, `Secure` (when HTTPS), `SameSite=Lax` cookies. Refresh tokens are stored hashed and a reused refresh token revokes the whole family.
* CSRF: a double submit token is returned in a readable cookie and must be echoed in the `X-CSRF-Token` header on every state changing request.
* Rate limiting: 5 failed logins per 15 minutes per email and IP, with a short exponential delay. Generic error text ("Email or password is incorrect").
* Logout revokes the refresh token.

## 10. API design

* Base path `/api/v1`. JSON only. Resource paths are lowercase and use underscores where needed. OpenAPI is generated and published at `/api/docs` in development.
* Errors follow RFC 9457 (problem details): `type`, `title`, `status`, `detail`, `code`, and `errors` (field level list when relevant). No stack traces.
* List endpoints use cursor pagination: `?limit=50&cursor=...`, returning `next_cursor`.
* Every response includes an `X-Request-ID`.
* All endpoints require authentication except `setup`, `login`, `health` and `ready`.

### 10.1 Endpoint list

| Method and path | Purpose | Requirement |
| --- | --- | --- |
| POST `/auth/setup` | Create first user | FR01 |
| POST `/auth/login` | Log in | FR02 |
| POST `/auth/refresh` | Rotate tokens | FR02 |
| POST `/auth/logout` | Log out | FR02 |
| GET `/me` | Current user and settings | FR02 |
| PATCH `/me` | Update settings | FR27 |
| GET, POST `/accounts` | List and create accounts | FR03 |
| PATCH, DELETE `/accounts/{id}` | Rename and delete | FR03 |
| GET `/adapters` | Available adapters | FR05 |
| POST `/imports` | Upload a file (multipart), returns import with detected adapter | FR04 |
| PUT `/imports/{id}/mapping` | Set generic column mapping | FR05 |
| GET `/imports/{id}/preview` | Counts, sample rows, errors | FR06 |
| POST `/imports/{id}/confirm` | Confirm (idempotent) | FR07 |
| POST `/imports/{id}/rollback` | Roll back | FR08 |
| GET `/imports` | Import history | FR08 |
| GET `/transactions` | List with filters, search and sort | FR15 |
| GET, PATCH `/transactions/{id}` | Detail and edit (category, note) | FR10 |
| POST `/transactions/bulk` | Bulk recategorise | FR16 |
| GET `/transactions/{id}/explain` | Why this category | FR11 |
| GET `/review` | Review queue | FR12 |
| POST `/review/{id}/accept` | Accept the suggestion | FR12 |
| POST `/review/{id}/skip` | Skip for now | FR12 |
| GET, POST `/categories` | List and create | FR10 |
| PATCH, DELETE `/categories/{id}` | Edit, hide or delete | FR10 |
| GET, POST `/rules` | List and create rules | FR14 |
| PATCH, DELETE `/rules/{id}` | Edit and delete | FR14 |
| POST `/rules/preview` | Show how many transactions a rule would affect | FR14 |
| POST `/rules/reapply` | Reapply rules to existing transactions | FR14 |
| GET `/model` | Active version, metrics, history | FR28 |
| POST `/model/retrain` | Queue retraining | FR13 |
| POST `/model/rollback` | Activate an older version | FR28 |
| GET `/recurring` | Series list | FR18 |
| PATCH `/recurring/{id}` | Confirm or dismiss | FR18 |
| GET `/anomalies` | Open anomalies | FR20 |
| PATCH `/anomalies/{id}` | Dismiss or confirm | FR20 |
| GET `/insights/summary` | Monthly summary and trend | FR17 |
| GET `/insights/categories` | Category breakdown | FR17 |
| GET `/insights/fees` | Fee insight | FR21 |
| GET `/insights/upcoming` | Expected recurring payments | FR18 |
| POST `/reports` | Queue a monthly report | FR22 |
| GET `/reports/{id}` | Report status and download | FR22 |
| GET `/export/transactions` | Safe CSV export | FR23 |
| POST `/privacy/export` | Queue a full data export | FR24 |
| POST `/privacy/erase` | Erase all data (requires password and confirmation text) | FR25 |
| GET `/audit` | Audit events and chain status | FR29 |
| GET `/jobs/{id}` | Job status and progress | FR30 |
| POST `/demo/load`, DELETE `/demo` | Load or remove demo data | FR26 |
| GET `/health` | Liveness | NFR13 |
| GET `/ready` | Readiness (database reachable, migrations current) | NFR13 |

### 10.2 Transaction list filters

`account_id`, `date_from`, `date_to`, `category_id` (multiple), `uncategorised` (boolean), `needs_review`, `min_amount_cents`, `max_amount_cents`, `direction` (`in`, `out`), `merchant_id`, `source`, `q` (text search), `sort` (`date`, `amount`, `description`, with `asc` or `desc`).

## 11. Reports and export (FR22, FR23)

* Reports are HTML templates (Jinja2 with autoescape on) rendered to PDF with the chosen engine. If wkhtmltopdf is used, layouts use `display: table` and never flexbox or grid.
* Report contents: month summary, category breakdown, top merchants, recurring payments, fees, flagged items.
* Charts in reports are pre rendered SVG.
* CSV export protects against formula injection: any text cell starting with `=`, `+`, `-`, `@`, tab or carriage return is prefixed with a single quote. Amounts are written as plain decimal numbers in rand.

## 12. Privacy features (FR24, FR25, FR29)

* **Export**: a job builds a ZIP with JSON files for every table the user owns plus a CSV of transactions. The download link is valid for 1 hour and the file is deleted afterwards.
* **Erase**: requires the current password and the typed confirmation text. Deletes all user rows (cascade), model files, report files and temporary files, then logs the user out. The audit chain keeps only a final event with no personal content. A test asserts that no row with the user's id remains in any table.
* **Audit**: sensitive actions are logged with hash chaining. `GET /audit` returns events and whether the chain verifies.
* **Logging**: structured JSON logs with request id. Descriptions, amounts and file contents are never logged at INFO or above. A redaction filter masks emails.

## 13. Synthetic data generator and demo mode (FR26)

* A seeded generator (`python -m app.tools.generate --seed 42 --months 12`) produces a fake person's statements.
* Ground truth: every generated transaction has a true category label, stored separately for evaluation.
* Realism: a pool of fictional merchants with noisy descriptor variants (terminal ids, city suffixes, truncated names), salary on the 25th, rent on the 1st, debit orders (insurance, gym, streaming, phone), irregular spend (groceries, fuel, eating out) with realistic amount distributions, monthly bank fees, and a few seeded oddities (a duplicate charge, a price increase, an unusually large purchase, a missed subscription).
* Output formats: one file per supported adapter layout plus the generic layout. Files are written to `data/synthetic/`.
* Demo mode loads this data under a clearly labelled demo account and can be removed in one call.
* Fictional merchants only. No real people's data.

## 14. Background jobs (FR30)

* Table backed queue. Workers claim jobs with `SELECT ... FOR UPDATE SKIP LOCKED`.
* Retries with exponential backoff up to `max_attempts` (default 3). A job that exceeds its time limit is marked failed.
* Handlers: `post_import`, `retrain_model`, `build_report`, `build_export`, `cleanup_staging`, `cleanup_files`.
* Handlers are idempotent. Running `post_import` twice for the same import changes nothing the second time.
* Progress is updated at stage boundaries (clean, categorise, recurring, anomalies).
* Optional cancel for report jobs.

## 15. Security requirements

| Area | Requirement |
| --- | --- |
| Authorisation | Every query filters by `user_id`. A test suite attempts to read and modify user B's data as user A on every resource and expects 404. |
| Input validation | Pydantic models with strict types, length limits, and enum checks. |
| Regex rules | Length limit (200 characters), compiled with a match timeout, and rejected if catastrophic backtracking is detected in a trial run. |
| File upload | Size limit, type sniffing, no execution, random temp names, deleted after processing. |
| SQL | ORM and parameterised queries only. No string built SQL. |
| Output | Jinja2 autoescape in reports. CSV formula protection. |
| Headers | `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control: no-store` on authenticated responses. |
| CORS | Disabled by default. The frontend is served from the same origin through a reverse proxy. |
| Secrets | Loaded from environment. `.env.example` has placeholders only. `gitleaks` runs in CI. |
| Dependencies | `pip-audit` in CI. Pinned versions with a lock file. |
| Static analysis | Bandit and Semgrep (Python rules) in CI. |
| Optional encryption | AES 256 GCM encryption of `raw_description` and `note` with a key from the environment. Stretch goal. Searching encrypted text is not supported when enabled, and this trade off is documented. |
| Transport | TLS required when hosted. Local mode uses HTTP on localhost only. |

## 16. POPIA mapping

See section 8 of the main document. Backend specific items:

* Data minimisation: no ID numbers, full account numbers or card numbers are stored. If a file contains a full account number column, the adapter drops it during parsing.
* Retention: staging rows deleted within 24 hours. Export files deleted within 1 hour of download or expiry.
* Subject rights: sections 12 (export and erase) and 4.10 (corrections) cover access, correction and deletion.

## 17. Testing requirements

| Level | What is tested |
| --- | --- |
| Unit | Money parsing, cleaning functions, rule matching, recurring and anomaly maths, hash chain |
| Property based | Amount round trips, dedupe invariants (importing any subset then the whole gives the whole once), date parsing |
| Golden file | Each adapter against its synthetic fixture: exact parsed output |
| API integration | Auth flows, import preview and confirm, idempotency, rollback, filters, pagination, bulk edit |
| Authorisation | Cross user access attempts on every resource |
| Security | CSV injection, oversized upload, wrong file type, malformed CSV, regex rule abuse |
| ML | Reproducible training with fixed seed, F1 above a threshold on the synthetic set, a regression test that fails if the model is worse than the rules only baseline |
| Privacy | Erase leaves no rows, export contains every table, logs contain no descriptions |
| Worker | Job retry, idempotent handlers, `SKIP LOCKED` with two workers |

Coverage target: 80 percent on `domain`, `adapters`, `services` and `ml`.

## 18. Performance requirements

| Operation | Target |
| --- | --- |
| Preview a 5,000 row file | Under 3 seconds |
| Confirm 5,000 rows | Under 5 seconds |
| Post import processing for 5,000 rows | Under 20 seconds |
| Transaction list page (50 rows, 100,000 rows in table) | p95 under 300 ms |
| Monthly summary | p95 under 200 ms |
| Model training on 20,000 labelled rows | Under 60 seconds |

Measured with a seeded benchmark script. Results go in `docs/VERIFICATION.md`.

## 19. Configuration

All settings are environment variables with typed validation at start up.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | none | PostgreSQL connection string |
| `SECRET_KEY` | none (required) | Token signing |
| `ENVIRONMENT` | `development` | `development`, `test`, `production` |
| `MAX_UPLOAD_MB` | `10` | Upload limit |
| `ACCESS_TOKEN_MINUTES` | `15` | |
| `REFRESH_TOKEN_DAYS` | `7` | |
| `MODEL_DIR` | `/data/models` | Model files |
| `REPORT_DIR` | `/data/reports` | Generated reports and exports |
| `FIELD_ENCRYPTION_KEY` | empty | Enables optional field encryption |
| `LOG_LEVEL` | `INFO` | |
| `TIMEZONE` | `Africa/Johannesburg` | |

## 20. Docker Compose services

| Service | Image or build | Notes |
| --- | --- | --- |
| `db` | `postgres:16` | Volume for data, health check |
| `api` | `./backend` | Runs migrations on start, then the server |
| `worker` | `./backend` | Same image, different command |
| `frontend` | `./frontend` | Static build served by a small web server, proxies `/api` to the API |

Volumes: `pgdata`, `appdata` (models, reports). The default compose file binds ports to `127.0.0.1` only.

## 21. Backend folder structure

```
backend/
├── app/
│   ├── api/            routers and schemas
│   ├── services/
│   ├── domain/
│   ├── adapters/
│   ├── ml/
│   ├── db/             models, repositories
│   ├── worker/
│   ├── core/
│   └── tools/          generator and maintenance commands
├── migrations/         Alembic
├── tests/
│   ├── unit/
│   ├── property/
│   ├── golden/
│   ├── api/
│   └── fixtures/
├── pyproject.toml
├── Dockerfile
└── README.md
```

## 22. Acceptance checklist

* [ ] Importing the same file twice adds zero rows.
* [ ] A failed confirm leaves zero rows.
* [ ] Repeating confirm with the same idempotency key returns the same result.
* [ ] User A cannot read, change or delete any of user B's data.
* [ ] A correction creates a corrections row and offers a rule.
* [ ] Model version is rejected if it is worse than the active one.
* [ ] Recurring detection finds at least 90 percent of seeded series, with no more than 5 percent false positives.
* [ ] CSV export neutralises formula injection.
* [ ] Erase leaves no rows for the user in any table.
* [ ] Audit chain verifies and fails after a tampered row in a test.
* [ ] CI green with lint, types, tests, gitleaks, pip audit and Bandit.
