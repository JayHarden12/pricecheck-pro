"""
Price Lookup page — the core feature for both staff and admin users.

Allows scanning/entering a barcode to look up a product's current price.
Maintains a recent lookups list in session state (max 10, FIFO).
"""

import streamlit as st

st.set_page_config(
    page_title="PriceCheck Pro — Price Lookup",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

from datetime import datetime, timezone

from components.sidebar import inject_global_css, render_sidebar
from components.auth_guard import require_auth
from components.price_result_card import render_price_card
from services.product_service import get_price_by_barcode, NotFoundError, InactiveProductError

# ─── CSS & Auth ───
inject_global_css()
user = require_auth()
render_sidebar()

# ─── Initialise session state for recent lookups ───
if "recent_lookups" not in st.session_state:
    st.session_state.recent_lookups = []

# ─── Page Header ───
st.markdown("""
<div style="margin-bottom: 1.5rem;">
    <h1 style="font-size: 2rem; font-weight: 800; margin: 0;">
        🔍 Price Lookup
    </h1>
    <p style="color: #94a3b8; font-size: 0.95rem; margin-top: 0.25rem;">
        Scan or enter a barcode to check the current price
    </p>
</div>
""", unsafe_allow_html=True)

# ─── Barcode Input ───
input_col, button_col = st.columns([4, 1])

with input_col:
    st.markdown('<div class="barcode-input">', unsafe_allow_html=True)
    barcode = st.text_input(
        "Barcode",
        placeholder="Enter or scan barcode (e.g. 5901234123457)",
        key="barcode_input",
        label_visibility="collapsed",
    )
    st.markdown('</div>', unsafe_allow_html=True)

with button_col:
    search_clicked = st.button("🔎  Search", use_container_width=True, type="primary")

# ─── Handle Search ───
if search_clicked or (barcode and st.session_state.get("_last_barcode") != barcode):
    if barcode:
        st.session_state["_last_barcode"] = barcode

        try:
            product = get_price_by_barcode(barcode.strip())

            # Render found card
            render_price_card("found", product=product)

            # Add to recent lookups
            lookup_entry = {
                "product_name": product.product_name,
                "price": f"${product.current_price:,.2f}",
                "barcode": product.barcode,
                "unit": product.unit or "",
                "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
            }

            # FIFO — remove oldest if at max
            lookups = st.session_state.recent_lookups
            # Remove duplicate if same barcode already in list
            lookups = [l for l in lookups if l["barcode"] != product.barcode]
            lookups.insert(0, lookup_entry)
            st.session_state.recent_lookups = lookups[:10]

        except NotFoundError:
            render_price_card("not_found")

        except InactiveProductError as e:
            class _InactiveProduct:
                def __init__(self, barcode, name=""):
                    self.product_name = name or "This product"
                    self.barcode = barcode
            _product = _InactiveProduct(barcode.strip(), e.product_name)
            render_price_card("inactive", product=_product)

        except Exception as e:
            render_price_card("error", error_msg=str(e))

    else:
        st.info("📷 Enter a barcode above and click Search.")

# ─── Divider ───
if st.session_state.recent_lookups:
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-header">🕐 Recent Lookups</div>', unsafe_allow_html=True)

    for lookup in st.session_state.recent_lookups:
        unit_suffix = f" / {lookup['unit']}" if lookup['unit'] else ""
        st.markdown(f"""
        <div class="recent-lookup">
            <div>
                <div class="lookup-name">{lookup['product_name']}</div>
                <div class="lookup-time">{lookup['barcode']} · {lookup['timestamp']}</div>
            </div>
            <div class="lookup-price">{lookup['price']}{unit_suffix}</div>
        </div>
        """, unsafe_allow_html=True)
