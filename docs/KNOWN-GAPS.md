# Known gaps

Deviations from the standard, each with its reason and what it would take to close.

## Staging: not available on this host

The standard asks for a second deployment of the same code with its own database. PythonAnywhere's
free tier allows one web app per account, so a second deployment would need a paid plan, and this
project does not pay for infrastructure. The status page's staging row reads Pending with this
reason rather than showing a link that does not exist.

To close it: either a paid PythonAnywhere plan (a second web app on the same account), or moving
the app to a host that gives a second environment on the free tier. Nothing in the application
depends on the host, so a move is a deployment change, not a code change.

## Error alerts

Handled by the Alerts workflow in `.github/workflows/alerts.yml`: every two hours it checks
`/health` and the client-error count and opens an issue when either is wrong.

## The pipeline cannot deploy on its own

The deploy job needs a `PYTHONANYWHERE_API_TOKEN` repository secret. It does not have one, and the
account owner could not complete the approval flow to store it. So the job fails on its credentials
guard rather than passing without deploying, and the site is deployed by hand: clone the repo on
the host, copy `backend/`, `docs/walkthrough-video.mp4` and `status-sections.json` into the app
directory, write `COMMIT`, reload from the Web tab.

To close it: add the token as a repository secret. The job then uploads the app through
PythonAnywhere's API, reloads, and reads `/health` until the host reports the commit it just built.

The status page's CI/CD row says this in words rather than showing "pending", so a reader knows the
site is current by hand and why.
