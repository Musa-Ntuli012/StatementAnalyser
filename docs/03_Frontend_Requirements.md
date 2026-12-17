# Statement Analyser: Frontend Requirements

Version: 0.1 (draft)
Date: 17 December 2026
Companion documents: `01_Main_Requirements.md` and `02_Backend_Requirements.md`

Requirement IDs (FR and NFR) refer to the main requirements document. Screen IDs (S01 to S12) are used across all three documents.

---

## 1. Scope and principles

The frontend is a single page web application that runs in a desktop or phone browser. It talks only to the backend API.

Design principles:

1. **Calm and trustworthy.** This is people's money. No gimmicks, no alarming colour, no guilt.
2. **Answers first.** Every screen opens with the one thing the user most likely wants to know.
3. **Always explain.** Any automatic decision (category, flag, recurring) can be explained in one click.
4. **Never lose work.** Corrections save instantly and can be undone.
5. **Private by default.** Privacy mode, no tracking, no tokens in storage.
6. **Keyboard first.** Every action is reachable without a mouse.

## 2. Technology

| Concern | Choice |
| --- | --- |
| Framework | React 18, TypeScript with `strict` on |
| Build | Vite |
| Routing | React Router |
| Server state | TanStack Query |
| Tables | TanStack Table with TanStack Virtual for long lists |
| Charts | Recharts, wrapped in our own accessible chart components |
| Forms | React Hook Form with Zod schemas |
| Styling | CSS variables (design tokens) with CSS modules. No UI kit. |
| Unit and component tests | Vitest, React Testing Library, MSW for API mocks |
| End to end | Playwright |
| Accessibility checks | axe (in component tests and in Playwright) |
| API types | Generated from the backend OpenAPI document |

## 3. Design system

### 3.1 Typography

| Role | Font | Use |
| --- | --- | --- |
| Display and headings | Cormorant Garamond | Page titles, section headings, large totals |
| Body and interface | Montserrat | Text, labels, buttons, menus |
| Numbers and codes | DM Mono | Amounts in tables, dates, ids, shortcut hints |

Scale (rem): 0.75, 0.875, 1, 1.125, 1.375, 1.75, 2.25, 3. Base size 16 px. Body line height 1.5. Fonts are self hosted, not loaded from a third party, so no request leaves the machine.

### 3.2 Colour tokens (dark theme default)

| Token | Value | Use |
| --- | --- | --- |
| `--bg` | `#141414` | Page background |
| `--surface` | `#1B1B1B` | Cards, tables |
| `--surface-raised` | `#222222` | Drawers, menus |
| `--border` | `#2E2E2E` | Hairline borders |
| `--text` | `#EDEAE3` | Primary text |
| `--text-muted` | `#A39F95` | Secondary text |
| `--gold` | `#C8A24A` | Accent, primary buttons, focus ring |
| `--gold-strong` | `#E0BC63` | Hover state |
| `--positive` | `#7FB28A` | Money in |
| `--negative` | `#D98C7A` | Money out |
| `--warning` | `#D9B35C` | Attention |
| `--danger` | `#E06A5A` | Destructive actions |

A light theme is a should have. If built, it redefines the same tokens and follows the system setting, with a manual switch.

Contrast: text on background must meet 4.5 to 1, large text and interface borders 3 to 1. Colour is never the only carrier of meaning (see 3.6).

Chart categorical palette: ten muted hues derived from the gold and neutral family, validated for contrast on `--surface`, with a patterned fill option for colour blind users.

### 3.3 Layout and shape

* Spacing scale in 4 px steps (4, 8, 12, 16, 24, 32, 48, 64).
* Hairline 1 px borders, no drop shadows. Elevation is shown by a lighter surface colour and a border.
* Corner radius 2 px.
* Focus ring: 2 px solid `--gold` with a 2 px offset, always visible.
* Motion: 150 ms ease for state changes. All non essential motion is disabled when `prefers-reduced-motion` is set.

### 3.4 Breakpoints

| Name | Width | Behaviour |
| --- | --- | --- |
| Phone | 360 to 767 px | Bottom tab bar, single column, tables become cards |
| Tablet | 768 to 1023 px | Collapsed icon rail, two columns where useful |
| Laptop | 1024 to 1279 px | Left sidebar, full tables |
| Desktop | 1280 to 1535 px | Sidebar, content max width 1200 px |
| Wide | 1536 px and above | Content centred, max width 1400 px |

