"""Vercel entry point: the same Flask app, served as a serverless function.

On PythonAnywhere a WSGI file runs the app; here Vercel imports this module and uses `app`.
The data comes from DATABASE_URL (Postgres): a serverless filesystem is read-only and does not
survive between requests, so a deployment has no SQLite fallback.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app import create_app  # noqa: E402

app = create_app()
