from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.entities import Stay
from app.infrastructure.repositories import SqlStayRepository
from app.main import create_app

ARTIFACTS = Path(__file__).parents[2] / "artifacts"  # the models that ship, so that they are what is tested
ADMIN_PASSWORD = "correct-horse-battery-staple"
ANALYST_PASSWORD = "another-long-passphrase"
CSRF = {"X-Requested-With": "wardwatch"}
TEST_KEY = "k" * 48  # signs the tokens of the tests only


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        artifacts_dir=str(ARTIFACTS),
        jwt_secret=TEST_KEY,
        admin_password=ADMIN_PASSWORD,
        limit_login="50/minute",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def add_patient(client, owner: str, label: str = "Bed 1", risk: float | None = 0.02, **values) -> int:
    """A patient on somebody's ward, as the save route would store them."""
    state = client.app.state
    hours = [{"hour": 1, "values": values or {"HR": 80, "Temp": 37.0, "SBP": 120}}]
    with state.sessions() as session:
        stay = Stay(label, 60, False, hours, owner, risk=risk)
        return SqlStayRepository(session, state.secrets, owner).add(stay).id


def login(client, username="admin", password=ADMIN_PASSWORD) -> dict:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return login(client)


@pytest.fixture
def analyst(client, admin):
    body = {"username": "analyst", "password": ANALYST_PASSWORD, "role": "analyst"}
    assert client.post("/api/v1/users", json=body, headers=admin).status_code == 201
    return login(client, "analyst", ANALYST_PASSWORD)