### 3.5 Money and date formatting

* Currency is formatted with `Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" })`, giving for example `R 1 234,56`.
* Money out is shown in parentheses with a downward arrow and the word "out" for screen readers, for example `(R 249,00)`. Money in is shown with an upward arrow and the word "in".
* Numbers in tables are right aligned, in DM Mono, with tabular figures.
* Dates are shown as `12 Dec 2026` (and relative text such as "3 days ago" only where it helps).
* Privacy mode replaces every amount with `R ••••`, in the interface, charts and exports from the screen.

### 3.6 Accessibility rules (apply to every screen)

* WCAG 2.2 level AA.
* Semantic landmarks: one `header`, `nav`, `main`. Skip link as the first focusable element.
* Every interactive element has an accessible name and a visible focus state.
* Tables use real `table` markup with headers and `scope`. Virtualised lists keep correct row counts through `aria-rowcount`.
* Status and meaning are never colour only: category chips have text, direction has arrow and word, charts have a data table alternative.
* Live regions announce toasts, import progress and results of bulk actions.
* Dialogs and drawers trap focus, close on Escape and return focus to the trigger.
* Touch targets at least 44 by 44 px on phone.
* Forms: labels always visible (no placeholder only labels), errors linked with `aria-describedby`, error summary on submit.
* Zoom to 200 percent and text spacing changes cause no loss of content.

## 4. Application shell and navigation

### 4.1 Routes

| Route | Screen |
| --- | --- |
| `/setup` | S01 First run setup |
| `/login` | S02 Log in |
| `/` | S03 Dashboard |
| `/import` | S04 Import wizard |
| `/transactions` | S05 Transactions |
| `/review` | S06 Review queue |
| `/categories` | S07 Categories and rules |
| `/recurring` | S08 Recurring payments |
| `/insights` | S09 Insights and fees |
| `/reports` | S10 Reports |
| `/settings` | S11 Settings and privacy |

Route paths use no hyphens. Unknown routes show the S12 not found state. Unauthenticated users are redirected to `/login` (or `/setup` when no user exists), and returned to their original page after login.

### 4.2 Shell

* **Sidebar (laptop and up):** product name, then Dashboard, Import, Transactions, Review (with a count badge), Categories, Recurring, Insights, Reports, Settings. The current item uses a gold left border and `aria-current="page"`.
* **Bottom tab bar (phone):** Dashboard, Transactions, Import (centre, emphasised), Review, More.
* **Top bar:** account switcher ("All accounts" or one account), privacy mode toggle, demo mode badge when active, user menu (log out).
* **Global shortcuts:** `g d` dashboard, `g t` transactions, `g r` review, `g i` import, `/` focus search, `p` toggle privacy mode, `?` open the shortcut help dialog. Shortcuts are ignored while typing in a field.

### 4.3 Shared components

| Component | Notes |
| --- | --- |
| Button | Primary (gold), secondary (outlined), quiet, destructive. Loading state keeps width. |
| MoneyText | Formats, adds arrow and sr only word, respects privacy mode |
| CategoryChip | Text with a small colour mark, never colour only |
| ConfidenceBadge | Shows `High`, `Check`, or `Low` with a percentage in a tooltip and an sr text |
| DataTable | Sorting, virtualisation, sticky header, row selection, keyboard navigation |
| Drawer and Dialog | Focus trapped, Escape to close |
| Toast | Polite live region, with Undo where applicable |
| EmptyState | Illustration free, one sentence and one action |
| ErrorState | Plain message, a retry button, and the request id for support |
| Skeleton | For loading, sized like the final content |
| StepProgress | Used by the import wizard and long jobs |
| ChartFrame | Title, description, chart, and a "View as table" toggle |

## 5. Screens

Every screen below lists: purpose, layout, data, states, interactions, validation, accessibility and acceptance criteria.

### S01 First run setup (`/setup`) (FR01, FR26)

**Purpose:** create the single account and decide how to start.

**Layout:** centred card, 480 px max width. Product name in Cormorant Garamond, one sentence about privacy ("Your statements stay on this computer. Nothing is sent anywhere.").

**Fields:** display name, email, password, confirm password. A show password toggle.

**Actions:** "Create account" (primary). Below it, a quiet button "Explore with demo data" that creates the account and loads demo data.

