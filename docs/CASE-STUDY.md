# Case study — Noor Store: Online Store with Live Accounting

## The problem

A small online store usually keeps the shop and the books apart: orders in one system, invoices typed into another, and a month-end reconciliation that nobody has time for. The two disagree exactly when it matters.

## The solution

An online store where placing an order writes the invoice and the double-entry journal in the same transaction, so the books and the shop can never disagree.

## What was hard

['Posting an order had to write the invoice, the stock movement and the double-entry journal inside one transaction, so a failure anywhere leaves nothing behind.', 'The admin pages and the storefront share one database and one session model, so permissions had to be enforced per route rather than per page.', 'The free host runs one process with SQLite, which makes concurrency a design constraint rather than an afterthought.']

## Result

A store where the shop and the books are the same rows, so the reports cannot drift from the orders. The measured test count, coverage and response time are on the live /status page.

---

Numbers in this case study come from the status page of the live deployment (`/status`), which is written by
the CI pipeline from the real test, coverage and load runs.
