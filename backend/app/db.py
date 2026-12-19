from contextlib import contextmanager
from collections.abc import Iterator

import psycopg
from fastapi import HTTPException, status
from psycopg.rows import dict_row

from app.config import settings


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    if not settings.database_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATABASE_NOT_CONFIGURED",
                "message": "Database access is not configured",
            },
        )

    try:
        conn = psycopg.connect(settings.database_url, row_factory=dict_row)
    except psycopg.OperationalError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATABASE_UNAVAILABLE",
                "message": "Database connection is unavailable",
            },
        ) from exc

    try:
        with conn:
            yield conn
    finally:
        conn.close()