**Validation:** password at least 12 characters with a strength meter (text, not colour only), passwords match, email format. Errors are shown inline and in a summary.

**States:** submitting (button disabled with spinner), server error (summary), already set up (redirect to login).

**API:** `POST /auth/setup`, optionally `POST /demo/load`.

**Acceptance:**
* A user can create an account with the keyboard only.
* After creation the user lands on the dashboard with a welcome empty state, or on a populated dashboard in demo mode.

### S02 Log in (`/login`) (FR02)

**Layout:** same card pattern as S01.

**Fields:** email, password, show password toggle.

**Actions:** "Log in". No "forgot password" in v1 (local single user); help text explains how to reset using the command line tool.

**States:** invalid credentials (generic message, focus returns to the email field), rate limited (message with minutes remaining), session expired (banner "Your session ended. Please log in again.").

**API:** `POST /auth/login`.

**Acceptance:** failed login never reveals whether the email exists. Token refresh happens silently, and a failed refresh redirects to login with the session expired banner.

### S03 Dashboard (`/`) (FR17, FR18, FR20, FR21)

**Purpose:** answer "how am I doing this month and what needs my attention?" in under 10 seconds.

**Header:** page title "Overview", month selector (previous, next, and a menu for earlier months), and the account switcher state.

**Layout (desktop, 12 column grid):**

| Row | Tiles |
| --- | --- |
| 1 | **Money in** (3 cols), **Money out** (3 cols), **Net** (3 cols), **Fees** (3 cols). Each shows the total, the change against last month in words ("R 320 more than last month"), and a small sparkline. |
| 2 | **Spending by category** (7 cols): horizontal bar chart of the top 8 categories, with an "Other" bar. **Needs attention** (5 cols): list combining review queue count, open unusual charges, and price changes, each linking to its screen. |
| 3 | **12 month trend** (8 cols): money in versus out per month. **Upcoming** (4 cols): next 5 expected recurring payments with dates and amounts. |

On tablet the grid becomes two columns, and on phone a single column with tiles in the order: Needs attention, totals, categories, upcoming, trend.

**Data:** `GET /insights/summary`, `GET /insights/categories`, `GET /insights/upcoming`, `GET /anomalies`, `GET /review` (count only).

**States:**
* No data: empty state "Import your first statement" with a primary button to `/import`, and a secondary "Try demo data".
* Loading: skeleton tiles.
* Partial failure: a failed tile shows its own error with retry, others still render.
* Job running: a slim banner "Analysing your transactions, 62 percent" with live progress.

**Interactions:** clicking a category bar opens `/transactions` filtered to that category and month. Clicking a tile title goes to its screen. Charts have a "View as table" toggle.

**Accessibility:** each chart has a text summary ("Groceries was your largest category at R 4 120, 22 percent of spending"). Sparklines are decorative (`aria-hidden`) because the change is in words.

**Acceptance:**
* Dashboard totals equal the sum of the transactions shown when drilling into the same filters.
* Transfers are excluded from money in and out, and a footnote says so.
* Privacy mode masks every amount including chart labels and tooltips.

### S04 Import wizard (`/import`) (FR04 to FR08, FR30)

**Purpose:** get a statement in with confidence about what will happen.

**Layout:** a four step wizard with a step indicator: 1 Choose file, 2 Check columns, 3 Preview, 4 Done.

**Step 1: Choose file**
* Account selector (with "Add account" inline).
* A drop zone and a "Choose file" button. Accepts one `.csv` file, maximum 10 MB.
* Text beside it: "We only read the file. Your bank is never contacted."
* A "Where do I find my statement file?" help link opening a dialog with generic guidance.
* Validation: wrong type, too large, empty file. Clear messages.

**Step 2: Check columns**
* If an adapter was detected: show "Detected: {bank label}" with the confidence and a "Use a different layout" link. Skip straight to step 3 when confidence is high, with a "Back" option.
* If not detected, or the user chooses to map manually: a table of the first 5 rows with a dropdown above each column (Date, Description, Amount, Money in, Money out, Balance, Ignore), a date format selector, and a decimal style selector. A "Remember this layout for this account" checkbox.
* Validation: date and description and either amount or both money columns must be mapped.

