"""
Authentication guard component.

Checks whether the current user is authenticated and has the required role.
Redirects to the login page if not authenticated.
"""

import streamlit as st
from services.auth_service import get_current_user


def require_auth(allowed_roles=None):
    """Check authentication and role. Redirects to login if not authenticated.

    Args:
        allowed_roles: Optional list of role strings (e.g. ["admin"]).
                       If None, any authenticated user is allowed.

    Returns:
        The current User schema object.
    """
    user = get_current_user()
    if user is None:
        st.switch_page("pages/0_login.py")
        st.stop()
    if allowed_roles:
        role_val = user.role.value if hasattr(user.role, 'value') else user.role
        if role_val not in allowed_roles:
            st.error("⛔ Access denied. You don't have permission to view this page.")
            st.stop()
    return user
