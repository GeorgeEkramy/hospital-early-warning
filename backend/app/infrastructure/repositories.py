"""SQL implementations of the repository ports."""

import json
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from ..core.security import SecretBox
from ..domain.entities import ApiKey, AuditEvent, Page, Role, SecondFactor, Stay, User
from .db import ApiKeyRow, AuditRow, RecoveryRow, RefreshTokenRow, SecondFactorRow, StayRow, UserRow


def _user(row: UserRow) -> User:
    return User(row.id, row.username, row.password_hash, Role(row.role), row.active)


class SqlUserRepository:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id):
        row = self._session.get(UserRow, user_id)
        return _user(row) if row else None

    def get_by_username(self, username):
        row = self._session.scalar(select(UserRow).where(UserRow.username == username))
        return _user(row) if row else None

    def add(self, username, password_hash, role):
        row = UserRow(username=username, password_hash=password_hash, role=role.value)
        self._session.add(row)
        self._session.commit()
        return _user(row)

    def all(self):
        return [_user(row) for row in self._session.scalars(select(UserRow).order_by(UserRow.id))]

    def taken(self, username):
        query = select(UserRow.id).where(func.lower(UserRow.username) == username.lower())
        return self._session.scalar(query) is not None

    def set_password(self, user_id, password_hash):
        self._session.execute(
            update(UserRow).where(UserRow.id == user_id).values(password_hash=password_hash)
        )
        self._session.commit()

    def set_active(self, user_id, active):
        self._session.execute(update(UserRow).where(UserRow.id == user_id).values(active=active))
        self._session.commit()


class SqlAccountStore:
    def __init__(self, session: Session):
        self._session = session

    def recovery_digest(self, user_id):
        row = self._session.get(RecoveryRow, user_id)
        return row.digest if row else None

    def set_recovery_digest(self, user_id, digest):
        self._session.merge(RecoveryRow(user_id=user_id, digest=digest))
        self._session.commit()

    def erase(self, user):
        for statement in (
            delete(StayRow).where(StayRow.created_by == user.username),
            delete(RefreshTokenRow).where(RefreshTokenRow.user_id == user.id),
            delete(RecoveryRow).where(RecoveryRow.user_id == user.id),
            delete(SecondFactorRow).where(SecondFactorRow.user_id == user.id),
            delete(ApiKeyRow).where(ApiKeyRow.user_id == user.id),
            delete(UserRow).where(UserRow.id == user.id),
        ):
            self._session.execute(statement)
        self._session.commit()


class SqlApiKeyStore:
    def __init__(self, session: Session):
        self._session = session

    def add(self, user_id, name, prefix, digest):
        row = ApiKeyRow(user_id=user_id, name=name, prefix=prefix, digest=digest)
        self._session.add(row)
        self._session.commit()
        return _key(row)

    def list(self, user_id):
        rows = select(ApiKeyRow).where(ApiKeyRow.user_id == user_id).order_by(ApiKeyRow.id)
        return [_key(row) for row in self._session.scalars(rows)]

    def find(self, digest):
        row = self._session.scalar(select(ApiKeyRow).where(ApiKeyRow.digest == digest))
        return (_key(row), row.user_id) if row else None

    def touch(self, key_id, at):
        self._session.execute(update(ApiKeyRow).where(ApiKeyRow.id == key_id).values(last_used_at=at))
        self._session.commit()

    def remove(self, user_id, key_id):
        mine = delete(ApiKeyRow).where(ApiKeyRow.id == key_id, ApiKeyRow.user_id == user_id)
        removed = self._session.execute(mine).rowcount == 1
        self._session.commit()
        return removed

    def remove_all(self, user_id):
        self._session.execute(delete(ApiKeyRow).where(ApiKeyRow.user_id == user_id))
        self._session.commit()


def _key(row: ApiKeyRow) -> ApiKey:
    last = row.last_used_at
    return ApiKey(row.id, row.name, row.prefix, _utc(row.created_at), _utc(last) if last else None)


class SqlSecondFactorStore:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id):
        row = self._session.get(SecondFactorRow, user_id)
        return SecondFactor(row.sealed_secret, row.confirmed, row.last_step) if row else None

    def put(self, user_id, factor):
        self._session.merge(
            SecondFactorRow(
                user_id=user_id,
                sealed_secret=factor.sealed_secret,
                confirmed=factor.confirmed,
                last_step=factor.last_step,
            )
        )
        self._session.commit()

    def use(self, user_id, step):
        # one statement, so that the same code sent twice at once is accepted only once
        change = update(SecondFactorRow).where(
            SecondFactorRow.user_id == user_id, SecondFactorRow.last_step < step
        )
        used = self._session.execute(change.values(last_step=step, confirmed=True)).rowcount == 1
        self._session.commit()
        return used

    def remove(self, user_id):
        self._session.execute(delete(SecondFactorRow).where(SecondFactorRow.user_id == user_id))
        self._session.commit()


