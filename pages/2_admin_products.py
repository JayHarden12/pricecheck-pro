"""
Product Management page — admin-only CRUD for products.

Features:
- Search, category filter, active/inactive filter
- Paginated product table
- Create / Edit product dialogs with @st.dialog
- Price history in edit dialog expander
- Deactivate/Activate toggle
"""

import streamlit as st

st.set_page_config(
    page_title="PriceCheck Pro — Products",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

from decimal import Decimal, InvalidOperation

from components.sidebar import inject_global_css, render_sidebar
from components.auth_guard import require_auth
from models.schemas import Product
from services.product_service import (
    get_products,
    get_product_by_id,
    create_product,
    update_product,
    deactivate_product,
    DuplicateBarcodeError,
)
from services.category_service import get_categories
from services.audit_service import get_product_price_history

# ─── CSS & Auth ───
inject_global_css()
user = require_auth(allowed_roles=["admin"])
render_sidebar()

# ─── Session state defaults ───
if "product_page" not in st.session_state:
    st.session_state.product_page = 1
if "product_search" not in st.session_state:
    st.session_state.product_search = ""
if "product_category_filter" not in st.session_state:
    st.session_state.product_category_filter = "All"
if "product_status_filter" not in st.session_state:
    st.session_state.product_status_filter = "All"

ITEMS_PER_PAGE = 10

# ─── Page Header ───
st.markdown("""
<h1 style="font-size: 2rem; font-weight: 800; margin-bottom: 1.5rem;">
    📦 Product Management
</h1>
""", unsafe_allow_html=True)

# ─── Fetch categories for dropdowns ───
categories = get_categories()
category_names = ["All"] + [c.category_name for c in categories]
category_map = {c.category_name: c.category_id for c in categories}


# ─── Create Product Dialog ───
@st.dialog("New Product", width="large")
def product_create_dialog():
    """Dialog for creating a new product."""
    st.markdown("""
    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 1rem;">
        Fill in all required fields to add a new product to the catalog.
    </div>
    """, unsafe_allow_html=True)

    with st.form("create_product_form"):
        create_barcode = st.text_input("Barcode *", placeholder="e.g. 5901234123457")
        create_name = st.text_input("Product Name *", placeholder="e.g. Whole Milk 2L")

        cat_col, price_col = st.columns(2)
        with cat_col:
            cat_options = [c.category_name for c in categories]
            create_category = st.selectbox("Category *", options=cat_options if cat_options else ["No categories"])
        with price_col:
            create_price = st.text_input("Price *", placeholder="0.00")

        unit_col, active_col = st.columns(2)
        with unit_col:
            create_unit = st.text_input("Unit", placeholder="e.g. bottle, pack, kg")
        with active_col:
            create_active = st.checkbox("Active", value=True)

        submitted = st.form_submit_button("💾  Create Product", use_container_width=True, type="primary")

    if submitted:
        # Validation
        if not create_barcode or not create_name or not create_price:
            st.error("Please fill in all required fields (Barcode, Name, Price).")
            return
        if not cat_options:
            st.error("Please create a category first.")
            return

        try:
            price_val = Decimal(create_price)
            if price_val <= 0:
                st.error("Price must be greater than zero.")
                return
        except (InvalidOperation, ValueError):
            st.error("Please enter a valid price (e.g. 9.99).")
            return

        cat_id = category_map.get(create_category)
        if cat_id is None:
            st.error("Invalid category selected.")
            return

        try:
            new_prod = Product(
                category_id=cat_id,
                barcode=create_barcode.strip(),
                product_name=create_name.strip(),
                current_price=price_val,
                unit=create_unit.strip() if create_unit else None,
                is_active=create_active,
            )
            create_product(new_prod, user.user_id)
            st.success(f"✅ Product **{create_name}** created successfully!")
            st.rerun()
        except DuplicateBarcodeError:
            st.error(f"❌ A product with barcode **{create_barcode}** already exists.")
        except Exception as e:
            st.error(f"⚠️ Error creating product: {str(e)}")


# ─── Edit Product Dialog ───
@st.dialog("Edit Product", width="large")
def product_edit_dialog(product_id: int):
    """Dialog for editing an existing product."""
    product = get_product_by_id(product_id)
    if product is None:
        st.error("Product not found.")
        return

    st.markdown(f"""
    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 1rem;">
        Editing product: <strong>{product.product_name}</strong> (ID: {product.product_id})
    </div>
    """, unsafe_allow_html=True)

    with st.form("edit_product_form"):
        edit_barcode = st.text_input("Barcode *", value=product.barcode)
        edit_name = st.text_input("Product Name *", value=product.product_name)

        cat_col, price_col = st.columns(2)
        with cat_col:
            cat_options = [c.category_name for c in categories]
            current_cat_name = product.category_name or ""
            cat_index = cat_options.index(current_cat_name) if current_cat_name in cat_options else 0
            edit_category = st.selectbox("Category *", options=cat_options, index=cat_index)
        with price_col:
            edit_price = st.text_input("Price *", value=str(product.current_price))

        unit_col, active_col = st.columns(2)
        with unit_col:
            edit_unit = st.text_input("Unit", value=product.unit or "")
        with active_col:
            edit_active = st.checkbox("Active", value=product.is_active)

        submitted = st.form_submit_button("💾  Save Changes", use_container_width=True, type="primary")

    if submitted:
        if not edit_barcode or not edit_name or not edit_price:
            st.error("Please fill in all required fields.")
            return

        try:
            price_val = Decimal(edit_price)
            if price_val <= 0:
                st.error("Price must be greater than zero.")
                return
        except (InvalidOperation, ValueError):
            st.error("Please enter a valid price.")
            return

        cat_id = category_map.get(edit_category)
        if cat_id is None:
            st.error("Invalid category selected.")
            return

        try:
            update_data = {
                "barcode": edit_barcode.strip(),
                "product_name": edit_name.strip(),
                "category_id": cat_id,
                "current_price": price_val,
                "unit": edit_unit.strip() if edit_unit else None,
                "is_active": edit_active,
            }
            update_product(product.product_id, update_data, user.user_id)
            st.success(f"✅ Product **{edit_name}** updated successfully!")
            st.rerun()
        except DuplicateBarcodeError:
            st.error(f"❌ A different product with barcode **{edit_barcode}** already exists.")
        except Exception as e:
            st.error(f"⚠️ Error updating product: {str(e)}")

    # ─── Price History Expander ───
    with st.expander("📈 Price History", expanded=False):
        try:
            history, _ = get_product_price_history(product.product_id)
            if history:
                for entry in history:
                    change = entry.new_price - entry.old_price
                    if change > 0:
                        icon = "🔺"
                        color = "#10b981"
                        change_str = f"+${change:,.2f}"
                    elif change < 0:
                        icon = "🔻"
                        color = "#ef4444"
                        change_str = f"-${abs(change):,.2f}"
                    else:
                        icon = "➡️"
                        color = "#94a3b8"
                        change_str = "$0.00"

                    ts = entry.timestamp.strftime("%b %d, %Y %H:%M") if entry.timestamp else "—"
                    by = entry.username or "Unknown"

                    st.markdown(f"""
                    <div style="display: flex; justify-content: space-between; align-items: center;
                                padding: 0.5rem 0.75rem; margin-bottom: 0.35rem;
                                background: rgba(255,255,255,0.02); border-radius: 8px;
                                border: 1px solid rgba(255,255,255,0.04);">
                        <div>
                            <span style="font-size: 0.8rem; color: #64748b;">{ts}</span>
                            <span style="font-size: 0.8rem; color: #94a3b8; margin-left: 0.5rem;">by {by}</span>
                        </div>
                        <div style="font-weight: 600;">
                            ${entry.old_price:,.2f} → ${entry.new_price:,.2f}
                            <span style="color: {color}; margin-left: 0.5rem;">{icon} {change_str}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.caption("No price changes recorded for this product.")
        except Exception:
            st.caption("Unable to load price history.")


# ─── Toolbar ───
toolbar_col1, toolbar_col2, toolbar_col3, toolbar_col4 = st.columns([3, 2, 2, 1])

with toolbar_col1:
    search_query = st.text_input(
        "Search",
        value=st.session_state.product_search,
        placeholder="🔎 Search by name or barcode...",
        label_visibility="collapsed",
        key="product_search_input",
    )
    if search_query != st.session_state.product_search:
        st.session_state.product_search = search_query
        st.session_state.product_page = 1

with toolbar_col2:
    cat_filter = st.selectbox(
        "Category",
        options=category_names,
        index=category_names.index(st.session_state.product_category_filter)
        if st.session_state.product_category_filter in category_names else 0,
        label_visibility="collapsed",
        key="product_cat_filter_input",
    )
    if cat_filter != st.session_state.product_category_filter:
        st.session_state.product_category_filter = cat_filter
        st.session_state.product_page = 1

with toolbar_col3:
    status_options = ["All", "Active", "Inactive"]
    status_filter = st.selectbox(
        "Status",
        options=status_options,
        index=status_options.index(st.session_state.product_status_filter),
        label_visibility="collapsed",
        key="product_status_filter_input",
    )
    if status_filter != st.session_state.product_status_filter:
        st.session_state.product_status_filter = status_filter
        st.session_state.product_page = 1

with toolbar_col4:
    if st.button("➕ New Product", use_container_width=True, type="primary"):
        product_create_dialog()

# ─── Fetch & Filter Products ───
all_products, _ = get_products(per_page=10000)

# Apply filters
filtered = all_products

if st.session_state.product_search:
    q = st.session_state.product_search.lower()
    filtered = [
        p for p in filtered
        if q in p.product_name.lower() or q in p.barcode.lower()
    ]

if st.session_state.product_category_filter != "All":
    filtered = [
        p for p in filtered
        if p.category_name == st.session_state.product_category_filter
    ]

if st.session_state.product_status_filter == "Active":
    filtered = [p for p in filtered if p.is_active]
elif st.session_state.product_status_filter == "Inactive":
    filtered = [p for p in filtered if not p.is_active]

# ─── Pagination ───
total_items = len(filtered)
total_pages = max(1, (total_items + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)

# Clamp page
if st.session_state.product_page > total_pages:
    st.session_state.product_page = total_pages
if st.session_state.product_page < 1:
    st.session_state.product_page = 1

start_idx = (st.session_state.product_page - 1) * ITEMS_PER_PAGE
end_idx = start_idx + ITEMS_PER_PAGE
page_products = filtered[start_idx:end_idx]

# ─── Product Table ───
if page_products:
    # Table header
    header_cols = st.columns([2, 3, 2, 1.5, 1, 1, 2])
    headers = ["Barcode", "Name", "Category", "Price", "Unit", "Status", "Actions"]
    for col, header in zip(header_cols, headers):
        col.markdown(f"""
        <div style="font-size: 0.7rem; color: #64748b; text-transform: uppercase;
                    letter-spacing: 0.08em; font-weight: 700; padding-bottom: 0.5rem;
                    border-bottom: 1px solid rgba(255,255,255,0.06);">
            {header}
        </div>
        """, unsafe_allow_html=True)

    # Table rows
    for product in page_products:
        row_cols = st.columns([2, 3, 2, 1.5, 1, 1, 2])

        with row_cols[0]:
            st.markdown(f"""
            <div style="padding: 0.6rem 0; font-family: 'Inter', monospace;
                        font-size: 0.85rem; color: #94a3b8;">
                {product.barcode}
            </div>
            """, unsafe_allow_html=True)

        with row_cols[1]:
            st.markdown(f"""
            <div style="padding: 0.6rem 0; font-weight: 600; font-size: 0.9rem;">
                {product.product_name}
            </div>
            """, unsafe_allow_html=True)

        with row_cols[2]:
            st.markdown(f"""
            <div style="padding: 0.6rem 0; font-size: 0.85rem; color: #94a3b8;">
                {product.category_name or '—'}
            </div>
            """, unsafe_allow_html=True)

        with row_cols[3]:
            st.markdown(f"""
            <div style="padding: 0.6rem 0; font-weight: 700; font-size: 0.95rem;
                        color: #10b981;">
                ${product.current_price:,.2f}
            </div>
            """, unsafe_allow_html=True)

        with row_cols[4]:
            st.markdown(f"""
            <div style="padding: 0.6rem 0; font-size: 0.85rem; color: #94a3b8;">
                {product.unit or '—'}
            </div>
            """, unsafe_allow_html=True)

        with row_cols[5]:
            if product.is_active:
                st.markdown('<div style="padding: 0.6rem 0;"><span class="status-badge active">Active</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div style="padding: 0.6rem 0;"><span class="status-badge inactive">Inactive</span></div>', unsafe_allow_html=True)

        with row_cols[6]:
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                if st.button("✏️", key=f"edit_{product.product_id}", help="Edit product"):
                    product_edit_dialog(product.product_id)
            with btn_col2:
                if product.is_active:
                    if st.button("⏸️", key=f"deact_{product.product_id}", help="Deactivate"):
                        try:
                            deactivate_product(product.product_id, user.user_id)
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))
                else:
                    if st.button("▶️", key=f"act_{product.product_id}", help="Activate"):
                        try:
                            update_product(product.product_id, {"is_active": True}, user.user_id)
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))

    # ─── Pagination Controls ───
    st.markdown("<br>", unsafe_allow_html=True)
    pag_left, pag_center, pag_right = st.columns([1, 2, 1])

    with pag_left:
        if st.button("← Previous", disabled=(st.session_state.product_page <= 1), use_container_width=True):
            st.session_state.product_page -= 1
            st.rerun()

    with pag_center:
        st.markdown(f"""
        <div class="pagination-info">
            Page {st.session_state.product_page} of {total_pages}
            · Showing {start_idx + 1}–{min(end_idx, total_items)} of {total_items} products
        </div>
        """, unsafe_allow_html=True)

    with pag_right:
        if st.button("Next →", disabled=(st.session_state.product_page >= total_pages), use_container_width=True):
            st.session_state.product_page += 1
            st.rerun()

else:
    st.markdown("""
    <div style="text-align: center; padding: 4rem 2rem; color: #64748b;">
        <div style="font-size: 3rem; margin-bottom: 0.75rem;">📦</div>
        <div style="font-size: 1.1rem; font-weight: 600;">No products found</div>
        <div style="font-size: 0.9rem; margin-top: 0.25rem;">
            Try adjusting your filters or add a new product.
        </div>
    </div>
    """, unsafe_allow_html=True)
