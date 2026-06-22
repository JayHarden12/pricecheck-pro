"""
Price lookup result card component.

Renders visually distinct cards for four lookup states:
  - found: Large green price display with product details
  - not_found: Warning card prompting barcode re-check
  - inactive: Info card showing discontinued product
  - error: Error card for database / connectivity issues
"""

import streamlit as st
from decimal import Decimal


def render_price_card(state: str, product=None, error_msg: str = ""):
    """Render a price lookup result card.

    Args:
        state: One of 'found', 'not_found', 'inactive', 'error'.
        product: Product schema object (required for 'found' and 'inactive' states).
        error_msg: Optional custom error message for the 'error' state.
    """
    if state == "found" and product is not None:
        _render_found(product)
    elif state == "not_found":
        _render_not_found()
    elif state == "inactive" and product is not None:
        _render_inactive(product)
    elif state == "error":
        _render_error(error_msg)


def _render_found(product):
    """Render the 'found' state — a visually striking price card."""
    price_str = f"${product.current_price:,.2f}"
    unit_str = f"/ {product.unit}" if product.unit else ""
    category_str = product.category_name or "Uncategorized"

    st.markdown(f"""
    <div class="price-card">
        <div class="product-name">{product.product_name}</div>
        <div class="product-meta">
            <span>📁 {category_str}</span>
            <span>📦 {product.barcode}</span>
            {f'<span>📏 {product.unit}</span>' if product.unit else ''}
        </div>
        <div class="price-display">
            {price_str} <span style="font-size: 1.5rem; font-weight: 600;
                                     color: #6ee7b7;">{unit_str}</span>
        </div>
        <div style="margin-top: 1rem; display: flex; align-items: center; gap: 0.5rem;">
            <span class="status-badge active">In Stock</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def _render_not_found():
    """Render the 'not_found' state — a warning card."""
    st.markdown("""
    <div class="status-card warning">
        <div class="status-icon">⚠️</div>
        <div class="status-title">Product Not Found</div>
        <div class="status-message">
            No product matches this barcode. Please check the barcode and try again.
            If the problem persists, contact a store administrator.
        </div>
    </div>
    """, unsafe_allow_html=True)


def _render_inactive(product):
    """Render the 'inactive' state — an info card for discontinued products."""
    st.markdown(f"""
    <div class="status-card info">
        <div class="status-icon">ℹ️</div>
        <div class="status-title">Product Discontinued</div>
        <div class="status-message">
            <strong>{product.product_name}</strong> (barcode: {product.barcode})
            has been discontinued and is no longer available for sale.
            Please remove this item from the shelf or contact your manager.
        </div>
    </div>
    """, unsafe_allow_html=True)


def _render_error(error_msg: str):
    """Render the 'error' state — a red error card."""
    message = error_msg if error_msg else (
        "Couldn't reach the database. Please try again in a moment. "
        "If the problem persists, contact technical support."
    )
    st.markdown(f"""
    <div class="status-card error">
        <div class="status-icon">❌</div>
        <div class="status-title">System Error</div>
        <div class="status-message">{message}</div>
    </div>
    """, unsafe_allow_html=True)
