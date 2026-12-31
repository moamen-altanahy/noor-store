# Star export

Written by `scripts/export_star.py` out of the app's own database (`backend/instance/noor_store.db`). No row is typed by hand; an empty table is written with its header and says 0 rows.

| file | table | rows | columns |
| --- | --- | --- | --- |
| `accounts` | accounts | 10 | code, name, type |
| `dim_customers` | customers | 92 | id, user_id, name, phone, city, created_at |
| `invoices` | invoices | 92 | id, user_id, order_id, number, issued_at, subtotal, shipping, vat, total |
| `journal_entries` | journal_entries | 144 | id, user_id, number, entry_date, memo, source_type, source_id, created_at |
| `journal_lines` | journal_lines | 576 | id, entry_id, account_code, debit, credit |
| `order_items` | order_items | 156 | id, order_id, product_id, product_name, category, qty, unit_price, unit_cost |
| `orders` | orders | 92 | id, user_id, number, customer_id, status, payment_method, subtotal, shipping, vat, total, created_at |
| `dim_products` | products | 55 | id, user_id, name, category, price, cost, old_price, stock, description, rating, image, active |
| `dim_users` | users | 5 | id, email, password_hash, store_name, created_at |

Fact tables keep the grain of their source table: one row per record. Dimension tables are the tables marked `dim_`; join them on the id column they share with the fact table (`party_id`, `invoice_id`, `code`, ...).
