import streamlit as st
import pandas as pd
from components.auth_guard import require_auth
from components.sidebar import render_sidebar, inject_global_css
from services.category_service import (
    get_categories, create_category, update_category, delete_category,
    DuplicateNameError, CategoryInUseError
)
from models.schemas import Category

def main():
    require_auth(allowed_roles=["admin"])
    inject_global_css()
    render_sidebar()

    st.markdown('<h1 class="stHeader">🗂️ Category Management</h1>', unsafe_allow_html=True)
    st.markdown("Manage product categories used for classification.")

    # Top actions
    col1, col2 = st.columns([8, 2])
    with col2:
        if st.button("➕ New Category", use_container_width=True, type="primary"):
            category_create_dialog()

    # Load and display categories
    try:
        categories = get_categories()
    except Exception as e:
        st.error(f"Error loading categories: {str(e)}")
        st.stop()

    if not categories:
        st.info("No categories found. Create one to get started.")
        return

    # Prepare data for table
    data = []
    for c in categories:
        data.append({
            "ID": c.category_id,
            "Name": c.category_name,
            "Description": c.description or "-",
            "Actions": c.category_id  # Store ID for action buttons
        })
    df = pd.DataFrame(data)

    # Render table header
    st.markdown('<div class="table-container">', unsafe_allow_html=True)
    cols = st.columns([1, 3, 4, 2])
    with cols[0]: st.markdown("**ID**")
    with cols[1]: st.markdown("**Name**")
    with cols[2]: st.markdown("**Description**")
    with cols[3]: st.markdown("**Actions**")
    st.markdown('<hr style="margin: 0.5rem 0;">', unsafe_allow_html=True)

    # Render rows
    for _, row in df.iterrows():
        cols = st.columns([1, 3, 4, 2])
        with cols[0]: st.write(row['ID'])
        with cols[1]: st.write(row['Name'])
        with cols[2]: st.write(row['Description'])
        with cols[3]:
            # Action buttons
            bcol1, bcol2 = st.columns(2)
            with bcol1:
                if st.button("✏️", key=f"edit_{row['ID']}", help="Edit category"):
                    category_edit_dialog(row['ID'])
            with bcol2:
                if st.button("🗑️", key=f"del_{row['ID']}", help="Delete category", type="secondary"):
                    category_delete_dialog(row['ID'], row['Name'])
    st.markdown('</div>', unsafe_allow_html=True)

@st.dialog("New Category", width="large")
def category_create_dialog():
    st.markdown("Create a new product category.")
    
    with st.form("create_category_form"):
        name = st.text_input("Category Name *", max_chars=100)
        desc = st.text_area("Description", max_chars=255)
        
        submitted = st.form_submit_button("Save Category", type="primary", use_container_width=True)
        
        if submitted:
            if not name.strip():
                st.error("Category name is required.")
                return
            
            try:
                new_cat = Category(category_name=name.strip(), description=desc.strip() if desc.strip() else None)
                create_category(new_cat)
                st.success(f"Category '{name}' created successfully!")
                st.rerun()
            except DuplicateNameError:
                st.error("A category with this name already exists.")
            except Exception as e:
                st.error(f"Error saving category: {str(e)}")

@st.dialog("Edit Category", width="large")
def category_edit_dialog(category_id: int):
    # Fetch category data to pre-fill
    try:
        categories = get_categories()
        category = next((c for c in categories if c.category_id == category_id), None)
        if not category:
            st.error("Category not found.")
            st.stop()
    except Exception as e:
        st.error(f"Error fetching category: {str(e)}")
        st.stop()

    st.markdown(f"Update details for **{category.category_name}**.")
    
    with st.form(f"edit_category_form_{category_id}"):
        name = st.text_input("Category Name *", value=category.category_name, max_chars=100)
        desc = st.text_area("Description", value=category.description or "", max_chars=255)
        
        submitted = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
        
        if submitted:
            if not name.strip():
                st.error("Category name is required.")
                return
                
            try:
                update_data = {
                    "category_name": name.strip(),
                    "description": desc.strip() if desc.strip() else None
                }
                update_category(category_id, update_data)
                st.success("Category updated successfully!")
                st.rerun()
            except DuplicateNameError:
                st.error("Another category with this name already exists.")
            except Exception as e:
                st.error(f"Error updating category: {str(e)}")

@st.dialog("Delete Category")
def category_delete_dialog(category_id: int, category_name: str):
    st.warning(f"Are you sure you want to delete the category **'{category_name}'**?")
    st.markdown("This action cannot be undone.")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cancel", use_container_width=True):
            st.rerun()
    with col2:
        if st.button("Yes, Delete", type="primary", use_container_width=True):
            try:
                delete_category(category_id)
                st.success("Category deleted.")
                st.rerun()
            except CategoryInUseError:
                st.error(f"Cannot delete **{category_name}** because it has products assigned to it. Please reassign or remove those products first.")
            except Exception as e:
                st.error(f"Error deleting category: {str(e)}")

if __name__ == "__main__":
    main()
