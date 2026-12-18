# Case study — Noor Store: Online Store with Live Accounting

## The problem

A small online store usually keeps the shop and the books apart: orders in one system, invoices typed into another, and a month-end reconciliation that nobody has time for. The two disagree exactly when it matters.

## The solution

An online store where placing an order writes the invoice and the double-entry journal in the same transaction, so the books and the shop can never disagree.

## What was hard

['Posting an order had to write the invoice, the stock movement and the double-entry journal inside one transaction, so a failure anywhere leaves nothing behind.', 'The admin pages and the storefront share one database and one session model, so permissions had to be enforced per route rather than per page.', 'The free host runs one process with SQLite, which makes concurrency a design constraint rather than an afterthought.']

## Result

Measured on the deployment itself, from the run the status page links to:

- **43 tests passing** (35 unit/integration, 8 end-to-end), 0 failing.
- **82.8% line coverage**, 82.8% branch coverage, measured by the runner with the exclusions written in the config.
- **60.9 ms p95** over 200 requests at concurrency 10, 0 failed and 0 rate-limited.
- Run 50283946068 on commit 3679a8a4c9, 2026-12-18T11:16:51.101896+00:00.

These numbers are written by CI into `status.json` and rendered at `/status`; none of them is typed by hand.

---

Numbers in this case study come from the status page of the live deployment (`/status`), which is written by
the CI pipeline from the real test, coverage and load runs.
