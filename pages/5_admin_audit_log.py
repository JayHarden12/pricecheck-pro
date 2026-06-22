import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from components.auth_guard import require_auth
from components.sidebar import render_sidebar, inject_global_css
from services.audit_service import get_audit_log
from services.product_service import get_products
from services.auth_service import get_users

def main():
    require_auth(allowed_roles=["admin"])
    inject_global_css()
    render_sidebar()

    st.markdown('<h1 class="stHeader">📋 Audit Log</h1>', unsafe_allow_html=True)
    st.markdown("Immutable record of all product price modifications.")

    # Filters row
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Get products for filter
        try:
            products, _ = get_products(per_page=1000)
            product_opts = {p.product_id: f"{p.barcode} - {p.product_name}" for p in products}
            selected_product_id = st.selectbox(
                "Filter by Product", 
                options=[None] + list(product_opts.keys()),
                format_func=lambda x: "All Products" if x is None else product_opts[x]
            )
        except Exception:
            selected_product_id = None
            st.error("Could not load products for filtering.")

    with col2:
        # Get users for filter
        try:
            users, _ = get_users(per_page=100)
            user_opts = {u.user_id: u.username for u in users}
            selected_user_id = st.selectbox(
                "Filter by User", 
                options=[None] + list(user_opts.keys()),
                format_func=lambda x: "All Users" if x is None else user_opts[x]
            )
        except Exception:
            selected_user_id = None
            st.error("Could not load users for filtering.")

    with col3:
        # Date range filter
        today = datetime.now().date()
        date_range = st.date_input(
            "Filter by Date Range",
            value=(today - timedelta(days=30), today),
            max_value=today
        )
        
        start_date = None
        end_date = None
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date = datetime.combine(date_range[0], datetime.min.time())
            # Set end_date to end of day
            end_date = datetime.combine(date_range[1], datetime.max.time())

    # Pagination controls
    st.markdown("<br>", unsafe_allow_html=True)
    p_col1, p_col2, p_col3 = st.columns([1, 8, 1])
    
    if 'audit_page' not in st.session_state:
        st.session_state.audit_page = 1
        
    per_page = 25

    # Load data
    try:
        logs, total_count = get_audit_log(
            product_id=selected_product_id,
            user_id=selected_user_id,
            start_date=start_date,
            end_date=end_date,
            page=st.session_state.audit_page,
            per_page=per_page
        )
    except Exception as e:
        st.error(f"Error loading audit log: {str(e)}")
        st.stop()

    total_pages = max(1, (total_count + per_page - 1) // per_page)
    
    with p_col1:
        if st.button("⬅️ Previous", disabled=st.session_state.audit_page <= 1, use_container_width=True):
            st.session_state.audit_page -= 1
            st.rerun()
            
    with p_col2:
        st.markdown(f"<div style='text-align: center; margin-top: 10px;'>Page {st.session_state.audit_page} of {total_pages} (Total Records: {total_count})</div>", unsafe_allow_html=True)
        
    with p_col3:
        if st.button("Next ➡️", disabled=st.session_state.audit_page >= total_pages, use_container_width=True):
            st.session_state.audit_page += 1
            st.rerun()

    if not logs:
        st.info("No audit logs found matching the selected filters.")
        return

    # Render data
    data = []
    for log in logs:
        change_amt = log.new_price - log.old_price
        if change_amt > 0:
            change_str = f"🟢 +${change_amt:.2f}"
        elif change_amt < 0:
            change_str = f"🔴 -${abs(change_amt):.2f}"
        else:
            change_str = "⚪ $0.00"
            
        data.append({
            "Timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S") if log.timestamp else "-",
            "Product": log.product_name or f"ID: {log.product_id}",
            "Changed By": log.username or f"ID: {log.user_id}",
            "Old Price": f"${log.old_price:.2f}",
            "New Price": f"${log.new_price:.2f}",
            "Change": change_str
        })
        
    df = pd.DataFrame(data)
    
    st.markdown('<div class="table-container">', unsafe_allow_html=True)
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Old Price": st.column_config.TextColumn(width="small"),
            "New Price": st.column_config.TextColumn(width="small"),
            "Change": st.column_config.TextColumn(width="small")
        }
    )
    st.markdown('</div>', unsafe_allow_html=True)

if __name__ == "__main__":
    main()
