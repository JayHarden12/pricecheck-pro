"""
SQLAlchemy 2.0 ORM definitions, engine management, and database seeding
for the Price Checking System.

Uses SQLite with check_same_thread=False for Streamlit compatibility.
Engine is cached via @st.cache_resource to avoid repeated connections.
"""

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal

import bcrypt
import streamlit as st
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    create_engine,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)


# ---------------------------------------------------------------------------
# Base class (SQLAlchemy 2.0 style)
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------

class CategoryORM(Base):
    """Represents a product category (e.g. Beverages, Bakery)."""
    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    category_name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    # Relationships
    products: Mapped[list["ProductORM"]] = relationship(
        "ProductORM", back_populates="category", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<CategoryORM(category_id={self.category_id}, name='{self.category_name}')>"


class ProductORM(Base):
    """Represents a retail product with barcode and pricing information."""
    __tablename__ = "products"

    product_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories.category_id"), nullable=False
    )
    barcode: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    product_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    current_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    unit: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )

    # Relationships
    category: Mapped["CategoryORM"] = relationship(
        "CategoryORM", back_populates="products"
    )
    audit_logs: Mapped[list["AuditLogORM"]] = relationship(
        "AuditLogORM", back_populates="product", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<ProductORM(product_id={self.product_id}, "
            f"barcode='{self.barcode}', name='{self.product_name}')>"
        )


class UserORM(Base):
    """Represents a system user (admin or staff)."""
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    username: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    role: Mapped[str] = mapped_column(
        String(10), nullable=False, default="staff"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, default=0
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    # Relationships
    audit_logs: Mapped[list["AuditLogORM"]] = relationship(
        "AuditLogORM", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<UserORM(user_id={self.user_id}, "
            f"username='{self.username}', role='{self.role}')>"
        )


class AuditLogORM(Base):
    """Records every price change for audit / compliance purposes."""
    __tablename__ = "audit_logs"

    log_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.product_id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id"), nullable=False
    )
    old_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    new_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    product: Mapped["ProductORM"] = relationship(
        "ProductORM", back_populates="audit_logs"
    )
    user: Mapped["UserORM"] = relationship(
        "UserORM", back_populates="audit_logs"
    )

    def __repr__(self) -> str:
        return (
            f"<AuditLogORM(log_id={self.log_id}, "
            f"product_id={self.product_id}, "
            f"old={self.old_price} -> new={self.new_price})>"
        )


# ---------------------------------------------------------------------------
# Engine & Session helpers
# ---------------------------------------------------------------------------

# Resolve the database path relative to the project root
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DB_PATH = os.path.join(_PROJECT_ROOT, "price_checker.db")
_DB_URL = f"sqlite:///{_DB_PATH}"


@st.cache_resource
def get_engine():
    """
    Return a singleton SQLAlchemy Engine.

    Cached by Streamlit so only one engine is created per app lifetime.
    ``check_same_thread=False`` is required for SQLite when used from
    multiple Streamlit re-run threads.
    """
    engine = create_engine(
        _DB_URL,
        connect_args={"check_same_thread": False},
        echo=False,
    )
    return engine


@contextmanager
def get_session():
    """
    Context-manager that yields a SQLAlchemy ``Session`` and handles
    commit / rollback automatically.

    Usage::

        with get_session() as session:
            session.add(some_orm_object)
    """
    engine = get_engine()
    session_factory = sessionmaker(bind=engine)
    session: Session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Database initialisation & seeding
# ---------------------------------------------------------------------------

def _hash_password(plain: str) -> str:
    """Hash a plain-text password with bcrypt and return the UTF-8 string."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def init_db() -> None:
    """
    Initialise the database:

    1. Create all tables defined on ``Base.metadata``.
    2. Seed a default **admin** user if the ``users`` table is empty.
    3. Seed three default categories if the ``categories`` table is empty.
    4. Seed five sample products if the ``products`` table is empty.
    """
    engine = get_engine()

    # 1. Create tables --------------------------------------------------
    Base.metadata.create_all(bind=engine)

    with get_session() as session:
        # 2. Seed default users ------------------------------------
        user_count = session.query(UserORM).count()
        if user_count == 0:
            users = [
                UserORM(
                    username="admin",
                    password_hash=_hash_password("admin123"),
                    role="admin",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                ),
                UserORM(
                    username="staff",
                    password_hash=_hash_password("staff123"),
                    role="store_staff",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                ),
                UserORM(
                    username="cashier",
                    password_hash=_hash_password("cashier123"),
                    role="cashier",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                )
            ]
            session.add_all(users)
            session.flush()
        else:
            # Migration step for existing 'staff' roles to 'store_staff'
            old_staff = session.query(UserORM).filter(UserORM.role == "staff").all()
            for u in old_staff:
                u.role = "store_staff"
            session.flush()

            # Seed cashier and store_staff if they don't exist
            if not session.query(UserORM).filter(UserORM.username == "staff").first():
                session.add(UserORM(
                    username="staff",
                    password_hash=_hash_password("staff123"),
                    role="store_staff",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                ))
            if not session.query(UserORM).filter(UserORM.username == "cashier").first():
                session.add(UserORM(
                    username="cashier",
                    password_hash=_hash_password("cashier123"),
                    role="cashier",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                ))
            session.flush()


        # 3. Seed default categories ------------------------------------
        category_count = session.query(CategoryORM).count()
        if category_count == 0:
            categories = [
                CategoryORM(
                    category_name="Beverages",
                    description="Drinks including water, juice, soda, and energy drinks",
                ),
                CategoryORM(
                    category_name="Bakery",
                    description="Freshly baked bread, pastries, and cakes",
                ),
                CategoryORM(
                    category_name="Dairy",
                    description="Milk, cheese, yoghurt, and other dairy products",
                ),
            ]
            session.add_all(categories)
            session.flush()  # ensure category_ids are assigned

        # 4. Seed sample products ---------------------------------------
        product_count = session.query(ProductORM).count()
        if product_count == 0:
            # Fetch category IDs for linking
            beverages = (
                session.query(CategoryORM)
                .filter_by(category_name="Beverages")
                .first()
            )
            bakery = (
                session.query(CategoryORM)
                .filter_by(category_name="Bakery")
                .first()
            )
            dairy = (
                session.query(CategoryORM)
                .filter_by(category_name="Dairy")
                .first()
            )

            sample_products = [
                ProductORM(
                    category_id=beverages.category_id,
                    barcode="5901234123457",
                    product_name="Spring Water 1.5L",
                    current_price=Decimal("1.50"),
                    unit="bottle",
                    is_active=True,
                ),
                ProductORM(
                    category_id=beverages.category_id,
                    barcode="4006381333931",
                    product_name="Orange Juice 1L",
                    current_price=Decimal("3.99"),
                    unit="carton",
                    is_active=True,
                ),
                ProductORM(
                    category_id=bakery.category_id,
                    barcode="7622210100238",
                    product_name="Whole Wheat Bread 700g",
                    current_price=Decimal("2.49"),
                    unit="loaf",
                    is_active=True,
                ),
                ProductORM(
                    category_id=bakery.category_id,
                    barcode="8076809513722",
                    product_name="Butter Croissant 4-Pack",
                    current_price=Decimal("4.25"),
                    unit="pack",
                    is_active=True,
                ),
                ProductORM(
                    category_id=dairy.category_id,
                    barcode="5000159484695",
                    product_name="Full Cream Milk 2L",
                    current_price=Decimal("2.89"),
                    unit="bottle",
                    is_active=True,
                ),
            ]
            session.add_all(sample_products)
