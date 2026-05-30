"""SQLAlchemy database layer."""

import csv
import json
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////data/store_intel.db")
DATASET_PATH = Path(os.getenv("DATASET_PATH", "/data"))

Base = declarative_base()


class EventRow(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(36), nullable=False, unique=True, index=True)
    store_id = Column(String(64), nullable=False, index=True)
    camera_id = Column(String(64), nullable=False)
    visitor_id = Column(String(64), nullable=False, index=True)
    event_type = Column(String(32), nullable=False)
    timestamp = Column(DateTime, nullable=False, index=True)
    zone_id = Column(String(64), nullable=True)
    dwell_ms = Column(Integer, default=0)
    is_staff = Column(Boolean, default=False)
    confidence = Column(Float, default=0.0)
    metadata_json = Column(Text, default="{}")
    __table_args__ = (UniqueConstraint("event_id", name="uq_event_id"),)


class POSTransactionRow(Base):
    __tablename__ = "pos_transactions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(64), nullable=False, index=True)
    transaction_id = Column(String(64), nullable=False, unique=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    basket_value_inr = Column(Float, default=0.0)


class DailyBaselineRow(Base):
    __tablename__ = "daily_baselines"
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(64), nullable=False, index=True)
    date = Column(String(10), nullable=False)
    conversion_rate = Column(Float, default=0.0)
    unique_visitors = Column(Integer, default=0)
    __table_args__ = (UniqueConstraint("store_id", "date", name="uq_store_date"),)


_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        connect_args = {}
        if DATABASE_URL.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(DATABASE_URL, connect_args=connect_args)
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)

        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            if DATABASE_URL.startswith("sqlite"):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    return _engine


def init_db():
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    _load_pos_transactions()


def _load_pos_transactions():
    pos_file = os.getenv("POS_FILE")
    if pos_file:
        path = Path(pos_file)
    else:
        path = DATASET_PATH / "pos_transactions.csv"
    if not path.exists():
        return

    engine = get_engine()
    Session = sessionmaker(bind=engine)
    with Session() as session:
        existing = session.query(POSTransactionRow).count()
        if existing > 0:
            return
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ts = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                session.add(
                    POSTransactionRow(
                        store_id=row["store_id"],
                        transaction_id=row["transaction_id"],
                        timestamp=ts.replace(tzinfo=None) if ts.tzinfo else ts,
                        basket_value_inr=float(row["basket_value_inr"]),
                    )
                )
        session.commit()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    engine = get_engine()
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except OperationalError:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def event_row_from_model(event) -> EventRow:
    meta = event.metadata.model_dump() if hasattr(event.metadata, "model_dump") else event.metadata
    ts = event.timestamp
    if hasattr(ts, "replace") and ts.tzinfo:
        ts = ts.replace(tzinfo=None)
    return EventRow(
        event_id=event.event_id,
        store_id=event.store_id,
        camera_id=event.camera_id,
        visitor_id=event.visitor_id,
        event_type=event.event_type.value if hasattr(event.event_type, "value") else event.event_type,
        timestamp=ts,
        zone_id=event.zone_id,
        dwell_ms=event.dwell_ms,
        is_staff=event.is_staff,
        confidence=event.confidence,
        metadata_json=json.dumps(meta),
    )


def load_store_layout() -> dict:
    layout_file = os.getenv("LAYOUT_FILE")
    if layout_file:
        path = Path(layout_file)
    else:
        path = DATASET_PATH / "store_layout.json"
    if not path.exists():
        return {"stores": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)