class SqlRefreshTokenStore:
    def __init__(self, session: Session):
        self._session = session

    def add(self, digest, user_id, expires_at):
        self._session.add(RefreshTokenRow(digest=digest, user_id=user_id, expires_at=expires_at))
        self._session.commit()

    def consume(self, digest):
        row = self._session.get(RefreshTokenRow, digest)
        if not row:
            return None, False
        expires = row.expires_at.replace(tzinfo=row.expires_at.tzinfo or UTC)  # SQLite drops it
        if expires < datetime.now(UTC):
            return None, False
        # Conditional update: two concurrent refreshes cannot both win.
        won = self._session.execute(
            update(RefreshTokenRow)
            .where(RefreshTokenRow.digest == digest, RefreshTokenRow.revoked.is_(False))
            .values(revoked=True)
        ).rowcount
        self._session.commit()
        return row.user_id, not won

    def revoke_all(self, user_id):
        self._session.execute(
            update(RefreshTokenRow).where(RefreshTokenRow.user_id == user_id).values(revoked=True)
        )
        self._session.commit()


class SqlAuditLog:
    def __init__(self, session: Session):
        self._session = session

    def record(self, event: AuditEvent):
        self._session.add(
            AuditRow(
                actor=event.actor[:64],
                action=event.action[:64],
                detail=event.detail[:255],
                ip=event.ip[:64],
            )
        )
        self._session.commit()

    def recent(self, limit, actor=None):
        query = select(AuditRow).order_by(AuditRow.id.desc()).limit(limit)
        rows = self._session.scalars(query if actor is None else query.where(AuditRow.actor == actor))
        return [
            AuditEvent(r.actor, r.action, r.detail, r.ip, r.at.replace(tzinfo=r.at.tzinfo or UTC))
            for r in rows
        ]


def _utc(moment: datetime | None) -> datetime | None:
    """SQLite drops the time zone; everything stored is UTC."""
    return moment.replace(tzinfo=moment.tzinfo or UTC).astimezone(UTC) if moment else None


class SqlStayRepository:
    """Bound to one account: it cannot see or change anybody else's patients, administrators included."""

    def __init__(self, session: Session, box: SecretBox, owner: str):
        self._session, self._box, self._owner = session, box, owner

    def _stay(self, row: StayRow) -> Stay | None:
        """None if it was sealed with another key: a changed key hides patients instead of breaking pages."""
        opened = self._box.open(row.sealed)
        if opened is None:
            return None
        kept = json.loads(opened)
        return Stay(
            label=row.label,
            age=kept["age"],
            male=kept["male"],
            hours=kept["hours"],
            responses=kept.get("responses", []),
            rang=kept.get("rang", 0),
            created_by=row.created_by,
            risk=row.risk,
            news2=row.news2,
            alarm=row.alarm,
            id=row.id,
            created_at=_utc(row.created_at),
            updated_at=_utc(row.updated_at),
        )

    def _fill(self, row: StayRow, stay: Stay) -> Stay:
        row.label, row.risk, row.news2, row.alarm = stay.label, stay.risk, stay.news2, stay.alarm
        kept = ("age", "male", "hours", "responses", "rang")
        row.sealed = self._box.seal(json.dumps({name: getattr(stay, name) for name in kept}))
        self._session.add(row)
        self._session.commit()
        return self._stay(row)

    def add(self, stay):
        return self._fill(StayRow(created_by=self._owner), stay)

    def replace(self, stay):
        return self._fill(self._row(stay.id), stay)

    def search(self, offset, limit):
        query = select(StayRow).where(StayRow.created_by == self._owner)
        total = self._session.scalar(select(func.count()).select_from(query.subquery()))
        order = (StayRow.risk.desc().nulls_last(), StayRow.updated_at.desc(), StayRow.id.desc())
        rows = self._session.scalars(query.order_by(*order).offset(offset).limit(limit))
        return Page([stay for row in rows if (stay := self._stay(row))], total)

    def _row(self, stay_id: int) -> StayRow | None:
        row = self._session.get(StayRow, stay_id)
        return row if row and row.created_by == self._owner else None

    def get(self, stay_id):
        row = self._row(stay_id)
        return self._stay(row) if row else None

    def remove(self, stay_id):
        if not (row := self._row(stay_id)):
            return False
        self._session.delete(row)
        self._session.commit()
        return True
