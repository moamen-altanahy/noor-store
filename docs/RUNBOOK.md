# Runbook — Noor Store

## 1. Check the service

```bash
curl -s https://moamenaltanahy.pythonanywhere.com/healthz | jq .
curl -s https://moamenaltanahy.pythonanywhere.com/status.json | jq '.tests, .load'
```

`/healthz` checks the database; `/status.json` carries the numbers the last CI run wrote, and `/status` renders them.

## 2. Run it locally

```bash
pip install -r requirements-dev.txt
python -m backend.seed              # catalogue and a few orders
flask --app backend.app run         # or: python backend/app.py, on http://127.0.0.1:5000
```

## 3. Environment

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` / app config | database location; the deployed copy uses a database file |
| `SECRET_KEY` | session signing secret |
| `RATE_LIMIT` | request budget |
| `APP_VERSION` | reported on `/healthz` |

## 4. Tests, the way CI runs them

```bash
pytest -q                     # unit and API tests with coverage
python tests/e2e.py           # end-to-end against a running app
node scripts/load-test.mjs    # 200 requests
python status_report.py       # writes status.json
```

## 5. Deploy

The live copy runs on PythonAnywhere: pull the branch into the web app's directory, press Reload in the Web tab, then check `/healthz` and
`/status.json`. On the free plan the app also needs its monthly "Run until 1 month from today" click, or the site is taken offline until
someone presses it.

## 6. Rollback

Revert the commit, pull it on the host and reload. Orders and the journal live in the database file, so a code rollback does not undo a sale;
a wrong sale is corrected by cancelling it through the admin route, which reverses stock and revenue.

## 7. Backup and restore

Take a copy of the database file from the host (PythonAnywhere's Files tab), or export it with the app's own backup route when present. No
drill result is recorded in `status.json` for this project; the copy is the only backup that exists.

## 8. When something looks wrong

1. `GET /healthz` — the database check.
2. `GET /api/products` — an empty catalogue means the seed did not run.
3. `GET /status` — the last run's numbers and the run link.
4. The admin dashboard — orders, stock and revenue; a cancelled order should show a reversal in both.

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| Site offline | the free plan's monthly "run until" window expired | press the button in the Web tab |
| Dashboard revenue differs from the orders | a write bypassed the order route | cancel and re-place the order through the app |
| Stock negative | should be impossible: the order route checks and writes in one transaction | capture the order id; treat as a bug |
| Invoice shows a new price | the order line lost its stored price | check `order_items`; treat as a bug |

## Deploying (the pipeline does it)

CI deploys, in two workflows that say different things. `CI` runs the tests on every push and pull
request and commits the status numbers; it answers "is the code good". `Deploy` runs after `CI`
succeeds on `main` and answers "did a deploy happen": it uploads the app to the host through
PythonAnywhere's API, reloads the web app, then asks the live site which commit it is running and
fails unless it is the commit that was just built.

`Deploy` needs one repository secret, `PYTHONANYWHERE_API_TOKEN`, and two repository variables,
`PYTHONANYWHERE_USER` and `PYTHONANYWHERE_DOMAIN`. The token is on the host's Account page under
"API token", or in a console as `$API_TOKEN`. With the credentials missing the `deploy` job is
skipped and the run says so in a notice, because "no deploy was attempted" is not "the tests
failed" and the two should never look alike. If the job does start without the credentials it stops
on the first step rather than let a green run claim a deploy that never happened.

## Deploying by hand (when the pipeline is unavailable)

The live app at https://moamenaltanahy.pythonanywhere.com runs from `/home/moamenaltanahy/noor-store`,
which is a copy of `backend/` rather than a git checkout. The deploy is:

1. `git clone --depth 1 https://github.com/moamen-altanahy/noor-store.git /tmp/noor-src` on the host.
2. `cp -a /tmp/noor-src/backend/. /home/moamenaltanahy/noor-store/` - this copies code, templates, static
   and `ops/`, and leaves `instance/` (the live database) alone.
3. `git -C /tmp/noor-src rev-parse HEAD > /home/moamenaltanahy/noor-store/COMMIT` so `/health` can name the
   commit it is running; PythonAnywhere sets no commit environment variable of its own.
4. `mkdir -p /home/moamenaltanahy/noor-store/docs && cp /tmp/noor-src/docs/walkthrough-video.mp4 /home/moamenaltanahy/noor-store/docs/`
   - the live host runs a copy of `backend/` only, so the recording lives in the app's own `docs/`
   directory; without this step `/demo/video` answers 404 with the path it looked for.
5. `cp /tmp/noor-src/status.json /home/moamenaltanahy/status.json` so the status page serves the CI numbers.
   Also `cp /tmp/noor-src/status-sections.json /home/moamenaltanahy/noor-store/status-sections.json`:
   the app reads its section text and reasons from its own directory, and without this file the page
   falls back to generic wording and every project-specific reason disappears.
6. Reload the web app from the Web tab, then check the body, not the status code:
   `curl -s -o /dev/null -w '%{http_code} %{content_type} %{size_download}\n' https://moamenaltanahy.pythonanywhere.com/demo/video`

Back up before a deploy: `cp -a noor-store noor-store.bak-<date>` and copy `instance/noor_store.db` alongside it.
If the reload breaks the site, restore that directory and reload again.
