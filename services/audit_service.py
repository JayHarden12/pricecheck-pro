"""
Audit Service — price-change audit logging and history retrieval.

All audit log entries are immutable once created. The log_price_change()
function operates within a caller-provided session so that the audit row
is committed atomically with the price update (FR-005 AC2).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, and_
from sqlalchemy.orm import Session, joinedload

from models.db import get_session, AuditLogORM, ProductORM, UserORM
from models.schemas import AuditLogEntry


# ---------------------------------------------------------------------------
# Write — called from product_service inside an existing transaction
# ---------------------------------------------------------------------------

def log_price_change(
    session: Session,
    product_id: int,
    user_id: int,
    old_price: Decimal,
    new_price: Decimal,
) -> AuditLogORM:
    """Create an audit log row within the SAME session/transaction.

    The caller is responsible for committing the session.  This ensures
    that the price update and its audit trail are atomic (FR-005 AC2).
    """
    audit_row = AuditLogORM(
        product_id=product_id,
        user_id=user_id,
        old_price=old_price,
        new_price=new_price,
        timestamp=datetime.utcnow(),
    )
    session.add(audit_row)
    session.flush()  # assign log_id without committing
    return audit_row


# ---------------------------------------------------------------------------
# Read — paginated / filterable audit log queries
# ---------------------------------------------------------------------------

def get_audit_log(
    product_id: int | None = None,
    user_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[AuditLogEntry], int]:
    """Return paginated audit log entries with optional filters.

    Joins ProductORM and UserORM so that each returned AuditLogEntry
    carries ``product_name`` and ``username`` for display purposes.
    Results are ordered by timestamp descending (most recent first).
    """
    with get_session() as session:
        query = (
            session.query(AuditLogORM, ProductORM.product_name, UserORM.username)
            .join(ProductORM, AuditLogORM.product_id == ProductORM.product_id)
            .join(UserORM, AuditLogORM.user_id == UserORM.user_id)
        )

        # ---- apply filters ------------------------------------------------
        filters = []
        if product_id is not None:
            filters.append(AuditLogORM.product_id == product_id)
        if user_id is not None:
            filters.append(AuditLogORM.user_id == user_id)
        if start_date is not None:
            filters.append(AuditLogORM.timestamp >= start_date)
        if end_date is not None:
            filters.append(AuditLogORM.timestamp <= end_date)

        if filters:
            query = query.filter(and_(*filters))

        # ---- total count (before pagination) ------------------------------
        total_count = query.count()

        # ---- order + paginate ---------------------------------------------
        rows = (
            query
            .order_by(AuditLogORM.timestamp.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        entries: list[AuditLogEntry] = []
        for audit_row, product_name, username in rows:
            entry = AuditLogEntry(
                log_id=audit_row.log_id,
                product_id=audit_row.product_id,
                user_id=audit_row.user_id,
                old_price=audit_row.old_price,
                new_price=audit_row.new_price,
                timestamp=audit_row.timestamp,
                product_name=product_name,
                username=username,
            )
            entries.append(entry)

        return entries, total_count


def get_product_price_history(
    product_id: int,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[AuditLogEntry], int]:
    """Convenience wrapper: return the price-change history for one product.

    Delegates to ``get_audit_log`` with the product_id filter pre-set.
    """
    return get_audit_log(product_id=product_id, page=page, per_page=per_page)
