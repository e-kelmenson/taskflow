import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, worker
from app.database import Base


@pytest.fixture
def test_session_factory(tmp_path, monkeypatch):
    database_path = tmp_path / "taskflow-tests.sqlite"
    engine = create_engine(
        f"sqlite+pysqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(engine)

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    # API dependencies use database.SessionLocal.
    monkeypatch.setattr(database, "SessionLocal", factory)

    # Worker code imported its own reference to SessionLocal.
    monkeypatch.setattr(worker, "SessionLocal", factory)

    yield factory

    engine.dispose()