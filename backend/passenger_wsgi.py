"""cPanel Phusion Passenger WSGI entry point wrapping the FastAPI ASGI application."""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

# Avoid event-loop-bound async MySQL connection pools across Passenger WSGI requests
os.environ.setdefault("DB_USE_NULL_POOL", "true")

from a2wsgi import ASGIMiddleware  # noqa: E402

from app.main import app as fastapi_app  # noqa: E402

application = ASGIMiddleware(fastapi_app)
