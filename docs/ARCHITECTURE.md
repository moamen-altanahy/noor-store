# Architecture — Noor Store with live accounting

**What it is.** An online store where every order becomes an invoice and a revenue entry and moves stock, with a KPI dashboard
next to it. The till and the books are the same rows, so the dashboard cannot disagree with the sales. There is a single-page
build that runs in the browser and a full version with accounts and a database at the live link.

**Live.** https://moamenaltanahy.pythonanywhere.com · **Code.** https://github.com/moamen-altanahy/noor-store

## Components

| Layer | Technology | Why |
| --- | --- | --- |
| App | Python in `backend/app.py` | storefront, checkout, invoice, admin and the dashboard in one small server |
| Accounting | `backend/accounting.py` | the revenue entry, the stock movement and the KPI figures are computed from the orders |
| Data | `backend/db.py`, `backend/seed.py` | one data layer, seeded with a catalogue and a few orders |
| Security | `backend/security.py`, `backend/ratelimit.py`, `backend/validation.py`, `backend/http_hardening.py` | accounts, sessions, rate limits, input validation and headers, once for every route |
| API docs | `backend/openapi.py` | the routes are documented at `/docs`, with the schema at `/openapi.json` |
| Hosting | PythonAnywhere (free plan) | a Python host that runs the app with a real database file |

## Store rules

```
catalog        products with price, stock and a description
checkout       POST /api/orders writes the order, its lines, the stock movement and the revenue entry
invoice        /invoice/<id> shows the order as an invoice
admin          deliver or cancel an order, add or edit a product; a cancel reverses stock and revenue
dashboard      KPIs computed from the orders, not typed in
```

## Data model

| Table | Carries |
| --- | --- |
| `products` | name, price, stock, description |
| `orders` | customer, status, totals, created at |
| `order_items` | product, quantity, unit price at the time of the order |
| `journal_entries` | the revenue entry behind each order, and the reversal on cancel |
| `users`, `sessions` | admin accounts and their sessions |
| `audit_log`, `error_events` | writes with the request id, and browser errors |

Invariants: an order keeps the price it was placed at; cancelling reverses stock and revenue together; the dashboard figures come from
the orders and the journal, never from a stored total.

## Routes

- `GET /` the storefront, `GET /store`, `GET /api/products`, `POST /api/orders`, `GET /invoice/<id>`
- `GET /admin`, `POST /admin/orders/<id>/cancel`, `POST /admin/orders/<id>/deliver`, `POST /admin/products`,
  `POST /admin/products/<id>`
- `GET /healthz`, `GET /status`, `GET /status.json`, `GET /docs`, `GET /openapi.json`, `GET /logout`

## Where the numbers on the status page come from

CI runs the pytest suite with coverage, runs the end-to-end checks against the started app, runs the load test (200 requests) and
`status_report.py` writes `status.json`, which `/status` renders and `/status.json` serves. The committed run records 43 tests passed,
0 failed, coverage of 82.79% statements and a p95 of 60.9 ms over 200 requests with 0 errors.

## Known limits

- The free PythonAnywhere plan takes the web app offline unless its monthly "run until 1 month from today" button is pressed; the site
  is not always-on by itself.
- A restore drill runs and its report is committed: `scripts/restore-drill.py` restores a backup into a scratch database and compares every table's row count; the last run compared 10 tables and 313 rows and they matched (`docs/restore-drill.json`).
- The catalogue and the orders are demo data, not a real shop's.
- No staging deployment is live yet: the branch and the Vercel project exist and the deploy is scheduled.
