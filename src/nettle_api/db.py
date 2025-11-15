from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# Store a SQLite file at the project root (NettleApp-backend/nettle.db).
_ROOT_DIR = Path(__file__).resolve().parents[2]
DB_FILE = _ROOT_DIR / "nettle.db"
DATABASE_URL = f"sqlite:///{DB_FILE}"

# Use check_same_thread=False so the session can be used inside FastAPI workers.
engine: Engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
Base = declarative_base()


def init_db() -> None:
    """Create tables for all models inheriting from Base."""
    # Import models to ensure metadata is populated before create_all
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_session() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a DB session.

    Usage:
        async def handler(session: Session = Depends(get_session)):
            ...
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
