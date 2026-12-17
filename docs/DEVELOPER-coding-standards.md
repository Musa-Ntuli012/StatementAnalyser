# Developer Coding Standards & Secure Development Guide

---

## 1. Core Coding Standards (Language-Agnostic)

### 1.1 Structure & Design
- **Single Responsibility Principle** — a function, class, or module should do one thing. If you need "and" to describe what it does, split it.
- **DRY, but not dogmatically** — duplication is cheaper than the wrong abstraction. Don't abstract until you've seen the same pattern three times.
- **Explicit over clever** — code is read far more often than it's written. Optimise for the next person understanding it in 30 seconds.
- **Separation of concerns** — keep data access, business logic, and presentation in distinct layers.
- **Fail fast, fail loud** — validate assumptions early (guard clauses, input validation) rather than letting bad data travel deep into the system.
- **Composition over inheritance** — prefer small, combinable pieces over deep class hierarchies.

### 1.2 Naming & Readability
- Names describe *intent*, not implementation (`activeUsers`, not `arr1`).
- Booleans read as questions: `isValid`, `hasPermission`, `canEdit`.
- Consistent casing per language convention.
- Avoid abbreviations that aren't universally obvious.

### 1.3 Error Handling
- Never swallow exceptions silently.
- Distinguish *expected* failures (bad input, not-found) handled gracefully, from *unexpected* failures logged with full context.
- Never leak stack traces, SQL, or internal paths to the end user.

### 1.4 Testing
- Unit tests for business logic, especially anything involving money, permissions, or state transitions.
- Integration tests for anything crossing a boundary (API, database, third-party service).
- Test the failure paths, not just the happy path.
- Don't delete or skip failing tests to unblock a deploy.

### 1.5 Version Control Hygiene
- Small, atomic commits with meaningful messages.
- Protected main/production branches; changes land via reviewed pull requests, even solo.
- `.gitignore` covers all secrets, `.env` files, build artefacts, and IDE config before the first commit.

### 1.6 Documentation
- A README that lets a stranger run the project in under 5 minutes.
- Comments explain *why*, not *what*.
- Architectural decisions recorded somewhere durable (an ADR file, a spec doc).

---

## 2. Security Standards: OWASP Top 10 (2025)

| # | Category | What it covers | What to do about it |
|---|----------|----------------|---------------------|
| A01 | **Broken Access Control** | Missing authorization checks, IDOR, privilege escalation, CORS misconfig. Still the #1 risk, found in the vast majority of tested applications. | Every query that touches a resource by ID must verify the requesting user *owns or is authorized for* that resource. Deny by default; allow-list explicitly. |
| A02 | **Security Misconfiguration** | Default credentials, verbose error messages, missing security headers (CSP, HSTS, X-Frame-Options), publicly exposed storage buckets. | Harden defaults before shipping. Turn off debug/verbose modes in production. Automate a config-diff check between dev and prod. |
| A03 | **Software Supply Chain Failures** | Malicious or hallucinated packages, compromised maintainers, tampered build pipelines. | Pin dependency versions, verify every package actually exists and is maintained, use lockfiles, run SCA tooling in CI. |
| A04 | **Injection** | SQL/NoSQL/command injection, XSS. | Parameterised queries / prepared statements always. Escape output by context (HTML, JS, SQL, shell). |
| A05 | **Insecure Design** | Missing security controls at the architecture level (e.g. no rate limiting on login). | Threat-model new features before writing code. |
| A06 | **Vulnerable and Outdated Components** | Unpatched libraries and frameworks, including transitive dependencies. | Automated dependency scanning (Dependabot, Snyk, `npm audit`), a patching cadence, an SBOM for production. |
| A07 | **Authentication Failures** | Weak password policy, missing MFA, predictable session tokens, JWTs accepting `alg: none`. | Cryptographically random session tokens (64+ bits entropy), explicit JWT algorithm allow-listing, secure/HttpOnly/SameSite cookie flags, session timeouts. |
| A08 | **Software or Data Integrity Failures** | Insecure deserialization, tampered CI/CD pipelines, unsigned updates. | Verify signatures on dependencies and build artefacts; lock down write access to CI/CD config. |
| A09 | **Security Logging and Alerting Failures** | No visibility into attacks because nothing meaningful is logged or alerted on. | Log authentication attempts and authorization denials with user/timestamp/outcome. Never log passwords, tokens, or personal data. Alert on repeated failed logins and privilege-escalation attempts. |
| A10 | **Mishandling of Exceptional Conditions** | Error handling and edge cases that leak sensitive data or push the app into an exploitable state. | Generic error messages to users, detailed errors to logs only. Design and test failure paths, not just happy paths. |

**Minimum tooling stack:**
- **SAST** (Semgrep, SonarQube) — catches injection and crypto issues before commit.
- **SCA** (`npm audit`, Snyk, OWASP Dependency-Check) — catches vulnerable/hallucinated dependencies.
- **DAST** (OWASP ZAP) — catches access control and misconfiguration issues at runtime.
- **Secrets scanner** (gitleaks, TruffleHog) — on every commit, not just before release.

---

## 3. Data Handling & Privacy

- **Collect the minimum necessary.** Every field stored is a field you must secure and be accountable for.
- **Encrypt sensitive data at rest and in transit** (TLS everywhere; field-level encryption for ID numbers, financial data, health data).
- **Separate authentication data from application data** — password hashes (bcrypt/argon2) live in a tightly access-controlled store.
- **Row-level access control must be explicit, not assumed.** Never rely on the backend "just not exposing" a record — enforce it at the data layer too.
- **South African context (POPIA):** a lawful basis for processing, purpose limitation, a documented retention policy, breach notification procedures, and an appointed Information Officer where applicable.
- **Audit trails.** Who accessed or changed what, and when, should be reconstructable — especially for anything with financial or contractual weight.

---

## 4. Practical Development Workflow

1. **Design first, even briefly.** A short spec or diagram of data flow and trust boundaries before writing code.
2. **Write the code.**
3. **Review as if it's someone else's work.**
4. **Automated gate before merge:** lint → SAST → SCA/dependency check → secrets scan → tests.
5. **Manual review of anything touching auth, access control, payments, or personal data.**
6. **Deploy behind hardened defaults:** no debug mode, security headers on, least-privilege service accounts, secrets in a vault/environment manager.
7. **Log and monitor** so issues surface from your own alerts, not a researcher's disclosure or a customer complaint.
8. **Patch on a cadence** — vulnerable dependencies are a moving target.

---

## 5. Quick Reference

- **Code quality:** single responsibility, explicit over clever, tested failure paths, documented decisions.
- **Security baseline:** OWASP Top 10 2025 — access control and misconfiguration are the top two risks by a wide margin.
- **Data handling:** minimum collection, encryption at rest/in transit, explicit row-level access control, POPIA-aligned governance where applicable.
