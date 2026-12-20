# Technical decisions — Noor Store

## D-001 — The order and its accounting are one write

**Chosen.** `POST /api/orders` writes the order, its lines, the stock movement and the revenue entry in one transaction; a cancel
reverses stock and revenue together.
**Rejected.** A store that writes orders and a dashboard that computes revenue separately.
**Why.** Two paths drift, and then the dashboard and the till disagree about the same day.
**Cost.** Every order pays for the extra writes, and a bug in the journal blocks a sale.

## D-002 — Prices frozen at the time of the order

**Chosen.** `order_items` keeps the unit price it was sold at.
**Rejected.** Joining to the current product price when rendering an invoice.
**Why.** A price change must not rewrite yesterday's invoice.
**Cost.** A pricing mistake cannot be fixed retroactively, which is correct and occasionally annoying.

## D-003 — A single-page build and a full version, both honest

**Chosen.** The repository carries a single-page build that runs in the browser, and the live link runs the full version with accounts
and a database; the README says which is which.
**Rejected.** Presenting the browser build as the product.
**Why.** The browser build is useful as a preview and useless as a store; naming both keeps the claim honest.
**Cost.** Two artefacts to keep in step, and a reader has to notice which link they opened.

## D-004 — Admin actions are routes, not a database console

**Chosen.** Deliver, cancel, add and edit a product are admin routes with validation, a rate limit and an audit row.
**Rejected.** Editing the database by hand when an order needs cancelling.
**Why.** A cancellation has to reverse stock and revenue; a hand edit reverses neither.
**Cost.** More code than a console, and the admin has to be logged in.

## D-005 — Numbers on the status page come from the run

**Chosen.** `status_report.py` writes `status.json` from the test, e2e and load outputs; `/status` renders it and `/status.json` serves it.
**Rejected.** Typed numbers.
**Why.** The page must describe the deployed code.
**Cost.** CI needs write permission, and the commit carrying the numbers deploys.

## Limits of the free tier

- PythonAnywhere's free plan needs a monthly click to keep the app running; that is a host limit, not a bug in the app.
- A restore drill runs and its report is committed: `scripts/restore-drill.py` restores a backup into a scratch database and compares every table's row count; the last run compared 10 tables and 313 rows and they matched (`docs/restore-drill.json`).
- No staging deployment is live yet: the branch and the Vercel project exist and the deploy is scheduled.
