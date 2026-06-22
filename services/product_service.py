"""
Product Service — CRUD operations for products with audit-logged price changes.

Key design decisions:
  • get_price_by_barcode raises typed exceptions so the UI layer can render
    distinct states (NotFound vs. Inactive) per FR-001.
  • update_product uses flush() + log_price_change() + commit() so the price
    change and its audit row live in the SAME database transaction (FR-005 AC2).
  • Barcode uniqueness is enforced at the service layer *before* hitting the
    DB constraint, so callers get a clean DuplicateBarcodeError instead of
    a raw IntegrityError.
"""

from decimal import Decimal

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models.db import get_session, ProductORM, CategoryORM
from models.schemas import Product
from services.audit_service import log_price_change


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class NotFoundError(Exception):
    """Raised when a product lookup finds no matching row."""

    def __init__(self, identifier):
        self.identifier = identifier
        super().__init__(f"Product not found: {identifier}")


class InactiveProductError(Exception):
    """Raised when a looked-up product has is_active=False."""

    def __init__(self, product_id: int, product_name: str = ""):
        self.product_id = product_id
        self.product_name = product_name
        super().__init__(f"Product {product_id} is inactive / discontinued")


class DuplicateBarcodeError(Exception):
    """Raised when a barcode is already assigned to another product."""

    def __init__(self, barcode: str):
        self.barcode = barcode
        super().__init__(f"Barcode already in use: {barcode}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _orm_to_schema(row: ProductORM, category_name: str | None = None) -> Product:
    """Convert a ProductORM instance to a Product Pydantic schema."""
    return Product(
        product_id=row.product_id,
        category_id=row.category_id,
        barcode=row.barcode,
        product_name=row.product_name,
        current_price=row.current_price,
        unit=row.unit,
        is_active=row.is_active,
        category_name=category_name,
    )


def _check_duplicate_barcode(
    session: Session,
    barcode: str,
    exclude_product_id: int | None = None,
) -> None:
    """Raise DuplicateBarcodeError if *barcode* is already taken."""
    query = session.query(ProductORM).filter(ProductORM.barcode == barcode)
    if exclude_product_id is not None:
        query = query.filter(ProductORM.product_id != exclude_product_id)
    if query.first() is not None:
        raise DuplicateBarcodeError(barcode)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_price_by_barcode(barcode: str) -> Product:
    """Look up a product by its barcode for the price-check screen.

    Raises:
        NotFoundError: No product with this barcode exists.
        InactiveProductError: Product exists but is_active is False.
    """
    with get_session() as session:
        result = (
            session.query(ProductORM, CategoryORM.category_name)
            .outerjoin(CategoryORM, ProductORM.category_id == CategoryORM.category_id)
            .filter(ProductORM.barcode == barcode)
            .first()
        )
        if result is None:
            raise NotFoundError(barcode)

        row, category_name = result
        if not row.is_active:
            raise InactiveProductError(row.product_id, row.product_name)

        return _orm_to_schema(row, category_name)


def get_products(
    search: str = "",
    category_id: int | None = None,
    is_active: bool | None = None,
    page: int = 1,
    per_page: int = 25,
) -> tuple[list[Product], int]:
    """Return a paginated, filterable product list.

    ``search`` matches against product_name or barcode (case-insensitive).
    """
    with get_session() as session:
        query = (
            session.query(ProductORM, CategoryORM.category_name)
            .outerjoin(CategoryORM, ProductORM.category_id == CategoryORM.category_id)
        )

        # ---- filters ------------------------------------------------------
        if search:
            pattern = f"%{search}%"
            query = query.filter(
                or_(
                    ProductORM.product_name.ilike(pattern),
                    ProductORM.barcode.ilike(pattern),
                )
            )
        if category_id is not None:
            query = query.filter(ProductORM.category_id == category_id)
        if is_active is not None:
            query = query.filter(ProductORM.is_active == is_active)

        # ---- total count --------------------------------------------------
        total_count = query.count()

        # ---- order + paginate ---------------------------------------------
        rows = (
            query
            .order_by(ProductORM.product_name.asc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        products = [_orm_to_schema(row, cat_name) for row, cat_name in rows]
        return products, total_count


def get_product_by_id(product_id: int) -> Product:
    """Fetch a single product by its primary key.

    Raises:
        NotFoundError: No product with this ID exists.
    """
    with get_session() as session:
        result = (
            session.query(ProductORM, CategoryORM.category_name)
            .outerjoin(CategoryORM, ProductORM.category_id == CategoryORM.category_id)
            .filter(ProductORM.product_id == product_id)
            .first()
        )
        if result is None:
            raise NotFoundError(product_id)

        row, category_name = result
        return _orm_to_schema(row, category_name)


def create_product(product: Product, actor_user_id: int) -> Product:
    """Insert a new product record.

    Validates barcode uniqueness before persisting.

    Raises:
        DuplicateBarcodeError: Barcode is already assigned to another product.
    """
    with get_session() as session:
        _check_duplicate_barcode(session, product.barcode)

        row = ProductORM(
            category_id=product.category_id,
            barcode=product.barcode,
            product_name=product.product_name,
            current_price=product.current_price,
            unit=product.unit,
            is_active=product.is_active,
        )
        session.add(row)
        session.commit()
        session.refresh(row)

        # Fetch category name for the response
        category_name = None
        if row.category_id:
            cat = session.query(CategoryORM).filter(
                CategoryORM.category_id == row.category_id
            ).first()
            if cat:
                category_name = cat.category_name

        return _orm_to_schema(row, category_name)


def update_product(product_id: int, data: dict, actor_user_id: int) -> Product:
    """Update one or more fields on an existing product.

    If ``current_price`` is being changed, an audit log entry is created
    in the **same transaction** (flush → log → commit) per FR-005 AC2.

    Raises:
        NotFoundError: No product with this ID exists.
        DuplicateBarcodeError: New barcode collides with another product.
    """
    with get_session() as session:
        row = session.query(ProductORM).filter(
            ProductORM.product_id == product_id
        ).first()
        if row is None:
            raise NotFoundError(product_id)

        # ---- check barcode uniqueness if barcode is being changed ---------
        if "barcode" in data and data["barcode"] != row.barcode:
            _check_duplicate_barcode(session, data["barcode"], exclude_product_id=product_id)

        # ---- capture old price before any mutation ------------------------
        old_price = row.current_price
        price_changed = (
            "current_price" in data
            and Decimal(str(data["current_price"])) != Decimal(str(old_price))
        )

        # ---- apply field updates ------------------------------------------
        updatable_fields = {
            "category_id",
            "barcode",
            "product_name",
            "current_price",
            "unit",
            "is_active",
        }
        for field, value in data.items():
            if field in updatable_fields:
                setattr(row, field, value)

        # ---- flush, then log price change in the same transaction ---------
        session.flush()

        if price_changed:
            log_price_change(
                session=session,
                product_id=product_id,
                user_id=actor_user_id,
                old_price=old_price,
                new_price=row.current_price,
            )

        session.commit()
        session.refresh(row)

        # Fetch category name for the response
        category_name = None
        if row.category_id:
            cat = session.query(CategoryORM).filter(
                CategoryORM.category_id == row.category_id
            ).first()
            if cat:
                category_name = cat.category_name

        return _orm_to_schema(row, category_name)


def deactivate_product(product_id: int, actor_user_id: int) -> Product:
    """Soft-delete a product by setting is_active=False.

    Raises:
        NotFoundError: No product with this ID exists.
    """
    return update_product(product_id, {"is_active": False}, actor_user_id)


def get_product_count_by_category(category_id: int) -> int:
    """Return the number of products assigned to *category_id*.

    Used by category_service to guard against deleting a category that
    still has products assigned.
    """
    with get_session() as session:
        count = (
            session.query(func.count(ProductORM.product_id))
            .filter(ProductORM.category_id == category_id)
            .scalar()
        )
        return count or 0
