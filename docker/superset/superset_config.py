"""Superset settings for the local stack. Secrets come from the environment (.env)."""

import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
    f"@postgres:5432/superset"
)

FEATURE_FLAGS = {
    "DASHBOARD_RBAC": True,
    "ENABLE_TEMPLATE_PROCESSING": True,  # Jinja in SQL Lab and virtual datasets
}

# Local development only: no reverse proxy, plain HTTP.
WTF_CSRF_ENABLED = True
TALISMAN_ENABLED = False
