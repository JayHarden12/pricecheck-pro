"""
Sidebar component and global CSS injection for the PriceCheck Pro application.

Provides:
- inject_global_css(): Premium dark-theme CSS applied on every page.
- render_sidebar(): Styled sidebar with navigation, user info, and logout.
"""

import streamlit as st
from services.auth_service import get_current_user, logout_user


def inject_global_css():
    """Inject premium dark-theme CSS with glassmorphism, Inter font, and animations."""
    st.markdown("""
    <style>
        /* ===== Google Fonts ===== */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

        /* ===== Root Variables ===== */
        :root {
            --bg-primary: #0a0a0f;
            --bg-secondary: #111118;
            --bg-card: rgba(255, 255, 255, 0.03);
            --bg-card-hover: rgba(255, 255, 255, 0.06);
            --border-subtle: rgba(255, 255, 255, 0.06);
            --border-hover: rgba(255, 255, 255, 0.12);
            --accent-blue: #2563EB;
            --accent-cyan: #06b6d4;
            --accent-blue-glow: rgba(37, 99, 235, 0.3);
            --accent-cyan-glow: rgba(6, 182, 212, 0.2);
            --success: #10b981;
            --success-glow: rgba(16, 185, 129, 0.25);
            --warning: #f59e0b;
            --warning-glow: rgba(245, 158, 11, 0.25);
            --error: #ef4444;
            --error-glow: rgba(239, 68, 68, 0.25);
            --text-primary: #e2e8f0;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --radius-sm: 8px;
            --radius-md: 12px;
            --radius-lg: 16px;
            --transition-fast: 0.2s cubic-bezier(0.4, 0, 0.2, 1);
            --transition-smooth: 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }

        /* ===== Global Reset ===== */
        html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
            background: linear-gradient(135deg, #0a0a0f 0%, #0d0d1a 50%, #0a0a0f 100%) !important;
            color: var(--text-primary) !important;
        }

        /* ===== Hide Streamlit Defaults ===== */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        [data-testid="stSidebarNav"] {
            display: none !important;
        }

        /* ===== Sidebar Styling ===== */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #08080d 0%, #0c0c14 100%) !important;
            border-right: 1px solid var(--border-subtle) !important;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
            color: var(--text-primary) !important;
        }

        [data-testid="stSidebar"] .stButton > button {
            width: 100% !important;
            border-radius: var(--radius-sm) !important;
            transition: all var(--transition-smooth) !important;
        }

        /* ===== Metric Cards (Glassmorphism) ===== */
        [data-testid="stMetric"] {
            background: var(--bg-card) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-md) !important;
            padding: 20px 24px !important;
            backdrop-filter: blur(12px) !important;
            -webkit-backdrop-filter: blur(12px) !important;
            transition: all var(--transition-smooth) !important;
            box-shadow: 0 4px 24px rgba(0, 0, 0, 0.2) !important;
        }

        [data-testid="stMetric"]:hover {
            background: var(--bg-card-hover) !important;
            border-color: var(--border-hover) !important;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3), 0 0 20px var(--accent-blue-glow) !important;
            transform: translateY(-2px) !important;
        }

        [data-testid="stMetric"] label {
            color: var(--text-secondary) !important;
            font-weight: 500 !important;
            font-size: 0.85rem !important;
            letter-spacing: 0.03em !important;
            text-transform: uppercase !important;
        }

        [data-testid="stMetric"] [data-testid="stMetricValue"] {
            color: var(--text-primary) !important;
            font-weight: 700 !important;
            font-size: 2rem !important;
        }

        [data-testid="stMetric"] [data-testid="stMetricDelta"] {
            font-weight: 600 !important;
        }

        /* ===== Buttons ===== */
        .stButton > button {
            background: linear-gradient(135deg, var(--accent-blue) 0%, #1d4ed8 100%) !important;
            color: white !important;
            border: none !important;
            border-radius: var(--radius-sm) !important;
            padding: 0.55rem 1.5rem !important;
            font-family: 'Inter', sans-serif !important;
            font-weight: 600 !important;
            font-size: 0.9rem !important;
            letter-spacing: 0.02em !important;
            transition: all var(--transition-smooth) !important;
            box-shadow: 0 2px 8px rgba(37, 99, 235, 0.25) !important;
            cursor: pointer !important;
        }

        .stButton > button:hover {
            background: linear-gradient(135deg, #3b82f6 0%, var(--accent-blue) 100%) !important;
            box-shadow: 0 4px 16px rgba(37, 99, 235, 0.4) !important;
            transform: translateY(-1px) !important;
        }

        .stButton > button:active {
            transform: translateY(0) !important;
            box-shadow: 0 2px 8px rgba(37, 99, 235, 0.3) !important;
        }

        /* Secondary / outline buttons */
        .stButton > button[kind="secondary"] {
            background: transparent !important;
            border: 1px solid var(--border-subtle) !important;
            color: var(--text-primary) !important;
            box-shadow: none !important;
        }

        .stButton > button[kind="secondary"]:hover {
            border-color: var(--accent-blue) !important;
            background: rgba(37, 99, 235, 0.08) !important;
            box-shadow: 0 0 12px var(--accent-blue-glow) !important;
        }

        /* ===== Text Inputs ===== */
        .stTextInput > div > div > input,
        .stNumberInput > div > div > input,
        .stTextArea textarea {
            background: var(--bg-card) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-sm) !important;
            color: var(--text-primary) !important;
            font-family: 'Inter', sans-serif !important;
            padding: 0.6rem 0.9rem !important;
            transition: all var(--transition-smooth) !important;
        }

        .stTextInput > div > div > input:focus,
        .stNumberInput > div > div > input:focus,
        .stTextArea textarea:focus {
            border-color: var(--accent-blue) !important;
            box-shadow: 0 0 0 3px var(--accent-blue-glow), 0 0 16px var(--accent-blue-glow) !important;
            outline: none !important;
        }

        /* ===== Select Boxes ===== */
        .stSelectbox > div > div,
        .stMultiSelect > div > div {
            background: var(--bg-card) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-sm) !important;
            color: var(--text-primary) !important;
            transition: all var(--transition-smooth) !important;
        }

        .stSelectbox > div > div:hover,
        .stMultiSelect > div > div:hover {
            border-color: var(--border-hover) !important;
        }

        /* ===== Data Tables / Dataframes ===== */
        [data-testid="stDataFrame"],
        .stDataFrame {
            border-radius: var(--radius-md) !important;
            overflow: hidden !important;
        }

        [data-testid="stDataFrame"] table {
            background: var(--bg-card) !important;
        }

        [data-testid="stDataFrame"] th {
            background: rgba(255, 255, 255, 0.05) !important;
            color: var(--text-secondary) !important;
            font-weight: 600 !important;
            text-transform: uppercase !important;
            font-size: 0.75rem !important;
            letter-spacing: 0.05em !important;
            border-bottom: 1px solid var(--border-subtle) !important;
        }

        [data-testid="stDataFrame"] td {
            border-bottom: 1px solid rgba(255, 255, 255, 0.03) !important;
            color: var(--text-primary) !important;
        }

        [data-testid="stDataFrame"] tr:hover td {
            background: var(--bg-card-hover) !important;
        }

        /* ===== Tabs ===== */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0 !important;
            border-bottom: 1px solid var(--border-subtle) !important;
        }

        .stTabs [data-baseweb="tab"] {
            color: var(--text-secondary) !important;
            font-weight: 500 !important;
            padding: 0.75rem 1.5rem !important;
            transition: all var(--transition-fast) !important;
            border-bottom: 2px solid transparent !important;
        }

        .stTabs [aria-selected="true"] {
            color: var(--accent-blue) !important;
            border-bottom: 2px solid var(--accent-blue) !important;
        }

        /* ===== Expander ===== */
        [data-testid="stExpander"] {
            background: var(--bg-card) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-md) !important;
            transition: all var(--transition-smooth) !important;
        }

        [data-testid="stExpander"]:hover {
            border-color: var(--border-hover) !important;
        }

        /* ===== Alerts ===== */
        .stAlert {
            border-radius: var(--radius-sm) !important;
            backdrop-filter: blur(8px) !important;
        }

        /* ===== Dialogs / Modals ===== */
        [data-testid="stModal"] > div {
            background: var(--bg-secondary) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-lg) !important;
            box-shadow: 0 24px 80px rgba(0, 0, 0, 0.5) !important;
        }

        /* ===== Checkbox & Toggle ===== */
        .stCheckbox label {
            color: var(--text-primary) !important;
            font-weight: 500 !important;
        }

        /* ===== Custom Price Display ===== */
        .price-display {
            font-family: 'Inter', sans-serif;
            font-size: 4rem;
            font-weight: 900;
            color: var(--success);
            text-shadow: 0 0 40px var(--success-glow), 0 0 80px rgba(16, 185, 129, 0.1);
            letter-spacing: -0.02em;
            line-height: 1;
        }

        .price-card {
            background: var(--bg-card);
            border: 1px solid rgba(16, 185, 129, 0.15);
            border-radius: var(--radius-lg);
            padding: 2.5rem;
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            box-shadow: 0 8px 40px rgba(0, 0, 0, 0.3), 0 0 30px var(--success-glow);
            transition: all var(--transition-smooth);
        }

        .price-card:hover {
            border-color: rgba(16, 185, 129, 0.3);
            box-shadow: 0 12px 48px rgba(0, 0, 0, 0.35), 0 0 50px var(--success-glow);
            transform: translateY(-2px);
        }

        .price-card .product-name {
            font-size: 1.5rem;
            font-weight: 700;
            color: var(--text-primary);
            margin-bottom: 0.5rem;
        }

        .price-card .product-meta {
            font-size: 0.95rem;
            color: var(--text-secondary);
            margin-bottom: 1.5rem;
        }

        .price-card .product-meta span {
            margin-right: 1.5rem;
        }

        /* ===== Warning / Info / Error Cards ===== */
        .status-card {
            border-radius: var(--radius-md);
            padding: 1.5rem 2rem;
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            transition: all var(--transition-smooth);
        }

        .status-card.warning {
            background: rgba(245, 158, 11, 0.08);
            border: 1px solid rgba(245, 158, 11, 0.2);
            box-shadow: 0 4px 24px var(--warning-glow);
        }

        .status-card.info {
            background: rgba(6, 182, 212, 0.08);
            border: 1px solid rgba(6, 182, 212, 0.2);
            box-shadow: 0 4px 24px var(--accent-cyan-glow);
        }

        .status-card.error {
            background: rgba(239, 68, 68, 0.08);
            border: 1px solid rgba(239, 68, 68, 0.2);
            box-shadow: 0 4px 24px var(--error-glow);
        }

        .status-card .status-icon {
            font-size: 2rem;
            margin-bottom: 0.5rem;
        }

        .status-card .status-title {
            font-size: 1.1rem;
            font-weight: 700;
            color: var(--text-primary);
            margin-bottom: 0.3rem;
        }

        .status-card .status-message {
            font-size: 0.95rem;
            color: var(--text-secondary);
        }

        /* ===== Role Badges ===== */
        .role-badge {
            display: inline-block;
            padding: 0.2rem 0.75rem;
            border-radius: 20px;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .role-badge.admin {
            background: rgba(37, 99, 235, 0.15);
            color: #60a5fa;
            border: 1px solid rgba(37, 99, 235, 0.3);
        }

        .role-badge.store_staff {
            background: rgba(6, 182, 212, 0.15);
            color: #22d3ee;
            border: 1px solid rgba(6, 182, 212, 0.3);
        }

        .role-badge.cashier {
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }

        /* ===== Status Badges ===== */
        .status-badge {
            display: inline-block;
            padding: 0.2rem 0.75rem;
            border-radius: 20px;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .status-badge.active {
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }

        .status-badge.inactive {
            background: rgba(239, 68, 68, 0.15);
            color: #f87171;
            border: 1px solid rgba(239, 68, 68, 0.3);
        }

        /* ===== Price Change Indicators ===== */
        .price-increase {
            color: var(--success) !important;
            font-weight: 600;
        }

        .price-decrease {
            color: var(--error) !important;
            font-weight: 600;
        }

        /* ===== Login Page ===== */
        .login-container {
            max-width: 420px;
            margin: 4rem auto;
            padding: 2.5rem;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-lg);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            box-shadow: 0 24px 80px rgba(0, 0, 0, 0.4), 0 0 40px var(--accent-blue-glow);
        }

        .login-logo {
            text-align: center;
            margin-bottom: 2rem;
        }

        .login-logo .icon {
            font-size: 3rem;
            margin-bottom: 0.5rem;
        }

        .login-logo .title {
            font-size: 1.75rem;
            font-weight: 800;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-cyan));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        .login-logo .subtitle {
            font-size: 0.85rem;
            color: var(--text-muted);
            margin-top: 0.25rem;
        }

        /* ===== Dashboard Header ===== */
        .dashboard-header {
            margin-bottom: 2rem;
        }

        .dashboard-header .welcome {
            font-size: 0.95rem;
            color: var(--text-secondary);
            font-weight: 500;
        }

        .dashboard-header .title {
            font-size: 2rem;
            font-weight: 800;
            color: var(--text-primary);
            margin-top: 0.25rem;
        }

        /* ===== Quick Action Cards ===== */
        .quick-action {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 1.25rem 1.5rem;
            cursor: pointer;
            transition: all var(--transition-smooth);
            text-align: center;
        }

        .quick-action:hover {
            border-color: var(--accent-blue);
            background: rgba(37, 99, 235, 0.06);
            box-shadow: 0 0 20px var(--accent-blue-glow);
            transform: translateY(-2px);
        }

        .quick-action .action-icon {
            font-size: 1.75rem;
            margin-bottom: 0.5rem;
        }

        .quick-action .action-label {
            font-size: 0.9rem;
            font-weight: 600;
            color: var(--text-primary);
        }

        /* ===== Recent Lookups ===== */
        .recent-lookup {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-sm);
            padding: 0.75rem 1rem;
            margin-bottom: 0.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            transition: all var(--transition-fast);
        }

        .recent-lookup:hover {
            background: var(--bg-card-hover);
            border-color: var(--border-hover);
        }

        .recent-lookup .lookup-name {
            font-weight: 600;
            color: var(--text-primary);
            font-size: 0.9rem;
        }

        .recent-lookup .lookup-price {
            font-weight: 700;
            color: var(--success);
            font-size: 0.95rem;
        }

        .recent-lookup .lookup-time {
            font-size: 0.75rem;
            color: var(--text-muted);
        }

        /* ===== Section Headers ===== */
        .section-header {
            font-size: 1rem;
            font-weight: 700;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin: 2rem 0 1rem 0;
            padding-bottom: 0.5rem;
            border-bottom: 1px solid var(--border-subtle);
        }

        /* ===== Large Barcode Input ===== */
        .barcode-input .stTextInput > div > div > input {
            font-size: 1.3rem !important;
            padding: 0.9rem 1.2rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.08em !important;
        }

        /* ===== Divider ===== */
        hr {
            border: none !important;
            border-top: 1px solid var(--border-subtle) !important;
            margin: 1.5rem 0 !important;
        }

        /* ===== Scrollbar ===== */
        ::-webkit-scrollbar {
            width: 6px;
            height: 6px;
        }

        ::-webkit-scrollbar-track {
            background: transparent;
        }

        ::-webkit-scrollbar-thumb {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 3px;
        }

        ::-webkit-scrollbar-thumb:hover {
            background: rgba(255, 255, 255, 0.2);
        }

        /* ===== Page Link Styling in Sidebar ===== */
        [data-testid="stSidebar"] a {
            text-decoration: none !important;
        }

        [data-testid="stSidebar"] [data-testid="stPageLink"] {
            border-radius: var(--radius-sm) !important;
            transition: all var(--transition-fast) !important;
            margin-bottom: 2px !important;
        }

        [data-testid="stSidebar"] [data-testid="stPageLink"]:hover {
            background: rgba(255, 255, 255, 0.05) !important;
        }

        /* ===== Date Input ===== */
        .stDateInput > div > div > input {
            background: var(--bg-card) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-sm) !important;
            color: var(--text-primary) !important;
        }

        /* ===== Toast / Info boxes ===== */
        .stSuccess, .stInfo, .stWarning, .stError {
            border-radius: var(--radius-sm) !important;
        }

        /* ===== Pagination Controls ===== */
        .pagination-info {
            text-align: center;
            color: var(--text-muted);
            font-size: 0.85rem;
            font-weight: 500;
            padding: 0.5rem 0;
        }

        /* ===== Form Submit Button ===== */
        .stFormSubmitButton > button {
            width: 100% !important;
        }

        /* ===== Credential Hint ===== */
        .credential-hint {
            text-align: center;
            font-size: 0.8rem;
            color: var(--text-muted);
            margin-top: 1rem;
            padding: 0.5rem;
            background: rgba(255, 255, 255, 0.02);
            border-radius: var(--radius-sm);
            border: 1px dashed rgba(255, 255, 255, 0.06);
        }
    </style>
    """, unsafe_allow_html=True)


