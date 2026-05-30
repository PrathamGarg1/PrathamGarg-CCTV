import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent.parent / "fixtures"
_db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_db_path = _db_file.name
_db_file.close()

os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["DATASET_PATH"] = str(FIXTURES)
os.environ["POS_FILE"] = str(FIXTURES / "pos_transactions.csv")
os.environ["LAYOUT_FILE"] = str(FIXTURES / "store_layout.json")

from intelligence.db import init_db, get_db_session
from intelligence.ingestion import ingest_events_with_session
from intelligence.main import app


@pytest.fixture(scope="session")
def sample_events():
    events = []
    with open(FIXTURES / "sample_events.jsonl") as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    return events


@pytest.fixture(scope="session")
def seeded_db(sample_events):
    init_db()
    with get_db_session() as session:
        ingest_events_with_session(session, sample_events)
    return True


@pytest.fixture
def client(seeded_db):
    with TestClient(app) as c:
        yield c
