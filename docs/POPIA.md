# POPIA and privacy notes

Statement Analyser is designed for one person running the application locally. It processes transaction dates, descriptions, amounts, balances, category decisions and account labels solely to produce that person's financial insights.

## Principles

- **Accountability:** the project owner and purpose are documented in the requirements.
- **Processing limitation:** no bank credentials, ID numbers or full account numbers are requested.
- **Purpose specification:** imported data is used only for local statement analysis.
- **Further processing:** no shared model training, advertising, analytics or sale of information.
- **Information quality:** original descriptions remain unchanged; users can correct generated categories.
- **Openness:** this document and the interface describe storage, exports and erasure.
- **Security safeguards:** Argon2id passwords, opaque hashed sessions, user-scoped queries, throttled login, restricted cookies and audit events.
- **Participation:** complete data export and full erasure are available in Settings.

## Storage and retention

Application records are stored in PostgreSQL. Local model files and reports use a protected application volume. Import staging rows are cleaned after 24 hours for completed, failed or rolled-back imports. Expired sessions and old login-attempt records are removed by worker maintenance.

Data is retained until the local user deletes it, removes an import where supported, uses full erasure, or deletes the Docker volumes.

## Data leaving the machine

The default build makes no analytics or statement-processing requests to third parties. Package installation and container image pulls require internet access, but imported statement contents are not part of those requests.

## Hosted deployments

A hosted deployment changes the risk and legal context. Before hosting, define the responsible party/operator relationship, information officer responsibilities, data residency, operator agreements, retention schedule, breach response, TLS termination, backup encryption and access-monitoring process.

This document is an engineering description, not legal advice.