**Step 3: Preview**
* Summary cards: New, Already imported, Problems. Date range found.
* Tabs: New, Already imported, Problems, each a table of up to 50 rows with a "show more" control.
* The Problems tab lists the row number, the reason in plain English, and the raw text.
* Primary action: "Import {n} transactions". Disabled when n is 0. Secondary: "Cancel".
* If there are problems, a warning explains that those rows will be skipped, and the user must tick "I understand" only when problems exceed 10 percent of rows.

**Step 4: Done**
* Progress panel for the background job with stages (Saving, Cleaning, Categorising, Finding recurring payments, Checking for unusual charges). Live region announces each stage.
* On completion: counts, and two buttons "Review {n} uncertain" and "See overview".
* If the job fails: error state with a retry button. The transactions are already safely saved, and the message says so.

**API:** `POST /imports`, `PUT /imports/{id}/mapping`, `GET /imports/{id}/preview`, `POST /imports/{id}/confirm` (with an `Idempotency-Key` generated when the step is opened), `GET /jobs/{id}` (polled every second, backing off).

**Acceptance:**
* Double clicking "Import" sends one confirm effect, because the idempotency key is reused.
* Reloading on step 3 resumes the same import.
* Uploading the same file again shows all rows as "Already imported" and the import button is disabled with an explanation.
* The whole wizard is operable by keyboard, and the drop zone has a keyboard equivalent.

### S05 Transactions (`/transactions`) (FR09 to FR11, FR14 to FR16, FR23)

**Purpose:** find, understand and fix any transaction quickly.

**Layout:**
* Top: search field (`/` focuses it), a filters row, and a result summary ("1 243 transactions, total out (R 18 420,10)").
* Filters: date range (with presets: this month, last month, last 3 months, this year, custom), category multi select, account, direction (all, in, out), amount range, source (all, mine, rule, model), "Uncategorised only", "Needs review only". Active filters appear as removable chips. A "Clear all" button.
* Table columns: select box, Date, Description (clean text, with raw text in a tooltip), Merchant, Category (chip, editable), Amount, and a small status icon column (needs review, recurring, flagged). On phone each row is a card with date, description, amount and category.
* Virtualised rows. Sticky header. Sort by date, amount, description.
* Footer: export button "Download CSV" for the current filter.

**Inline editing:** pressing Enter or clicking the category chip opens a searchable category menu. Choosing a category saves immediately (optimistic update) and shows a toast with Undo. The toast offers "Always categorise {merchant} as {category}", which opens the rule creation dialog with a preview ("This will update 14 other transactions").

**Bulk actions:** selecting rows reveals an action bar: "Set category", "Mark as transfer", "Add note". A "Select all {n} matching" link appears after selecting the page.

**Detail drawer (opens on row click or Space):**
* Raw description, cleaned description, merchant, date, amount, balance after (when known), account, import it came from, note field.
* **Why this category** section: source (your correction, your rule, built in rule, learned model), the matching rule text or the top three words that influenced the model, and the confidence.
* Related: "Other payments to this merchant", link to the recurring series if any, flag reason if any.
* Actions: change category, create rule, mark as transfer, delete note.

**Data:** `GET /transactions`, `PATCH /transactions/{id}`, `POST /transactions/bulk`, `GET /transactions/{id}/explain`, `POST /rules/preview`, `POST /rules`.

**States:** loading skeleton rows, empty (no results: "Nothing matches these filters" with a Clear filters button), empty library (no imports yet), error with retry.

**Keyboard:** arrow keys move between rows, Space opens the drawer, `c` opens the category menu on the focused row, `x` toggles selection, Shift with arrows extends selection, Escape closes overlays.

**Acceptance:**
* A category change persists after reload and appears in the drawer as "Your correction".
* Undo restores the previous category and source.
* Scrolling 100,000 rows remains smooth (no dropped frames beyond 5 percent in a Playwright performance check).
* The CSV download neutralises formula injection (verified in a test file).

### S06 Review queue (`/review`) (FR11, FR12, FR14)

**Purpose:** clear uncertain transactions fast, ideally in a minute of keyboard work.

**Layout:** a focused, single item view with a progress indicator ("12 of 47"), plus a compact list of the next 5 on the right (below on phone).

**Current item card:** date, amount, cleaned description with the raw text underneath, the suggested category with confidence badge, the top three alternative categories as buttons, and a "Why this suggestion?" expander.

**Actions and shortcuts:**

