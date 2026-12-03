"""Backend test fixtures. Tests run against the separate alj_succession_poc_test DB,
re-seeded once per session with the same fictional data generator."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "database" / "seed"))
os.environ.setdefault("STORAGE_DIR", tempfile.mkdtemp(prefix="alj_test_storage_"))
os.environ["DISABLE_JOBS"] = "1"

from app.core.config import get_settings  # noqa: E402

TEST_URL = get_settings().test_database_url
assert TEST_URL and TEST_URL.endswith("_test"), "TEST_DATABASE_URL must point at the *_test database"

import seed  # noqa: E402

PW = seed.DEMO_PASSWORD
D = seed.DOMAIN


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    seed.run(True, TEST_URL)  # also points the app engine at the test DB
    yield


@pytest.fixture(scope="session")
def client(seeded_db):
    from fastapi.testclient import TestClient

    from app.main import app
    return TestClient(app)


def _login(client, who: str) -> dict:
    r = client.post("/api/auth/login", json={"email": f"{who}@{D}", "password": PW})
    assert r.status_code == 200, r.text
    client.cookies.clear()  # tests use bearer tokens explicitly
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def tokens(client):
    names = ["admin", "programme.owner", "talent.lead", "hrbp.energy", "hrbp.finserv", "exec.group",
             "exec.automotive", "line.manager", "employee", "assessor"]
    return {n: _login(client, n) for n in names}


@pytest.fixture
def throwaway_user(seeded_db):
    """A disposable LINE_MGR user (so logout/revocation tests don't revoke shared tokens)."""
    import uuid

    from app.core.db import SessionLocal
    from app.core.security import hash_password
    from app.models import User, UserRole
    s = SessionLocal()
    email = f"tmp.{uuid.uuid4().hex[:8]}@{D}"
    u = User(email=email, full_name="Temp user", password_hash=hash_password(PW))
    u.roles = [UserRole(role_code="LINE_MGR")]
    s.add(u)
    s.commit()
    s.close()
    return email


@pytest.fixture
def db():
    from app.core.db import SessionLocal
    s = SessionLocal()
    yield s
    s.close()
