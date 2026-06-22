"""
Pydantic v2 schema models for the Price Checking System.

These models define the data contracts used across the application for
validation, serialization, and API boundaries. Each model mirrors an
ORM table but remains decoupled from SQLAlchemy.
"""

from pydantic import BaseModel, Field
from decimal import Decimal
from datetime import datetime
from enum import Enum


class Role(str, Enum):
    """User role enumeration."""
    ADMIN = "admin"
    STORE_STAFF = "store_staff"
    CASHIER = "cashier"


class Category(BaseModel):
    """Schema for product categories."""
    category_id: int | None = None
    category_name: str = Field(..., max_length=100)
    description: str | None = Field(None, max_length=255)

    model_config = {"from_attributes": True}


class Product(BaseModel):
    """Schema for products with price and barcode information."""
    product_id: int | None = None
    category_id: int
    barcode: str = Field(..., max_length=50)
    product_name: str = Field(..., max_length=150)
    current_price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    unit: str | None = Field(None, max_length=30)
    is_active: bool = True
    category_name: str | None = None  # joined field for display

    model_config = {"from_attributes": True}


class User(BaseModel):
    """Schema for system users (admin and staff)."""
    user_id: int | None = None
    username: str = Field(..., max_length=50)
    password_hash: str = ""
    role: Role
    is_active: bool = True
    created_at: datetime | None = None
    failed_login_attempts: int = 0
    locked_until: datetime | None = None

    model_config = {"from_attributes": True}


class AuditLogEntry(BaseModel):
    """Schema for price-change audit log entries."""
    log_id: int | None = None
    product_id: int
    user_id: int
    old_price: Decimal
    new_price: Decimal
    timestamp: datetime | None = None
    product_name: str | None = None  # joined field
    username: str | None = None  # joined field

    model_config = {"from_attributes": True}