| Action | Key | Result |
| --- | --- | --- |
| Accept suggestion | `Enter` or `a` | Confirms category, moves to next |
| Choose alternative 1, 2, 3 | `1`, `2`, `3` | Sets that category |
| Search all categories | `c` | Opens the category picker |
| Skip | `s` | Leaves it in the queue, moves on |
| Create a rule from this | `r` | Opens the rule dialog with a preview count |
| Undo last | `z` | Reverts the previous decision |

**Batch hint:** when several queued items share a merchant, a banner offers "Apply to all {n} {merchant} items".

**States:** empty queue shows a calm completion message ("All clear. Nothing needs your attention."), and loading and error states as standard.

**API:** `GET /review`, `POST /review/{id}/accept`, `PATCH /transactions/{id}`, `POST /review/{id}/skip`, `POST /rules`.

**Acceptance:**
* A user can clear 20 items using only the keyboard.
* Each decision is saved before the next item appears, and a network failure keeps the item and shows a retry.
* The navigation badge updates immediately.

### S07 Categories and rules (`/categories`) (FR10, FR13, FR14, FR28)

**Purpose:** control how things are categorised and see how well the learner is doing.

**Layout:** three tabs: Categories, Rules, Model.

**Categories tab:** a tree list (parent and child) with the colour mark, the number of transactions, and actions: rename, change colour token, hide (system categories) or delete (custom). "Add category" button. Deleting a category with transactions requires choosing a replacement category.

**Rules tab:**
* Table: pattern, match type, category, amount band, priority, hits, enabled switch. Sorted by priority, with drag handles and keyboard reorder (move up and down buttons).
* "Add rule" dialog: match type, pattern, optional amount range, category. A live preview shows "Matches 23 transactions, 4 would change category" and lists the first 10.
* Pattern validation: regex errors shown inline, length limit of 200.
* "Reapply rules to existing transactions" button with a confirmation showing the number affected.

**Model tab:**
* **Model card:** status (Not active yet, with text "Needs 200 labelled transactions, you have 134" and a progress bar), or Active version number, trained date and sample size.
* **Metrics:** accuracy, macro F1 and the rules only baseline, shown as numbers with a simple bar comparison and a text description. Per category F1 as a sortable table. Wording is honest: "Measured on a held out part of your own data."
* **Learning log:** "{n} corrections since the last training", a "Train now" button, and a version history table with "Make active" (rollback) per row.
* Training runs as a job with progress.

**API:** `GET/POST/PATCH/DELETE /categories`, `GET/POST/PATCH/DELETE /rules`, `POST /rules/preview`, `POST /rules/reapply`, `GET /model`, `POST /model/retrain`, `POST /model/rollback`.

**Acceptance:**
* A rule preview count matches the number changed after saving.
* The model tab never shows a metric without saying what data it was measured on.
* Rollback changes the active version and the next categorisation run uses it.

### S08 Recurring payments (`/recurring`) (FR18, FR19)

**Purpose:** show every subscription and debit order, what it costs per year, and what changed.

**Layout:**
* Summary strip: monthly total of active recurring payments, yearly equivalent, number of active series.
* Tabs or filter chips: Active, Price changed, Missed, Dismissed.
* Table (cards on phone): Merchant, Cadence, Typical amount, Last amount, Next expected date, Status chip, Yearly cost.
* Status chips use text: "Active", "Price up 12 percent", "Not seen since 3 Nov", "Ended".

**Detail drawer:** a small chart of amounts over time, the list of member transactions, the detection reason ("Seen 7 times, about every 30 days, amount varies under 2 percent"), and actions: "This is correct" (confirm), "Not a recurring payment" (dismiss), "View transactions".

**Empty state:** "No recurring payments found yet. We need at least three months of data."

**API:** `GET /recurring`, `PATCH /recurring/{id}`, `GET /insights/upcoming`.

**Acceptance:**
* Price change and missed payment statuses appear for the seeded oddities in demo data.
* Dismissing a series removes it from totals and it does not return after the next import.

### S09 Insights and fees (`/insights`) (FR20, FR21)

**Purpose:** surface unusual items and show what the bank charges.

**Layout:** two sections on one page, with an in page tab control for Unusual charges and Bank fees.

**Unusual charges:**
* A list of cards, newest first. Each card: the transaction summary, the plain English reason ("This is 4.2 times your usual spend on Fuel"), a small context chart (this amount against previous amounts in the category), and actions "That was me" (dismiss) and "Look into it" (opens the transaction drawer).
* Filter by kind.

