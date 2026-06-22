"""
Category Service — CRUD for product categories with referential integrity checks.

Categories cannot be deleted while products are assigned to them. Name
uniqueness is enforced at the service layer for clean error messages.
"""

from sqlalchemy import func

from models.db import get_session, CategoryORM
from models.schemas import Category
from services.product_service import get_product_count_by_category, NotFoundError


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class DuplicateNameError(Exception):
    """Raised when a category name already exists."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Category name already exists: {name}")


class CategoryInUseError(Exception):
    """Raised when trying to delete a category that has products assigned."""

    def __init__(self, category_id: int, product_count: int):
        self.category_id = category_id
        self.product_count = product_count
        super().__init__(
            f"Cannot delete category {category_id}: "
            f"{product_count} product(s) still assigned"
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _orm_to_schema(row: CategoryORM) -> Category:
    """Convert a CategoryORM instance to a Category Pydantic schema."""
    return Category(
        category_id=row.category_id,
        category_name=row.category_name,
        description=row.description,
    )


def _check_duplicate_name(
    session,
    name: str,
    exclude_category_id: int | None = None,
) -> None:
    """Raise DuplicateNameError if *name* is already taken (case-insensitive)."""
    query = session.query(CategoryORM).filter(
        func.lower(CategoryORM.category_name) == name.lower()
    )
    if exclude_category_id is not None:
        query = query.filter(CategoryORM.category_id != exclude_category_id)
    if query.first() is not None:
        raise DuplicateNameError(name)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_categories() -> list[Category]:
    """Return all categories ordered alphabetically by name."""
    with get_session() as session:
        rows = (
            session.query(CategoryORM)
            .order_by(CategoryORM.category_name.asc())
            .all()
        )
        return [_orm_to_schema(row) for row in rows]


def get_category_by_id(category_id: int) -> Category:
    """Fetch a single category by its primary key.

    Raises:
        NotFoundError: No category with this ID exists.
    """
    with get_session() as session:
        row = session.query(CategoryORM).filter(
            CategoryORM.category_id == category_id
        ).first()
        if row is None:
            raise NotFoundError(category_id)
        return _orm_to_schema(row)


def create_category(category: Category) -> Category:
    """Insert a new category record.

    Raises:
        DuplicateNameError: A category with this name already exists.
    """
    with get_session() as session:
        _check_duplicate_name(session, category.category_name)

        row = CategoryORM(
            category_name=category.category_name,
            description=category.description,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return _orm_to_schema(row)


def update_category(category_id: int, data: dict) -> Category:
    """Update one or more fields on an existing category.

    Raises:
        NotFoundError: No category with this ID exists.
        DuplicateNameError: New name collides with another category.
    """
    with get_session() as session:
        row = session.query(CategoryORM).filter(
            CategoryORM.category_id == category_id
        ).first()
        if row is None:
            raise NotFoundError(category_id)

        # Check uniqueness if the name is being changed
        if "category_name" in data and data["category_name"] != row.category_name:
            _check_duplicate_name(
                session, data["category_name"], exclude_category_id=category_id
            )

        # Apply updates
        updatable_fields = {"category_name", "description"}
        for field, value in data.items():
            if field in updatable_fields:
                setattr(row, field, value)

        session.commit()
        session.refresh(row)
        return _orm_to_schema(row)


def delete_category(category_id: int) -> None:
    """Delete a category if no products are assigned to it.

    Raises:
        NotFoundError: No category with this ID exists.
        CategoryInUseError: Products are still assigned to this category.
    """
    # First verify the category exists
    with get_session() as session:
        row = session.query(CategoryORM).filter(
            CategoryORM.category_id == category_id
        ).first()
        if row is None:
            raise NotFoundError(category_id)

    # Check for assigned products (uses product_service)
    product_count = get_product_count_by_category(category_id)
    if product_count > 0:
        raise CategoryInUseError(category_id, product_count)

    # Safe to delete
    with get_session() as session:
        row = session.query(CategoryORM).filter(
            CategoryORM.category_id == category_id
        ).first()
        if row is not None:
            session.delete(row)
            session.commit()
