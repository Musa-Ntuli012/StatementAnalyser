# Statement Analyser: Main Requirements

Working title: Statement Analyser
Version: 0.1 (draft)
Date: 17 December 2026
Owner: Musa Ntuli
Companion documents: `02_Backend_Requirements.md` and `03_Frontend_Requirements.md`

---

## 1. Purpose

Statement Analyser is a privacy first tool that turns a South African bank statement export into clear answers: where the money went, what recurs every month, what looks unusual and how much the bank charged in fees. It never connects to a bank and never asks for banking credentials. The user imports a statement file, and everything is analysed on their own machine.

It is also a portfolio project. It must be advanced enough to show real engineering (data pipelines, a learning categoriser, background jobs, tests and CI), and honest enough that every claim on a CV can be demonstrated.

## 2. Problem statement

Most budgeting apps fail in one of two ways. Either they need a live connection to the bank, which many people do not want to grant, or they rely on typing every transaction in by hand, which people stop doing within weeks. Bank apps show transactions but give little insight: they rarely flag a subscription that quietly increased, a duplicate charge, or a month where fees spiked.

Importing a statement removes the data entry problem and needs no bank connection. The value is in what the software does after the import: cleaning messy descriptions, categorising accurately, learning from corrections, and surfacing the few things that deserve attention.

## 3. Goals and non goals

### Goals

* G1. Import statements from South African banks with no typing and no bank login.
* G2. Categorise transactions accurately, improve from the user's corrections, and always show why.
* G3. Detect recurring payments (debit orders, subscriptions) and changes in them.
* G4. Flag unusual charges with a plain English explanation.
* G5. Track bank fees as their own insight.
* G6. Keep all data private by default, in line with POPIA.
* G7. Be a credible, well tested, documented portfolio project.

### Non goals (version 1)

* Connecting to banks, open banking APIs or screen scraping.
* Investment tracking, tax filing, payroll or invoicing.
* Multi currency support. Everything is in South African Rand (ZAR).
* A native mobile app. The web interface must work on a phone browser, but there is no app.
* Multi user hosted service. The data model supports multiple users, but version 1 is designed for one person running it locally.

## 4. Users and scenarios

### Primary persona: Thandi, 27, salaried employee

She has a cheque account and a credit card. She wants to know why she is short at month end. She will export a CSV from her bank app once a month.

Scenarios:

1. She imports her last three months and sees spending by category within a minute.
2. She finds a subscription that rose in price and cancels it.
3. She corrects a miscategorised transaction once, and similar ones are fixed automatically afterwards.
4. She sees that bank fees doubled in March and finds out why.

### Secondary persona: the developer (Musa)

He uses the tool on his own statements, and needs a demo mode with synthetic data so screenshots and the public repository never contain real transactions.

## 5. Scope

### Must have (MVP, 2 weeks)

* CSV import with bank adapters and a generic column mapping fallback.
* Duplicate safe re imports.
* Description cleaning and merchant normalisation.
* Layered categorisation: user rules, system rules, learning model.
* Review queue for low confidence transactions.
* Transaction list with search, filters and inline editing.
* Monthly summary and category breakdown.
* Recurring payment detection.
* Unusual charge detection with explanations.
* Bank fee insight.
* Local authentication, privacy export and full data erase.
* Synthetic data generator and demo mode.
* Automated tests and continuous integration.

### Should have

* Monthly report export (HTML and PDF).
* Safe CSV export of transactions.
* Model evaluation page and rollback.
* Privacy mode that hides amounts for demos.

### Could have (stretch)

* PDF statement import.
* Second named bank adapter.
* Row level security for multi user isolation.
* Field level encryption of descriptions.
* Calendar view of upcoming recurring payments.

### Won't have (this version)

* Bank connections, push notifications, sharing between users, forecasting.

## 6. Functional requirements summary

Full detail lives in the backend and frontend documents. Priority: M = Must, S = Should, C = Could.