**Bank fees:**
* Headline: fees this month, last month, and a 12 month total.
* Bar chart of monthly fees.
* Line item table grouped by fee type (monthly account fee, ATM and cash handling, card fees, notification fees, other), with counts and totals.
* A neutral tip when relevant ("Your cash handling fees were R 180 this month. These transactions are listed below."). No selling, no recommendations of products.

**API:** `GET /anomalies`, `PATCH /anomalies/{id}`, `GET /insights/fees`.

**Acceptance:**
* Dismissed anomalies disappear from the list and from the dashboard "Needs attention" tile.
* Fee totals equal the sum of the Bank fees category in the transactions screen for the same period.

### S10 Reports (`/reports`) (FR22, FR23)

**Purpose:** produce a shareable monthly report.

**Layout:**
* Form: month, account (or all), sections to include (checkboxes: summary, categories, top merchants, recurring, fees, flagged items), format (HTML, PDF).
* "Create report" starts a job. A list of previous reports with date, month, format and a download link. Download links expire, and an expired row says so with a "Create again" action.
* A notice: "Reports contain your transaction details. Store them somewhere safe."

**API:** `POST /reports`, `GET /reports/{id}`, `GET /jobs/{id}`, `GET /export/transactions`.

**Acceptance:**
* A PDF downloads and opens, and totals match the dashboard for that month.
* Privacy mode does not affect the report content, and the screen warns about that when privacy mode is on.

### S11 Settings and privacy (`/settings`) (FR03, FR08, FR24, FR25, FR26, FR27, FR29)

**Layout:** a left list of sections (a tab list on phone): Profile, Accounts, Imports, Privacy and data, Security, Demo.

* **Profile:** display name, email, "month starts on day" setting, default privacy mode, idle lock timeout (off, 5, 15, 30 minutes).
* **Accounts:** list with add, rename and delete. Delete requires typing the account name, and warns how many transactions will be removed.
* **Imports:** history table with file name, account, date range, row counts, status and a "Roll back" action. Rollback dialog states exactly how many transactions and corrections will be removed.
* **Privacy and data:**
  * Plain language "What we store" panel: a short list of data kinds, where it is kept, and the statement that nothing leaves the machine.
  * "Download all my data" button, which starts an export job and shows a link when ready.
  * "Erase everything" button in a danger zone. The dialog asks for the password and for the user to type `ERASE`, explains that it cannot be undone and that it will log them out. The confirm button stays disabled until both are valid.
  * Audit log table (action, time, status) with a "Chain verified" or "Chain problem found" indicator.
* **Security:** change password (current, new, confirm), list of active sessions with "Sign out everywhere".
* **Demo:** "Load demo data" and "Remove demo data". Demo data is labelled everywhere it appears (badge in the top bar).

**API:** `PATCH /me`, `GET/POST/PATCH/DELETE /accounts`, `GET /imports`, `POST /imports/{id}/rollback`, `POST /privacy/export`, `POST /privacy/erase`, `GET /audit`, `POST /demo/load`, `DELETE /demo`.

**Acceptance:**
* After erase, the user is logged out and the setup screen appears on the next visit.
* The erase dialog cannot be submitted with an incorrect confirmation.
* Every destructive action has a confirmation that states the exact consequence.

### S12 System states

**Not found (404):** "This page does not exist." with a link to the dashboard.

**Server unreachable:** full page notice "We cannot reach the server." with a retry button and a hint to check that the services are running. Background retry every 10 seconds.

**Unexpected error:** an error boundary shows a plain message, a "Reload" button and the request id when available. No stack traces in the interface.

**Offline:** banner "You appear to be offline." The app does not queue writes in v1.

**Session expired:** redirect to login with a banner, preserving the intended route.

**Maintenance (migrations pending):** shown when `/ready` reports the database is not ready.

## 6. Cross cutting behaviour

### 6.1 Data fetching and caching

* TanStack Query with sensible stale times (summaries 60 seconds, lists 30 seconds, categories 5 minutes).
* Mutations update the cache optimistically where safe (category changes) and invalidate related queries (summaries, review count, recurring).
* Errors are mapped from RFC 9457 responses to user friendly text. The raw `code` is kept for tests and support.
* All requests include `credentials: "include"` and the `X-CSRF-Token` header for writes.