def render_sidebar():
    """Render the application sidebar with navigation, user info, and logout."""
    user = get_current_user()
    if user is None:
        return

    with st.sidebar:
        # App Logo and Title
        st.markdown("""
        <div style="text-align: center; padding: 1rem 0 1.5rem 0;">
            <div style="font-size: 2.5rem; margin-bottom: 0.25rem;">🏷️</div>
            <div style="font-size: 1.35rem; font-weight: 800;
                        background: linear-gradient(135deg, #2563EB, #06b6d4);
                        -webkit-background-clip: text;
                        -webkit-text-fill-color: transparent;
                        background-clip: text;">
                PriceCheck Pro
            </div>
            <div style="font-size: 0.7rem; color: #64748b; letter-spacing: 0.1em;
                        text-transform: uppercase; margin-top: 0.15rem;">
                Retail Dashboard
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

        # User Info
        role_val = user.role.value if hasattr(user.role, 'value') else user.role
        role_class = role_val
        st.markdown(f"""
        <div style="padding: 0.75rem; background: rgba(255,255,255,0.03);
                    border-radius: 10px; border: 1px solid rgba(255,255,255,0.06);
                    margin-bottom: 1rem;">
            <div style="font-size: 0.75rem; color: #64748b; text-transform: uppercase;
                        letter-spacing: 0.08em; font-weight: 600;">Signed in as</div>
            <div style="font-size: 1rem; font-weight: 700; color: #e2e8f0;
                        margin-top: 0.2rem;">
                {user.username}
            </div>
            <div style="margin-top: 0.4rem;">
                <span class="role-badge {role_class}">{role_val.replace('_', ' ')}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Navigation Header
        st.markdown("""
        <div style="font-size: 0.7rem; color: #64748b; text-transform: uppercase;
                    letter-spacing: 0.1em; font-weight: 700; margin-bottom: 0.5rem;
                    padding-left: 0.25rem;">
            Navigation
        </div>
        """, unsafe_allow_html=True)

        # Navigation Links — available to all roles
        st.page_link("pages/1_lookup.py", label="🔍  Price Lookup", use_container_width=True)

        # Admin-only links
        role_val = user.role.value if hasattr(user.role, "value") else user.role
        if role_val == "admin":
            st.page_link("app.py", label="📊  Dashboard", use_container_width=True)
            st.page_link("pages/2_admin_products.py", label="📦  Products", use_container_width=True)
            st.page_link("pages/3_admin_categories.py", label="🗂️  Categories", use_container_width=True)
            st.page_link("pages/4_admin_users.py", label="👥  Users", use_container_width=True)
            st.page_link("pages/5_admin_audit_log.py", label="📋  Audit Log", use_container_width=True)

        st.markdown("---")

        # Logout Button
        if st.button("🚪  Sign Out", use_container_width=True, type="secondary"):
            logout_user()
            st.switch_page("pages/0_login.py")
