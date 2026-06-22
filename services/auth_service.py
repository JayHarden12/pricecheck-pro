"""
Auth Service — authentication, session management, and user administration.

Design notes:
  • Streamlit (``st``) is imported lazily only in functions that touch
    ``st.session_state`` so that the remaining service functions stay
    testable without a running Streamlit server.
  • Account lockout uses a 15-minute window after 3 consecutive failures
    (FR-004 AC3).  ``locked_until`` is stored on the UserORM row so the
    lock survives app restarts.
  • Passwords are hashed with bcrypt; the round count defaults to 12 and
    can be overridden via the ``PASSWORD_HASH_ROUNDS`` environment variable.
"""

import os
from datetime import datetime, timedelta

import bcrypt
from sqlalchemy import func

from models.db import get_session, UserORM
from models.schemas import User, Role


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

_BCRYPT_ROUNDS: int = int(os.environ.get("PASSWORD_HASH_ROUNDS", "12"))
_MAX_FAILED_ATTEMPTS: int = 3
_LOCKOUT_DURATION: timedelta = timedelta(minutes=15)


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class InvalidCredentialsError(Exception):
    """Raised when username or password is incorrect, or account is disabled."""

    def __init__(self, message: str = "Invalid username or password"):
        super().__init__(message)


class AccountLockedError(Exception):
    """Raised when the account is temporarily locked due to repeated failures."""

    def __init__(self, locked_until: datetime):
        self.locked_until = locked_until
        super().__init__(
            f"Account is locked until {locked_until.strftime('%H:%M:%S')}"
        )


class DuplicateUsernameError(Exception):
    """Raised when a username is already taken."""

    def __init__(self, username: str):
        self.username = username
        super().__init__(f"Username already exists: {username}")


# ---------------------------------------------------------------------------
# Password helpers (pure functions — no DB, no Streamlit)
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Return a bcrypt hash of *password*."""
    salt = bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Return True if *password* matches *password_hash*."""
    return bcrypt.checkpw(
        password.encode("utf-8"),
        password_hash.encode("utf-8"),
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _orm_to_schema(row: UserORM, include_hash: bool = False) -> User:
    """Convert a UserORM instance to a User Pydantic schema.

    By default the ``password_hash`` field is blanked out so it never
    leaks to the UI layer.
    """
    return User(
        user_id=row.user_id,
        username=row.username,
        password_hash=row.password_hash if include_hash else "",
        role=Role(row.role) if isinstance(row.role, str) else row.role,
        is_active=row.is_active,
        created_at=row.created_at,
    )


def _check_duplicate_username(
    session,
    username: str,
    exclude_user_id: int | None = None,
) -> None:
    """Raise DuplicateUsernameError if *username* is already taken."""
    query = session.query(UserORM).filter(
        func.lower(UserORM.username) == username.lower()
    )
    if exclude_user_id is not None:
        query = query.filter(UserORM.user_id != exclude_user_id)
    if query.first() is not None:
        raise DuplicateUsernameError(username)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def authenticate(username: str, password: str) -> User:
    """Validate credentials and return the authenticated User.

    Implements account lockout after ``_MAX_FAILED_ATTEMPTS`` consecutive
    failures.  On success, ``failed_login_attempts`` is reset to 0.

    Raises:
        InvalidCredentialsError: Username not found, wrong password, or
            account disabled.
        AccountLockedError: Too many failed attempts — account is
            temporarily locked.
    """
    with get_session() as session:
        row = session.query(UserORM).filter(
            func.lower(UserORM.username) == username.lower()
        ).first()

        # Unknown username — generic error (no account-status leak)
        if row is None:
            raise InvalidCredentialsError()

        # Disabled account — same generic error
        if not row.is_active:
            raise InvalidCredentialsError()

        # Check lockout
        now = datetime.utcnow()
        if row.locked_until is not None and row.locked_until > now:
            raise AccountLockedError(row.locked_until)

        # Verify password
        if not verify_password(password, row.password_hash):
            # --- failure path: increment counter, maybe lock ---------------
            row.failed_login_attempts = (row.failed_login_attempts or 0) + 1
            if row.failed_login_attempts >= _MAX_FAILED_ATTEMPTS:
                row.locked_until = now + _LOCKOUT_DURATION
            session.commit()
            raise InvalidCredentialsError()

        # --- success path: reset counters ----------------------------------
        row.failed_login_attempts = 0
        row.locked_until = None
        session.commit()

        return _orm_to_schema(row, include_hash=False)


# ---------------------------------------------------------------------------
# Session management (Streamlit-dependent — import st lazily)
# ---------------------------------------------------------------------------

def get_current_user() -> User | None:
    """Return the logged-in User from Streamlit session state, or None."""
    import streamlit as st
    return st.session_state.get("user")


def login_user(user: User) -> None:
    """Store the authenticated user in Streamlit session state."""
    import streamlit as st
    st.session_state["user"] = user
    st.session_state["role"] = user.role


def logout_user() -> None:
    """Clear authentication data from Streamlit session state."""
    import streamlit as st
    keys_to_clear = ["user", "role", "recent_lookups"]
    for key in keys_to_clear:
        st.session_state.pop(key, None)


# ---------------------------------------------------------------------------
# User administration
# ---------------------------------------------------------------------------

def create_user(
    username: str,
    password: str,
    role: str | Role,
    actor_user_id: int,
) -> User:
    """Create a new user account with a hashed password.

    Raises:
        DuplicateUsernameError: The username is already taken.
    """
    with get_session() as session:
        _check_duplicate_username(session, username)

        role_value = role.value if isinstance(role, Role) else role

        row = UserORM(
            username=username,
            password_hash=hash_password(password),
            role=role_value,
            is_active=True,
            created_at=datetime.utcnow(),
            failed_login_attempts=0,
            locked_until=None,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return _orm_to_schema(row, include_hash=False)


def update_user(
    user_id: int,
    data: dict,
    actor_user_id: int,
) -> User:
    """Update one or more fields on an existing user account.

    If ``password`` is included in *data*, it is hashed before storage.
    If ``username`` is being changed, uniqueness is checked.

    Raises:
        NotFoundError (via product_service pattern): No user with this ID.
        DuplicateUsernameError: New username collides with an existing one.
    """
    with get_session() as session:
        row = session.query(UserORM).filter(
            UserORM.user_id == user_id
        ).first()
        if row is None:
            from services.product_service import NotFoundError
            raise NotFoundError(user_id)

        # Check username uniqueness if it's being changed
        if "username" in data and data["username"] != row.username:
            _check_duplicate_username(session, data["username"], exclude_user_id=user_id)

        # Apply field updates
        updatable_fields = {"username", "role", "is_active"}
        for field, value in data.items():
            if field in updatable_fields:
                if field == "role" and isinstance(value, Role):
                    value = value.value
                setattr(row, field, value)

        # Hash password if it's being changed
        if "password" in data and data["password"]:
            row.password_hash = hash_password(data["password"])

        session.commit()
        session.refresh(row)
        return _orm_to_schema(row, include_hash=False)


def get_users(
    page: int = 1,
    per_page: int = 25,
) -> tuple[list[User], int]:
    """Return a paginated list of all user accounts.

    Users are ordered by username ascending.  Password hashes are
    never included in the returned schemas.
    """
    with get_session() as session:
        total_count = session.query(func.count(UserORM.user_id)).scalar() or 0

        rows = (
            session.query(UserORM)
            .order_by(UserORM.username.asc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        users = [_orm_to_schema(row, include_hash=False) for row in rows]
        return users, total_count
