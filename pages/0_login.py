"""
Login page for PriceCheck Pro.

Provides a centered, glassmorphism login card with username/password fields.
Handles authentication errors (invalid credentials, locked accounts) and
redirects to the appropriate page based on user role.
"""

import streamlit as st

st.set_page_config(
    page_title="PriceCheck Pro — Sign In",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

from components.sidebar import inject_global_css
from services.auth_service import (
    authenticate,
    login_user,
    get_current_user,
    InvalidCredentialsError,
    AccountLockedError,
)

# Inject global theme
inject_global_css()

# Hide sidebar on login page
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

# If already logged in, redirect
current_user = get_current_user()
if current_user is not None:
    role_val = current_user.role.value if hasattr(current_user.role, "value") else current_user.role
    if role_val == "admin":
        st.switch_page("app.py")
    else:
        st.switch_page("pages/1_lookup.py")
    st.stop()

# ─── Login Card ───
st.markdown("""
<div class="login-container">
    <div class="login-logo">
        <div class="icon" style="font-size: 3.5rem; filter: drop-shadow(0 0 20px rgba(37,99,235,0.4));">🏷️</div>
        <div class="title" style="font-size: 2.2rem; letter-spacing: -0.03em;">PriceCheck Pro</div>
        <div class="subtitle" style="font-size: 0.95rem; margin-top: 0.5rem; font-weight: 500;">Enterprise Retail Platform</div>
    </div>
</div>
""", unsafe_allow_html=True)

# Use columns to center the form
col_left, col_form, col_right = st.columns([1.5, 2, 1.5])

with col_form:
    with st.form("login_form", clear_on_submit=False):
        st.markdown("""
        <div style="font-size: 1.1rem; font-weight: 700; color: #e2e8f0;
                    margin-bottom: 1rem; text-align: center;">
            Sign in to your account
        </div>
        """, unsafe_allow_html=True)

        username = st.text_input(
            "Username",
            placeholder="Enter your username",
            key="login_username",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
            key="login_password",
        )

        submitted = st.form_submit_button(
            "🔐  Sign In",
            use_container_width=True,
            type="primary",
        )

    if submitted:
        if not username or not password:
            st.error("Please enter both username and password.")
        else:
            try:
                user = authenticate(username, password)
                login_user(user)
                st.success(f"Welcome back, **{user.username}**!")
                role_val = user.role.value if hasattr(user.role, "value") else user.role
                if role_val == "admin":
                    st.switch_page("app.py")
                else:
                    st.switch_page("pages/1_lookup.py")
            except InvalidCredentialsError:
                st.error("❌ Invalid username or password. Please try again.")
            except AccountLockedError:
                st.error(
                    "🔒 This account has been temporarily locked due to too many "
                    "failed login attempts. Please try again later or contact an administrator."
                )
            except Exception as e:
                st.error(f"⚠️ An unexpected error occurred: {str(e)}")

