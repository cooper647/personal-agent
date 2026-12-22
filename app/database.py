"""SQLite engine and session helpers.

The MVP intentionally keeps storage local (SQLite + files).  The data access
layer is isolated here so that swapping in PostgreSQL / object storage later
does not touch the API or orchestration code.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(
    f"sqlite:///{settings.db_path.as_posix()}",
    connect_args={"check_same_thread": False, "timeout": 30},
    pool_pre_ping=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):  # pragma: no cover - driver hook
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def _ensure_columns() -> None:
    """Tiny additive migration for the single-file SQLite deployment.

    ``create_all`` creates new tables but never adds columns to existing ones.
    The team-mode fields are nullable, so an ALTER TABLE is safe for old data.
    """
    inspector = inspect(engine)
    wanted = {
        "tasks": {"owner_id": "VARCHAR(36)"},
        "knowledge_docs": {"owner_id": "VARCHAR(36)"},
    }
    for table, columns in wanted.items():
        if table not in inspector.get_table_names():
            continue
        existing = {column["name"] for column in inspector.get_columns(table)}
        for column, ddl in columns.items():
            if column in existing:
                continue
            with engine.begin() as connection:
                connection.execute(
                    text(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {ddl}')
                )


def init_db() -> None:
    from app import models  # noqa: F401  (register mappers)

    models.Base.metadata.create_all(bind=engine)
    _ensure_columns()


def reset_db() -> None:
    """Drop and recreate all tables (used by tests and demo seeding)."""
    from app import models  # noqa: F401

    models.Base.metadata.drop_all(bind=engine)
    models.Base.metadata.create_all(bind=engine)


@contextmanager
def session_scope() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
