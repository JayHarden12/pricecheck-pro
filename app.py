"""
PriceCheck Pro — Main Entry Point & Admin Dashboard.

This is the Streamlit app's main file. It:
1. Initialises the database on first run.
2. Injects the global premium CSS.
3. Redirects unauthenticated users to the login page.
4. Redirects staff users to the price lookup page.
5. Shows an admin dashboard with key metrics and recent price changes.
"""

import streamlit as st

st.set_page_config(
    page_title="PriceCheck Pro",
    page_icon="🏷️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from models.db import init_db, get_session, ProductORM, CategoryORM, AuditLogORM, UserORM
from components.sidebar import inject_global_css, render_sidebar
from services.auth_service import get_current_user

# ─── Initialise Database ───
init_db()

# ─── Inject Global CSS ───
inject_global_css()

# ─── Auth Check ───
user = get_current_user()
if user is None:
    st.switch_page("pages/0_login.py")
    st.stop()

# Staff users go directly to lookup
role_val = user.role.value if hasattr(user.role, "value") else user.role
if role_val != "admin":
    st.switch_page("pages/1_lookup.py")
    st.stop()

# ─── Sidebar ───
render_sidebar()

# ─── Dashboard Header ───
st.markdown(f"""
<div class="dashboard-header">
    <div class="welcome">Welcome back,</div>
    <div class="title">{user.username} 👋</div>
</div>
""", unsafe_allow_html=True)

# ─── Key Metrics ───
with get_session() as session:
    total_products = session.query(ProductORM).count()
    active_products = session.query(ProductORM).filter(ProductORM.is_active == True).count()
    total_categories = session.query(CategoryORM).count()

    # Price changes in last 7 days
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_changes_count = (
        session.query(AuditLogORM)
        .filter(AuditLogORM.timestamp >= seven_days_ago)
        .count()
    )

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Total Products",
        value=total_products,
    )

with col2:
    inactive_count = total_products - active_products
    st.metric(
        label="Active Products",
        value=active_products,
        delta=f"-{inactive_count} inactive" if inactive_count > 0 else "All active",
        delta_color="off" if inactive_count > 0 else "normal",
    )

with col3:
    st.metric(
        label="Categories",
        value=total_categories,
    )

with col4:
    st.metric(
        label="Price Changes (7d)",
        value=recent_changes_count,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ─── Two-Column Layout: Recent Changes + Quick Actions ───
left_col, right_col = st.columns([3, 1])

with left_col:
    st.markdown('<div class="section-header">📈 Recent Price Changes</div>', unsafe_allow_html=True)

    with get_session() as session:
        recent_logs = (
            session.query(AuditLogORM)
            .join(ProductORM, AuditLogORM.product_id == ProductORM.product_id)
            .join(UserORM, AuditLogORM.user_id == UserORM.user_id)
            .order_by(AuditLogORM.timestamp.desc())
            .limit(10)
            .all()
        )

        if recent_logs:
            # Build table HTML
            rows_html = ""
            for log in recent_logs:
                old_p = f"${log.old_price:,.2f}"
                new_p = f"${log.new_price:,.2f}"
                change = log.new_price - log.old_price
                if change > 0:
                    change_str = f'<span class="price-increase">+${change:,.2f}</span>'
                elif change < 0:
                    change_str = f'<span class="price-decrease">-${abs(change):,.2f}</span>'
                else:
                    change_str = f'<span style="color: #94a3b8;">$0.00</span>'

                timestamp_str = log.timestamp.strftime("%b %d, %H:%M") if log.timestamp else "—"
                product_name = log.product.product_name if log.product else "Unknown"
                username = log.user.username if log.user else "Unknown"

                rows_html += f"""<tr>
<td style="padding: 0.65rem 1rem; font-size: 0.85rem; color: #94a3b8;">{timestamp_str}</td>
<td style="padding: 0.65rem 1rem; font-weight: 600;">{product_name}</td>
<td style="padding: 0.65rem 1rem; color: #94a3b8;">{username}</td>
<td style="padding: 0.65rem 1rem; font-family: 'Inter', monospace;">{old_p}</td>
<td style="padding: 0.65rem 1rem; font-family: 'Inter', monospace;">{new_p}</td>
<td style="padding: 0.65rem 1rem;">{change_str}</td>
</tr>"""

            st.markdown(f"""
<div style="background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); border-radius: 12px; overflow: hidden;">
<table style="width: 100%; border-collapse: collapse;">
<thead>
<tr style="background: rgba(255,255,255,0.05);">
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">Time</th>
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">Product</th>
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">Changed By</th>
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">Old Price</th>
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">New Price</th>
<th style="padding: 0.75rem 1rem; text-align: left; font-size: 0.7rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700;">Change</th>
</tr>
</thead>
<tbody>
{rows_html}
</tbody>
</table>
</div>
""", unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="text-align: center; padding: 3rem; color: #64748b;">
                <div style="font-size: 2.5rem; margin-bottom: 0.5rem;">📊</div>
                <div style="font-weight: 600;">No price changes yet</div>
                <div style="font-size: 0.85rem; margin-top: 0.25rem;">
                    Price changes will appear here as products are updated.
                </div>
            </div>
            """, unsafe_allow_html=True)

with right_col:
    st.markdown('<div class="section-header">⚡ Quick Actions</div>', unsafe_allow_html=True)

    if st.button("📦  Add New Product", use_container_width=True):
        st.switch_page("pages/2_admin_products.py")

    if st.button("🔍  Price Lookup", use_container_width=True):
        st.switch_page("pages/1_lookup.py")

    if st.button("🗂️  Manage Categories", use_container_width=True):
        st.switch_page("pages/3_admin_categories.py")

    if st.button("👥  Manage Users", use_container_width=True):
        st.switch_page("pages/4_admin_users.py")

    if st.button("📋  View Audit Log", use_container_width=True):
        st.switch_page("pages/5_admin_audit_log.py")
