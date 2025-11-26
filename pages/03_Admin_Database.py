import streamlit as st
import sqlite3
import pandas as pd
from config import DATABASE_CONFIG
from database import log_action, get_table_data, get_table_columns, insert_record, update_record, delete_record, authenticate_user, hash_password

# Authenticating user - must be admin
if not st.session_state.authenticated or st.session_state.userrole != "admin":
    st.error("Access Denied: Admins only.")
    st.stop()

# Second authentication layer for database access
if "db_authenticated" not in st.session_state:
    st.session_state.db_authenticated = False

if not st.session_state.db_authenticated:
    st.title("🔐 Database Access Authentication")
    st.warning("⚠️ Additional authentication required to access database management.")
    st.markdown("---")
    
    db_username = st.text_input("Username", key="db_username")
    db_password = st.text_input("Password", type="password", key="db_password")
    
    if st.button("Authenticate Database Access"):
        if db_username and db_password:
            user_id, role = authenticate_user(db_username, db_password)
            if user_id and role == "admin":
                st.session_state.db_authenticated = True
                log_action(st.session_state.userid, st.session_state.userrole, 'Database Access Authenticated', f'Admin {st.session_state.username} authenticated for database access.')
                st.success("✅ Database access granted!")
                st.rerun()
            else:
                st.error("❌ Invalid credentials. Only admin accounts can access database management.")
        else:
            st.error("Please enter both username and password")
    
    st.stop()

# Logging page viewed
if st.session_state.userid:
    log_action(st.session_state.userid, st.session_state.userrole, 'Viewed Database Viewer')

st.title("🗄️ Database Management System")
st.success(f"🔓 Database Access: Authenticated as {st.session_state.username}")

if st.button("🔒 Lock Database Access"):
    st.session_state.db_authenticated = False
    log_action(st.session_state.userid, st.session_state.userrole, 'Database Access Locked', f'Admin {st.session_state.username} locked database access.')
    st.rerun()

st.markdown("---")

# Connect to database
conn = sqlite3.connect(DATABASE_CONFIG["db_path"])
conn.row_factory = sqlite3.Row

# Get all table names
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
tables = [table[0] for table in cursor.fetchall()]
conn.close()

if not tables:
    st.warning("No tables found in the database.")
