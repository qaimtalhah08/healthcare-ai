"""
Database access — a shared psycopg3 connection pool.

Routers get a pooled connection via the `get_db` FastAPI dependency.
Rows come back as dicts (dict_row) so they serialize to JSON cleanly.
"""

from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings

# One shared pool for the whole app (opened at import, closed on shutdown).
pool = ConnectionPool(
    conninfo=settings.DATABASE_URL,
    min_size=1,
    max_size=10,
    open=True,
    kwargs={"row_factory": dict_row},
)


def get_db():
    """FastAPI dependency: yield a pooled connection, return it afterwards."""
    with pool.connection() as conn:
        yield conn


@contextmanager
def get_connection():
    """Plain context manager for use outside request handlers (e.g. audit log)."""
    with pool.connection() as conn:
        yield conn


def close_pool():
    """Called on application shutdown."""
    pool.close()
