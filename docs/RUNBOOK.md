# Runbook — Noor Store: Online Store with Live Accounting

## Run it locally

```bash
pip install -r requirements.txt
python backend/app.py
```

Then open http://127.0.0.1:5000/health — it answers `{"status":"ok"}` when the database is reachable.

## Environment

| Variable | Meaning |
| --- | --- |
| `PORT` | Port the app listens on |
| `DATABASE_URL` | Database connection string where the project uses a server |
| `RATE_LIMIT` / `WRITE_LIMIT_PER_HOUR` | Per-client request budgets |
| `GIT_COMMIT` | Commit shown on `/health`; CI sets it |
| `APP_VERSION` | Version shown on `/health` |

## Tests

```bash
python -m pytest -q
node scripts/load-test.mjs        # p95 against a running copy
```

## Deploy

This app runs on PythonAnywhere's free tier, which has no push-to-deploy. The workflow has a `deploy` job
that pulls and reloads through PythonAnywhere's API when `PYTHONANYWHERE_API_TOKEN`, `PYTHONANYWHERE_USER`
and `PYTHONANYWHERE_DOMAIN` are set as repository secrets; without them it prints the manual steps and
does not pretend to have deployed anything.

Manual reload (the documented path on the free tier):

1. Open a Bash console for the account and run `cd ~/noor-store && git pull`.
2. Web tab, then Reload for `moamenaltanahy.pythonanywhere.com`.
3. Check `https://moamenaltanahy.pythonanywhere.com/health` answers 200 and `/status.json` shows the new
   commit.

The free tier also stops the web app unless "Run until 1 month from today" is clicked once a month; the
`uptimeSeconds` on `/health` shows how long ago it last restarted.

## Rollback

Revert the bad commit on `main` and push. The host redeploys the previous commit; `status.json` follows it,
so the status page always describes the code that is serving.

## Restore from backup

SQLite: copy the database file from the last backup and verify with a count of orders, invoices and journal lines. The app also seeds a starter store on an empty database, so a fresh file is a valid starting point.

## When something looks wrong

1. `curl -s <url>/health` — 503 means a dependency is down; the body names which one.
2. `<url>/status` — the numbers from the last CI run, including the run link.
3. Grep the log for the request id the user reported: `requestId=<id>`.
4. `curl -s <url>/api/errors/summary` — the last client-side errors with their request ids.
