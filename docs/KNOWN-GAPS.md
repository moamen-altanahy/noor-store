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