| ID | Requirement | Priority | Backend section | Frontend screen |
| --- | --- | --- | --- | --- |
| FR01 | First run setup creates the single local account | M | 9 | S01 |
| FR02 | Log in and log out with secure sessions | M | 9 | S02 |
| FR03 | Create and manage accounts (cheque, savings, credit card) | M | 5 | S11 |
| FR04 | Upload a CSV statement file | M | 6 | S04 |
| FR05 | Auto detect the bank format, or map columns manually | M | 6 | S04 |
| FR06 | Preview rows, errors and duplicates before confirming | M | 6 | S04 |
| FR07 | Confirm an import transactionally and idempotently | M | 6 | S04 |
| FR08 | Roll back a confirmed import | S | 6 | S11 |
| FR09 | Clean descriptions and normalise merchants | M | 7 | S05 |
| FR10 | Categorise with user rules, system rules, then the model | M | 7 | S05, S07 |
| FR11 | Show confidence and an explanation for each category | M | 7 | S05, S06 |
| FR12 | Review queue for uncertain transactions | M | 7 | S06 |
| FR13 | Learn from corrections and retrain the model | M | 7 | S07 |
| FR14 | Create a rule directly from a correction | M | 7 | S05, S06 |
| FR15 | Search, filter, sort and page through transactions | M | 10 | S05 |
| FR16 | Bulk recategorise transactions | M | 10 | S05 |
| FR17 | Monthly summary, category breakdown and 12 month trend | M | 8 | S03 |
| FR18 | Detect recurring payments and their next expected date | M | 8 | S08 |
| FR19 | Flag price increases and missed recurring payments | M | 8 | S08 |
| FR20 | Flag unusual charges with a plain English reason | M | 8 | S09 |
| FR21 | Bank fee insight with trend and line items | M | 8 | S09 |
| FR22 | Monthly report as HTML and PDF | S | 11 | S10 |
| FR23 | Safe CSV export | S | 11 | S05, S10 |
| FR24 | Export all personal data | M | 12 | S11 |
| FR25 | Erase all personal data | M | 12 | S11 |
| FR26 | Synthetic data generator and demo mode | M | 13 | S01, S11 |
| FR27 | Privacy mode that masks amounts | S | n/a | all |
| FR28 | Model metrics page with retrain and rollback | S | 7 | S07 |
| FR29 | Audit trail of sensitive actions | S | 12 | S11 |
| FR30 | Background jobs with visible progress | M | 14 | S04, S07 |

## 7. Non functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR01 | Performance | A 5,000 row file reaches the preview step within 3 seconds and confirms within 5 seconds. |
| NFR02 | Performance | Categorising 5,000 transactions takes under 2 seconds on a typical laptop. |
| NFR03 | Performance | The transaction list responds in under 300 ms at the 95th percentile with 100,000 rows. |
| NFR04 | Privacy | No statement data leaves the machine. No analytics, tracking or third party calls in the default build. |
| NFR05 | Privacy | Real statement data is never committed to the repository, logged at normal log levels, or sent to any external service. |
| NFR06 | Security | Follows OWASP ASVS level 1 for authentication, session management, validation and file upload handling. |
| NFR07 | Reliability | Imports are atomic: a failed import leaves no partial data. Importing the same file twice adds nothing. |
| NFR08 | Accuracy | The categoriser must beat the rules only baseline on a held out set, and the evaluation must be reproducible with a fixed seed. |
| NFR09 | Accessibility | WCAG 2.2 level AA for all screens, including keyboard only use. |
| NFR10 | Usability | A new user can go from first run to a useful dashboard in under 5 minutes. |
| NFR11 | Maintainability | Strict typing (mypy and TypeScript strict), linting, and at least 80 percent test coverage on core modules. |
| NFR12 | Portability | Runs with one command (`docker compose up`) on Windows, macOS and Linux. |
| NFR13 | Observability | Structured logs with a request ID and no personal data. Health and readiness endpoints. |
| NFR14 | Documentation | README with screenshots (taken in demo mode), architecture notes, setup steps and a privacy statement. |

