"""Create tables and the first administrator. Safe to run repeatedly and concurrently.

``python -m app.bootstrap`` runs it once before the web workers start.
"""

import logging
import secrets
from pathlib import Path

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from wardwatch_ml.examples import EXAMPLES
from wardwatch_ml.predict import Sepsis

from .core.config import Settings, get_settings
from .core.security import Argon2Hasher, SecretBox
from .domain.entities import DEMO_USERNAME, Role, Stay
from .domain.ports import PasswordHasher
from .infrastructure.db import build_sessions, create_schema
from .infrastructure.models import load_all
from .infrastructure.repositories import SqlAuditLog, SqlStayRepository, SqlUserRepository
from .services.wards import WardService

logger = logging.getLogger(__name__)
ANSWERED = "Bed 9"


def add_examples(session: Session, box: SecretBox, model: Sepsis) -> None:
    """Made-up patients, so that a demo visitor sees a ward."""
    stays = SqlStayRepository(session, box, DEMO_USERNAME)
    if stays.search(0, 1).total:
        return
    ward = WardService(stays, SqlAuditLog(session), DEMO_USERNAME, model)
    for example in EXAMPLES:
        male = example["sex"] == "male"
        saved, _ = ward.save(
            Stay(example["label"], example["age"], male, example["hours"], created_by=DEMO_USERNAME)
        )
        if example["label"] == ANSWERED:  # so that a visitor sees what answering an alarm looks like
            ward.answer(saved.id, "sepsis")
            for step in ("lactate", "cultures"):
                ward.step(saved.id, step, True)


def run(
    settings: Settings, sessions: sessionmaker, hasher: PasswordHasher, sepsis: Sepsis | None = None
) -> None:
    try:
        create_schema(sessions)
    except DBAPIError:  # which subclass depends on how far the other worker had got
        create_schema(sessions)  # another worker created a table first
    password = settings.admin_password.get_secret_value()
    with sessions() as session:
        users = SqlUserRepository(session)

        def ensure(username: str, secret: str, role: Role) -> bool:
            """True only for the one caller that created the account."""
            if users.get_by_username(username):
                return False
            try:
                users.add(username, hasher.hash(secret), role)
            except IntegrityError:
                session.rollback()
                return False
            return True

        if settings.demo:  # nobody is told this password: visitors enter without one
            # Several instances can start at once on an empty database. The unique username lets exactly one
            # create the demo account, and only that one fills the ward.
            # ponytail: a start that dies half-way leaves a short ward; delete the demo account to refill it.
            created = ensure(DEMO_USERNAME, secrets.token_urlsafe(32), Role.ANALYST)
            if created and sepsis:
                add_examples(session, SecretBox(settings.jwt_secret.get_secret_value()), sepsis)
        if len(password) >= 12:
            ensure(settings.admin_username, password, Role.ADMIN)
        elif not users.get_by_username(settings.admin_username):
            logger.warning("no administrator created: set WARDWATCH_ADMIN_PASSWORD (12+ characters)")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = get_settings()
    sepsis = load_all(Path(config.artifacts_dir)).get("sepsis")
    run(config, build_sessions(config.database_url), Argon2Hasher(), sepsis)