### 6.2 Privacy mode (FR27)

* A single global switch in the top bar, with `p` as shortcut, stored in the user's settings (not local storage).
* Masks amounts in tables, tiles, chart labels, tooltips, drawers and toasts. Screen readers hear "amount hidden".
* The screenshot friendly demo uses privacy mode off with demo data only.

### 6.3 Loading and empty states

* Skeletons match final layout to avoid jumps (layout shift under 0.1).
* Every list and chart has an empty state with one clear next action.

### 6.4 Notifications

* Toasts for success and undo, auto dismiss after 6 seconds (not for errors). Hover or focus pauses them.
* Long running work is shown in a persistent job banner, not toasts.

### 6.5 Copy and tone

* Plain English, no jargon, no blame. Say what happened and what to do.
* South African English spelling. Rand symbol before the number.
* Examples of the tone: "We could not read 3 rows. They are listed below, and the rest can still be imported." Not "Parsing error".

## 7. Frontend security

* No tokens, passwords or transaction data in `localStorage` or `sessionStorage`. Sessions are httpOnly cookies set by the backend.
* The query cache is cleared on logout, on session expiry and on erase.
* Optional idle lock: after the chosen inactivity period, the app clears its cache and shows the login screen.
* Never render HTML from data. Descriptions are always text nodes. No `dangerouslySetInnerHTML`.
* A strict Content Security Policy (no inline scripts, self hosted fonts and assets, no third party origins).
* No analytics, no error reporting service, no external fonts or CDNs.
* Dependency audit (`npm audit`) in CI.
* Files are uploaded as `multipart/form-data` with the CSRF header, never read into the app state beyond the preview.

## 8. Performance requirements

| Measure | Target |
| --- | --- |
| Initial JavaScript (gzipped) | Under 250 KB for the first route, remaining code split by route |
| Largest contentful paint (laptop, local network) | Under 1.5 seconds |
| Interaction to next paint | Under 200 ms |
| Cumulative layout shift | Under 0.1 |
| Table scrolling | 60 frames per second with 100,000 rows (virtualised) |
| Lighthouse (performance, accessibility, best practices) | 90 or above each |

## 9. Testing requirements

| Level | Tooling | What is covered |
| --- | --- | --- |
| Unit | Vitest | Money and date formatting, privacy masking, filter to query mapping, keyboard shortcut handler |
| Component | Testing Library, MSW | Each shared component, forms with validation, the import wizard steps, drawers and dialogs |
| Accessibility | axe | Every screen in every major state (empty, loaded, error) has no serious or critical violations |
| End to end | Playwright | The flows below |
| Visual | Playwright screenshots | Dashboard and transactions at phone and desktop widths, to catch layout regressions |

End to end flows:

1. First run setup, then demo data, then the dashboard shows non empty tiles.
2. Import a synthetic CSV through the wizard, and importing it again shows all rows as already imported.
3. Correct a category, accept the rule suggestion, and see other transactions update.
4. Clear the review queue using only the keyboard.
5. Privacy mode hides every amount on every screen.
6. Erase all data, and the setup screen returns.
7. Phone width: import and review are usable with touch targets of at least 44 pixels.

## 10. Frontend folder structure

```
frontend/
├── src/
│   ├── app/              shell, routes, providers
│   ├── screens/          one folder per screen (S01 to S12)
│   ├── components/       shared components
│   ├── features/         import, transactions, review, rules, recurring, insights
│   ├── api/              generated client, query hooks
│   ├── lib/              formatting, privacy, shortcuts
│   ├── styles/           tokens, global CSS, fonts
│   └── test/             MSW handlers, test utilities
├── e2e/                  Playwright tests
├── public/fonts/         self hosted fonts
├── index.html
├── vite.config.ts
├── tsconfig.json
└── package.json
```

## 11. Acceptance checklist

* [ ] All 12 screens exist with loading, empty, error and success states.
* [ ] Every screen passes axe with no serious or critical issues.
* [ ] The product is usable at 360 px wide and at 200 percent zoom.
* [ ] Every action in the import, transactions and review screens is reachable by keyboard.
* [ ] Privacy mode masks every amount everywhere.
* [ ] No data or token is stored in browser storage.
* [ ] Performance targets in section 8 are met or documented in `docs/VERIFICATION.md`.
* [ ] The seven end to end flows pass in CI.
