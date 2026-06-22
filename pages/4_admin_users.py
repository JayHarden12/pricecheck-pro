import streamlit as st
import pandas as pd
from components.auth_guard import require_auth
from components.sidebar import render_sidebar, inject_global_css
from services.auth_service import (
    get_users, create_user, update_user, get_current_user
)
from models.schemas import Role

def main():
    require_auth(allowed_roles=["admin"])
    inject_global_css()
    render_sidebar()

    st.markdown('<h1 class="stHeader">👥 User Management</h1>', unsafe_allow_html=True)
    st.markdown("Manage system access and roles.")

    # Top actions
    col1, col2 = st.columns([8, 2])
    with col2:
        if st.button("➕ New User", use_container_width=True, type="primary"):
            user_create_dialog()

    # Load and display users
    try:
        users, total_count = get_users(page=1, per_page=100) # Simple non-paginated view for now
    except Exception as e:
        st.error(f"Error loading users: {str(e)}")
        st.stop()

    if not users:
        st.info("No users found.")
        return

    # Prepare data for table
    data = []
    for u in users:
        status = "🟢 Active" if u.is_active else "🔴 Disabled"
        if u.locked_until:
            status = "🟡 Locked"
            
        role_display = "🛡️ Admin" if u.role == Role.ADMIN else ("👤 Store Staff" if u.role == Role.STORE_STAFF else "🛒 Cashier")
        data.append({
            "ID": u.user_id,
            "Username": u.username,
            "Role": role_display,
            "Status": status,
            "Created": u.created_at.strftime("%Y-%m-%d %H:%M") if u.created_at else "-",
            "Actions": u.user_id
        })
    df = pd.DataFrame(data)

    # Render table header
    st.markdown('<div class="table-container">', unsafe_allow_html=True)
    cols = st.columns([1, 2, 2, 2, 2, 2])
    with cols[0]: st.markdown("**ID**")
    with cols[1]: st.markdown("**Username**")
    with cols[2]: st.markdown("**Role**")
    with cols[3]: st.markdown("**Status**")
    with cols[4]: st.markdown("**Created**")
    with cols[5]: st.markdown("**Actions**")
    st.markdown('<hr style="margin: 0.5rem 0;">', unsafe_allow_html=True)

    # Render rows
    for _, row in df.iterrows():
        cols = st.columns([1, 2, 2, 2, 2, 2])
        with cols[0]: st.write(row['ID'])
        with cols[1]: st.write(row['Username'])
        with cols[2]: st.write(row['Role'])
        with cols[3]: st.write(row['Status'])
        with cols[4]: st.write(row['Created'])
        with cols[5]:
            if st.button("✏️ Edit", key=f"edit_{row['ID']}", help="Edit user"):
                user_edit_dialog(row['ID'])
    st.markdown('</div>', unsafe_allow_html=True)

@st.dialog("New User", width="large")
def user_create_dialog():
    st.markdown("Create a new user account.")
    
    with st.form("create_user_form"):
        username = st.text_input("Username *", max_chars=50)
        col1, col2 = st.columns(2)
        with col1:
            password = st.text_input("Password *", type="password")
        with col2:
            confirm_password = st.text_input("Confirm Password *", type="password")
            
        role = st.selectbox("Role *", options=[Role.STORE_STAFF.value, Role.CASHIER.value, Role.ADMIN.value])
        
        submitted = st.form_submit_button("Create User", type="primary", use_container_width=True)
        
        if submitted:
            if not username.strip() or not password:
                st.error("Username and password are required.")
                return
            if password != confirm_password:
                st.error("Passwords do not match.")
                return
                
            try:
                current_user = get_current_user()
                create_user(
                    username=username.strip(),
                    password=password,
                    role=role,
                    actor_user_id=current_user.user_id if current_user else None
                )
                st.success(f"User '{username}' created successfully!")
                st.rerun()
            except Exception as e:
                if "UNIQUE constraint failed" in str(e):
                    st.error("Username already exists.")
                else:
                    st.error(f"Error creating user: {str(e)}")

@st.dialog("Edit User", width="large")
def user_edit_dialog(user_id: int):
    # Fetch user data to pre-fill
    try:
        users, _ = get_users(page=1, per_page=100)
        user = next((u for u in users if u.user_id == user_id), None)
        if not user:
            st.error("User not found.")
            st.stop()
    except Exception as e:
        st.error(f"Error fetching user: {str(e)}")
        st.stop()

    st.markdown(f"Update details for **{user.username}**.")
    
    current_user = get_current_user()
    is_self = current_user and current_user.user_id == user_id
    
    if is_self:
        st.info("You are editing your own account. You cannot change your role or deactivate your account.")

    with st.form(f"edit_user_form_{user_id}"):
        st.text_input("Username", value=user.username, disabled=True)
        
        options = [Role.STORE_STAFF.value, Role.CASHIER.value, Role.ADMIN.value]
        role = st.selectbox(
            "Role *", 
            options=options,
            index=options.index(user.role.value if hasattr(user.role, 'value') else user.role) if (user.role.value if hasattr(user.role, 'value') else user.role) in options else 0,
            disabled=is_self
        )
        
        is_active = st.checkbox(
            "Account Active", 
            value=user.is_active,
            disabled=is_self
        )
        
        st.markdown("---")
        st.markdown("Leave password fields blank to keep current password.")
        col1, col2 = st.columns(2)
        with col1:
            new_password = st.text_input("New Password", type="password")
        with col2:
            confirm_password = st.text_input("Confirm New Password", type="password")
        
        submitted = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
        
        if submitted:
            if new_password and new_password != confirm_password:
                st.error("Passwords do not match.")
                return
                
            try:
                update_data = {
                    "role": role if not is_self else user.role,
                    "is_active": is_active if not is_self else user.is_active
                }
                
                if new_password:
                    update_data["password"] = new_password
                    
                # If account is being activated, clear any locks
                if is_active and not user.is_active:
                    update_data["failed_login_attempts"] = 0
                    update_data["locked_until"] = None
                    
                update_user(user_id, update_data, current_user.user_id if current_user else None)
                st.success("User updated successfully!")
                st.rerun()
            except Exception as e:
                st.error(f"Error updating user: {str(e)}")

if __name__ == "__main__":
    main()