## 8. Privacy and POPIA

Statement Analyser processes personal information as defined by POPIA. Even when run locally, it is built as if it were a regulated product.

| POPIA principle | How the product meets it |
| --- | --- |
| Accountability | The owner is documented. A short `docs/POPIA.md` states what is processed and why. |
| Processing limitation | Only fields needed for analysis are stored. No ID numbers, full account numbers or login details. |
| Purpose specification | Data is used only to produce the user's own insights. |
| Further processing limitation | No secondary use, no training of shared models. The model is trained only on the user's own data. |
| Information quality | Users can correct categories and delete imports. Raw descriptions are never altered, only cleaned copies. |
| Openness | A plain language privacy screen explains what is stored and where. |
| Security safeguards | Argon2id passwords, httpOnly cookies, encrypted transport when hosted, optional field encryption, hash chained audit log. |
| Data subject participation | One click export of all data and one click erase of all data. |

Hosted deployments (not in scope for v1) would also need an operator agreement, a breach response plan and a data residency decision. These are listed in the open questions.

## 9. System overview

```
Browser (React frontend)
        |
        |  HTTPS, JSON, httpOnly cookie session
        v
FastAPI backend ---- background worker (same codebase, separate process)
        |                         |
        +------- PostgreSQL ------+
        |
        +------- model files (joblib) on a protected volume
```

Data flow for an import:

1. The user uploads a CSV. The API validates and stores it temporarily.
2. An adapter is detected, and rows are parsed into a staging table with row level errors.
3. The preview shows new rows, duplicates and errors.
4. On confirm, rows are inserted in one transaction.
5. A background job cleans descriptions, normalises merchants, categorises, then runs recurring and unusual charge detection.
6. The frontend polls the job and shows progress, then the review queue.

## 10. Technology stack

| Layer | Choice | Notes |
| --- | --- | --- |
| Backend language | Python 3.12 | Strict typing with mypy |
| Backend framework | FastAPI, Pydantic v2 | OpenAPI generated |
| Database | PostgreSQL 16 | SQLAlchemy 2 and Alembic migrations |
| Data and ML | pandas, sklearn, rapidfuzz | Models saved with joblib |
| Background jobs | Postgres backed queue | `FOR UPDATE SKIP LOCKED`, no extra broker |
| Frontend | React 18, TypeScript (strict), Vite | Hand built design system |
| Frontend data | TanStack Query, TanStack Table and Virtual | Recharts for charts |
| Testing | pytest, Hypothesis, Vitest, Testing Library, Playwright | Plus axe for accessibility |
| Packaging | Docker Compose | db, api, worker, frontend |
| CI | GitHub Actions | Lint, type check, test, security scans |

## 11. Data overview

Core entities: user, account, import, transaction, merchant, category, rule, category correction, model version, recurring series, anomaly, job, audit event. Full table definitions are in the backend document.

Money is stored as integer cents (a signed number: negative means money out). Floating point is never used for money.

## 12. Delivery plan (two weeks)

| Day | Focus | Done when |
| --- | --- | --- |
| 1 | Repo, Docker Compose, CI skeleton, database schema and migrations | `docker compose up` starts all services and CI is green |
| 2 | Money handling, synthetic data generator, generic CSV adapter | Generator produces 12 months of fake statements with labels |
| 3 | Import pipeline: staging, preview, dedupe, confirm | Importing the same file twice adds zero rows |
| 4 | Description cleaning, merchant normalisation, system rules | Rules only categorisation reported on the synthetic set |
| 5 | Auth, accounts, transaction list API | User A cannot read user B (tested) |
| 6 | Frontend shell, design system, login, import wizard | A file can be imported through the UI |
| 7 | Transactions screen, filters, inline edit, rules from corrections | Corrections persist and create rules |
| 8 | Learning categoriser, evaluation, review queue | Model beats the rules only baseline and the review queue works |
| 9 | Recurring detection, unusual charge detection, fee insight | Detectors pass tests on generated series |
| 10 | Dashboard, insights, categories and rules screen | Dashboard matches API summaries |
| 11 | Reports, export, privacy export and erase | Erase leaves nothing behind (tested) |
| 12 | Hardening: security scans, accessibility pass, performance check | NFR targets met or documented |
| 13 | README, screenshots in demo mode, architecture notes | A stranger can run it from the README |
| 14 | Buffer, bug fixes, tag release v0.1.0 | CI green and demo recorded |