else:
    # Create tabs for each table
    tabs = st.tabs(tables)
    
    # Track which tab is selected
    if "last_table_viewed" not in st.session_state:
        st.session_state.last_table_viewed = None
    
    for i, table_name in enumerate(tables):
        with tabs[i]:
            # Log when switching to a different table
            if st.session_state.last_table_viewed != table_name:
                log_action(st.session_state.userid, st.session_state.userrole, f'Switched to {table_name} Table', f'Viewing {table_name} table in database viewer')
                st.session_state.last_table_viewed = table_name
            st.subheader(f"📊 {table_name.upper()} Table Management")
            
            # Get table data
            success, data = get_table_data(table_name)
            
            if not success:
                st.error(f"Error loading data: {data}")
                continue
            
            # Get column info
            column_names, column_types = get_table_columns(table_name)
            
            # Display statistics
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Rows", len(data) if isinstance(data, pd.DataFrame) else 0)
            with col2:
                st.metric("Total Columns", len(column_names))
            with col3:
                st.metric("Table Name", table_name)
            
            st.markdown("---")
            
            # Operations section - Logs table is view-only
            if table_name == "logs":
                operation = "View Data"
                st.info("ℹ️ Logs table is read-only. You can only view the data.")
            else:
                operation = st.radio(
                    "Select Operation",
                    ["View Data", "Add Record", "Edit Record", "Delete Record"],
                    horizontal=True,
                    key=f"op_{table_name}"
                )
            
            if operation == "View Data":
                # Log viewing data (only once per session state change)
                view_key = f"viewed_{table_name}"
                if view_key not in st.session_state or st.session_state[view_key] != True:
                    log_action(st.session_state.userid, st.session_state.userrole, f'Viewed {table_name} Table', f'Viewing all records from {table_name} table')
                    st.session_state[view_key] = True
                
                if isinstance(data, pd.DataFrame) and not data.empty:
                    st.dataframe(
                        data,
                        use_container_width=True,
                        hide_index=True,
                        height=400
                    )
                    
                    # Download button
                    csv = data.to_csv(index=False)
                    if st.download_button(
                        label=f"📥 Download {table_name} as CSV",
                        data=csv,
                        file_name=f"{table_name}.csv",
                        mime="text/csv",
                        key=f"download_{table_name}"
                    ):
                        log_action(st.session_state.userid, st.session_state.userrole, f'Downloaded {table_name} Table', f'Downloaded {len(data)} records as CSV')
                else:
                    st.info("This table is empty.")
            
            elif operation == "Add Record":
                # Log switching to add operation
                log_action(st.session_state.userid, st.session_state.userrole, f'Opened Add Record Form', f'Table: {table_name}')
                
                st.subheader("➕ Add New Record")
                with st.form(f"add_form_{table_name}"):
                    form_data = {}
                    
                    # Get ID column to exclude from form
                    id_column = None
                    for col in ['id', f'{table_name}_id', 'user_id', 'patient_id', 'log_id']:
                        if col in column_names:
                            id_column = col
                            break
                    
                    # Create input fields for each column
                    for col_name, col_type in zip(column_names, column_types):
                        if col_name == id_column:
                            continue  # Skip ID columns (auto-increment)
                        
                        # Handle password fields specially
                        if 'password' in col_name.lower():
                            form_data[col_name] = st.text_input(
                                col_name,
                                value="",
                                type="password",
                                help="Enter password in plain text. It will be automatically hashed.",
                                key=f"add_{table_name}_{col_name}"
                            )
                        # Handle different column types
                        elif 'timestamp' in col_type.lower() or 'date' in col_type.lower():
                            form_data[col_name] = st.text_input(
                                col_name,
                                value="",
                                help=f"Type: {col_type}. Use format: YYYY-MM-DD HH:MM:SS or leave empty for current timestamp",
                                key=f"add_{table_name}_{col_name}"
                            )
                        elif 'int' in col_type.lower():
                            form_data[col_name] = st.number_input(
                                col_name,
                                value=0,
                                step=1,
                                key=f"add_{table_name}_{col_name}"
                            )
                        elif 'real' in col_type.lower() or 'float' in col_type.lower():
                            form_data[col_name] = st.number_input(
                                col_name,
                                value=0.0,
                                step=0.1,
                                key=f"add_{table_name}_{col_name}"
                            )
                        else:
                            form_data[col_name] = st.text_input(
                                col_name,
                                value="",
                                help=f"Type: {col_type}",
                                key=f"add_{table_name}_{col_name}"
                            )
                    
                    submitted = st.form_submit_button("➕ Add Record", use_container_width=True)
                    
                    if submitted:
                        # Store original form data for logging (before hashing)
                        original_form_data = form_data.copy()
                        
                        # Hash passwords before saving
                        password_changed = False
                        for col_name in form_data.keys():
                            if 'password' in col_name.lower() and form_data[col_name]:
                                password_changed = True
                                form_data[col_name] = hash_password(form_data[col_name])
                        
                        # Remove empty strings for optional fields
                        form_data = {k: v for k, v in form_data.items() if v != "" or k in [col for col in column_names if 'NOT NULL' in str(col)]}
                        
                        success, result = insert_record(table_name, form_data)
                        if success:
                            # Create detailed log message
                            log_details = f"Record ID: {result}. "
                            if password_changed:
                                log_details += "Password was set. "
                            # Log all fields (safely - don't log password values)
                            safe_data = {k: ("[PASSWORD SET]" if 'password' in k.lower() else v) for k, v in original_form_data.items() if v != ""}
                            log_details += f"Fields: {', '.join([f'{k}={v}' for k, v in safe_data.items()])}"
                            
                            log_action(st.session_state.userid, st.session_state.userrole, f'Added Record to {table_name}', log_details)
                            st.success(f"✅ Record added successfully! ID: {result}")
                            st.rerun()
                        else:
                            st.error(f"❌ Error: {result}")
            
            elif operation == "Edit Record":
                st.subheader("✏️ Edit Record")
                
                if isinstance(data, pd.DataFrame) and not data.empty:
                    # Get ID column
                    id_column = None
                    id_options = []
                    for col in ['id', f'{table_name}_id', 'user_id', 'patient_id', 'log_id']:
                        if col in column_names:
                            id_column = col
                            id_options = data[col].tolist()
                            break
                    
                    if id_column:
                        selected_id = st.selectbox(
                            f"Select {id_column} to edit",
                            id_options,
                            key=f"edit_select_{table_name}"
                        )
                        
                        if selected_id:
                            # Log selecting record to edit (only once when changed)
                            if f"last_edit_{table_name}" not in st.session_state or st.session_state[f"last_edit_{table_name}"] != selected_id:
                                log_action(st.session_state.userid, st.session_state.userrole, f'Selected Record to Edit', f'Table: {table_name}, {id_column}: {selected_id}')
                                st.session_state[f"last_edit_{table_name}"] = selected_id
                            
                            # Get the record to edit
                            record = data[data[id_column] == selected_id].iloc[0]
                            
                            with st.form(f"edit_form_{table_name}"):
                                form_data = {}
                                password_fields = []
                                
                                # Create input fields pre-filled with current values
                                for col_name, col_type in zip(column_names, column_types):
                                    if col_name == id_column:
                                        continue  # Don't allow editing ID
                                    
                                    # Handle password fields specially
                                    if 'password' in col_name.lower():
                                        st.info("💡 **Password Field**: Enter new password in plain text (leave empty to keep current password). It will be automatically hashed.")
                                        password_input = st.text_input(
                                            col_name,
                                            value="",
                                            type="password",
                                            help="Leave empty to keep current password, or enter new password in plain text",
                                            key=f"edit_{table_name}_{col_name}"
                                        )
                                        if password_input:  # Only include if new password is provided
                                            form_data[col_name] = password_input
                                            password_fields.append(col_name)
                                    else:
                                        current_value = record[col_name]
                                        
                                        if pd.isna(current_value):
                                            current_value = ""
                                        elif isinstance(current_value, (int, float)):
                                            current_value = float(current_value)
                                        else:
                                            current_value = str(current_value)
                                        
                                        if 'timestamp' in col_type.lower() or 'date' in col_type.lower():
                                            form_data[col_name] = st.text_input(
                                                col_name,
                                                value=current_value,
                                                help=f"Type: {col_type}",
                                                key=f"edit_{table_name}_{col_name}"
                                            )
                                        elif 'int' in col_type.lower():
                                            form_data[col_name] = st.number_input(
                                                col_name,
                                                value=int(current_value) if current_value else 0,
                                                step=1,
                                                key=f"edit_{table_name}_{col_name}"
                                            )
                                        elif 'real' in col_type.lower() or 'float' in col_type.lower():
                                            form_data[col_name] = st.number_input(
                                                col_name,
                                                value=float(current_value) if current_value else 0.0,
                                                step=0.1,
                                                key=f"edit_{table_name}_{col_name}"
                                            )
                                        else:
                                            form_data[col_name] = st.text_input(
                                                col_name,
                                                value=current_value,
                                                help=f"Type: {col_type}",
                                                key=f"edit_{table_name}_{col_name}"
                                            )
                                
                                submitted = st.form_submit_button("💾 Save Changes", use_container_width=True)
                                
                                if submitted:
                                    # Store original form data for logging (before hashing)
                                    original_form_data = form_data.copy()
                                    
                                    # Get original record for comparison
                                    original_record = record.to_dict()
                                    
                                    # Hash passwords before saving
                                    password_changed = False
                                    for pwd_field in password_fields:
                                        if form_data.get(pwd_field):
                                            password_changed = True
                                            form_data[pwd_field] = hash_password(form_data[pwd_field])
                                    
                                    success, result = update_record(table_name, selected_id, form_data, id_column)
                                    if success:
                                        # Create detailed log message
                                        log_details = f"{id_column}: {selected_id}. "
                                        
                                        # Check what fields changed
                                        changed_fields = []
                                        for col_name, new_value in form_data.items():
                                            original_value = original_record.get(col_name, '')
                                            if str(new_value) != str(original_value):
                                                if 'password' in col_name.lower():
                                                    changed_fields.append(f"{col_name}=[PASSWORD CHANGED]")
                                                    password_changed = True
                                                else:
                                                    changed_fields.append(f"{col_name}={new_value}")
                                        
                                        if password_changed:
                                            log_details += "⚠️ PASSWORD WAS CHANGED. "
                                        
                                        if changed_fields:
                                            log_details += f"Changed fields: {', '.join(changed_fields)}"
                                        else:
                                            log_details += "No fields changed."
                                        
                                        log_action(st.session_state.userid, st.session_state.userrole, f'Edited Record in {table_name}', log_details)
                                        st.success(f"✅ {result}")
                                        st.rerun()
                                    else:
                                        st.error(f"❌ Error: {result}")
                    else:
                        st.warning("Could not determine ID column for this table.")
                else:
                    st.info("No records available to edit.")
            
            elif operation == "Delete Record":
                # Log switching to delete operation
                log_action(st.session_state.userid, st.session_state.userrole, f'Opened Delete Record Form', f'Table: {table_name}')
                
                st.subheader("🗑️ Delete Record")
                st.warning("⚠️ This action cannot be undone!")
                
                if isinstance(data, pd.DataFrame) and not data.empty:
                    # Get ID column
                    id_column = None
                    id_options = []
                    for col in ['id', f'{table_name}_id', 'user_id', 'patient_id', 'log_id']:
                        if col in column_names:
                            id_column = col
                            id_options = data[col].tolist()
                            break
                    
                    if id_column:
                        selected_id = st.selectbox(
                            f"Select {id_column} to delete",
                            id_options,
                            key=f"delete_select_{table_name}"
                        )
                        
                        if selected_id:
                            # Show record details
                            record = data[data[id_column] == selected_id].iloc[0]
                            st.write("**Record to delete:**")
                            st.json(record.to_dict())
                            
                            confirm = st.checkbox(
                                "I confirm I want to delete this record",
                                key=f"delete_confirm_{table_name}_{selected_id}"
                            )
                            
                            if st.button("🗑️ Delete Record", type="primary", use_container_width=True):
                                if confirm:
                                    # Get record data before deletion for logging
                                    record_data = record.to_dict()
                                    
                                    success, result = delete_record(table_name, selected_id, id_column)
                                    if success:
                                        # Create detailed log message
                                        log_details = f"{id_column}: {selected_id}. "
                                        # Log record details (safely - don't log passwords)
                                        safe_record = {k: ("[PASSWORD]" if 'password' in k.lower() else v) for k, v in record_data.items()}
                                        log_details += f"Deleted record data: {safe_record}"
                                        
                                        log_action(st.session_state.userid, st.session_state.userrole, f'Deleted Record from {table_name}', log_details)
                                        st.success(f"✅ {result}")
                                        st.rerun()
                                    else:
                                        st.error(f"❌ Error: {result}")
                                else:
                                    st.error("Please confirm deletion by checking the checkbox.")
                    else:
                        st.warning("Could not determine ID column for this table.")
                else:
                    st.info("No records available to delete.")

st.markdown("---")
st.caption("💡 Tip: Use the operations above to manage your database. All actions are logged in the audit log.")
