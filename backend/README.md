# Noor Store backend (Flask + SQLite)

The full version of Noor Store: accounts, store front, cart and checkout, invoices and a ledger where every order posts revenue entries and updates stock. Runs at https://moamenaltanahy.pythonanywhere.com.

```bash
pip install -r requirements.txt
python app.py
```

`/docs` serves the API reference. The signing key is created on first run under `instance/` (not in the repository) or read from `NOOR_SECRET_KEY`.