If time runs short, cut in this order: PDF reports, model rollback, privacy mode, field encryption. Never cut tests, the dedupe safety or the privacy features.

## 13. Quality strategy

* Tests at four levels: unit, adapter golden file, API integration and one end to end flow.
* Synthetic data with ground truth labels, so categoriser quality is measurable.
* The CI pipeline blocks merges on lint, type check, tests, secret scanning and dependency audit.
* A short `docs/VERIFICATION.md` records what was tested and the results.

## 14. Repository structure

```
statement_analyser/
├── backend/
├── frontend/
├── docs/
│   ├── POPIA.md
│   ├── VERIFICATION.md
│   └── architecture.md
├── data/
│   └── synthetic/            # generated fake statements only
├── docker-compose.yml
├── .github/workflows/ci.yml
└── README.md
```

Conventions: small commits with clear messages, a short pull request description for each feature branch even when working alone, and no real data in any commit.

## 15. Success criteria

* A stranger can clone the repo, run one command and see a populated dashboard in demo mode.
* Importing the same file twice adds zero rows.
* The categoriser reaches at least 85 percent accuracy on a held out synthetic set and beats the rules only baseline. It is also checked on the author's own anonymised statements locally, and the result is described honestly.
* Recurring detection finds at least 90 percent of the seeded recurring series in synthetic data, with no more than 5 percent false positives.
* Core module coverage is at least 80 percent and CI is green.
* Accessibility checks report no serious or critical issues on the main screens.
* The README, architecture notes and privacy statement exist and are accurate.

## 16. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Bank CSV formats vary and change | Imports break | Adapter interface, golden file tests, generic mapping fallback |
| Synthetic accuracy looks better than real accuracy | Overclaiming | Evaluate on real anonymised data locally and report both honestly |
| Scope too large for two weeks | Unfinished project | Strict MVP cut list in section 12 |
| Real data leaks into the repo or logs | Privacy breach | gitleaks, log redaction, `.gitignore` rules, review before each push |
| ML model is a black box | Hard to trust or explain | Rules first, show confidence, show top contributing words |
| Over reliance on AI generated code | Cannot explain it in an interview | Write the categoriser and tests by hand, review everything else line by line |

## 17. CV and portfolio claims policy

* Do not list the project until it runs, has tests and has a README.
* Claim only what exists. For example: "Python, FastAPI, PostgreSQL, pandas, sklearn, Docker" once those are in the code.
* Do not quote accuracy numbers on the CV unless they are reproducible from the repository. State whether they come from synthetic or real data.
* Label it a personal project.

## 18. Open questions

1. Which bank is the first named adapter? (It should be the bank whose export the author has.)
2. Final product name.
3. Will it ever be hosted? If yes, an operator agreement, data residency and a breach plan are needed.
4. PDF reports: use WeasyPrint or wkhtmltopdf? (If wkhtmltopdf, report layouts use `display: table`, not flexbox.)
5. Is field level encryption of descriptions required in v1 or a stretch goal?

## 19. Glossary

| Term | Meaning |
| --- | --- |
| Adapter | Code that understands one bank's CSV layout |
| Staging | A temporary table holding parsed rows before the user confirms |
| Dedupe | Skipping rows that were already imported |
| Merchant | The cleaned name of who was paid or who paid |
| Debit order | A recurring payment taken by a company |
| Recurring series | A set of transactions detected as one repeating payment |
| Review queue | Transactions the categoriser is not confident about |
| Anomaly | A transaction flagged as unusual |
| ZAR | South African Rand |
| POPIA | Protection of Personal Information Act |
