import sqlite3
import logging
import hashlib
import pandas as pd
from config import DATABASE_CONFIG

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(stored_password, provided_password):
    return stored_password == hashlib.sha256(provided_password.encode()).hexdigest()

def get_db_conn():
    "returns a connection to the database"
    
    try:
        conn = sqlite3.connect(DATABASE_CONFIG["db_path"])
        conn.row_factory = sqlite3.Row  # Enable column access by name
        # Enable foreign key constraints (SQLite requires this for each connection)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    
    except Exception as e:
        logging.error(f"database connection error: {e}")
        return None
    
def authenticate_user(username, password):
    """function to authenticate user"""
    
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT user_id, password, role FROM users WHERE username = ?;", (username,))
            result = cursor.fetchone()
        
            if result:
                user_id, stored_password, role = result
                if verify_password(stored_password, password):
                    return user_id, role
            return None, None
    
        except Exception as e:
            logging.error(f"authentication error {e}")
            return None, None
        
        finally:
            conn.close()
            
    return None, None
    
def add_patient(name, contact, diagnosis):
    """adds new patient in the database"""
    
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("""
                    INSERT INTO patients (name, contact, diagnosis) VALUES (?, ?, ?);
                        """, (name, contact, diagnosis))
            patient_id = cursor.lastrowid
            
            if patient_id:
                conn.commit()
                cursor.close()
                conn.close()
                return True
            
            conn.commit()
            cursor.close()
            conn.close()
            return False
        
        except Exception as e:
            logging.error(f"Error adding patient: {e}")
            return None
        
        finally:
            conn.close()
    else:
        print("Failed to connect to the database to add patient.")
        return None

def anonymize_patient_data(patient_id):
    """applies masking logic to patient data and inserts into database"""
    
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("""
                    SELECT contact FROM patients WHERE patient_id = ?
                        """, (patient_id,))
            result = cursor.fetchone()
            
            if result:
                original_contact = result[0] if result else None
                
                anon_name = f"ANNON_{patient_id}"
                anon_contact = "XXX-XXX-XXXX" if original_contact else ''
                
                cursor.execute("""
                        UPDATE patients SET anonymized_name = ?, anonymized_contact = ? WHERE patient_id = ? AND anonymized_name IS NULL;
                            """, (anon_name, anon_contact, patient_id))
                
                rows_affected = cursor.rowcount
                conn.commit()
                cursor.close()
                if rows_affected > 0:
                    return True
                
                else:
                    return False 
            
            else:
                cursor.close()
                return False
        
        except Exception as e:
            logging.error(f"Error anonymizing patient data: {e}")
            cursor.close()
            return False
        
        finally:
            cursor.close()
            conn.close()
    
    else:
        logging.error("Failed to connect to the database to anonymize patient data.")
        return False
    
def log_action(user_id, roll, action, details=""):
    """logs the actions of all the employees in the logs table"""
    
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("""
                    INSERT INTO logs(user_id, role, action, details) VALUES (?, ?, ?, ?);
                        """, (user_id, roll, action, details))
            conn.commit()
            cursor.close()
        
        except Exception as e:
            logging.error(f"Error logging action: {e}")
            
        finally:
            cursor.close()
            conn.close()
    
    else:
        logging.error("Failed to connect to the database to log action.")

def get_raw_patient_data():
    """returns the raw patient data"""
    
    conn = get_db_conn()
    if conn:
        try:
            raw_data_df = pd.read_sql_query("SELECT * FROM patients;", conn)
            if not raw_data_df.empty:
                conn.close()
                return True, raw_data_df
            
            else:
                conn.close()
                return False, "No patient records found."
        
        except Exception as e:
            logging.error(f"Error fetching raw data: {e}")
        
        finally:
            conn.close()
    
    else:
        logging.error("Could not connect to database to fetch raw data.")
        
def get_logs():
    """return the logs of the database"""
    
    conn = get_db_conn()
    if conn:
        try:
            logs_df = pd.read_sql_query("SELECT log_id, role, action, timestamp, details FROM logs ORDER BY log_id DESC LIMIT 100;", conn)
            if not logs_df.empty:
                conn.close()
                return True, logs_df
            
            else:
                conn.close()
                return False, "No logs found."
        
        except Exception as e:
            logging.error(f"Error fetching logs: {e}")
        
        finally:
            conn.close()
    
    else:
        logging.error("Could not connect to database to fetch logs.")      

def get_anon_patient_data():
    """returns the anonymized patient data"""
    
    conn = get_db_conn()
    if conn:
        try:
            anon_data_df = pd.read_sql_query("SELECT anonymized_name, anonymized_contact, diagnosis FROM patients WHERE anonymized_name != '' AND anonymized_name IS NOT NULL;", conn)
            if not anon_data_df.empty:
                conn.close()
                return True, anon_data_df
            
            else:
                conn.close()
                return False, "No patient records found."
        
        except Exception as e:
            logging.error(f"Error fetching anonymized data: {e}")
            
        finally:
            conn.close()
            
    else:
        logging.error("Could not connect to database to fetch anonymized data.")

def init_db():
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            
            # Create users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password VARCHAR(64) NOT NULL, -- SHA-256 produces 64 hex characters
                    role VARCHAR(20) NOT NULL
                );
            """)
            
            # Create patients table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS patients (
                    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name VARCHAR(100) NOT NULL,
                    contact VARCHAR(100),
                    diagnosis TEXT,
                    anonymized_name VARCHAR(100),
                    anonymized_contact VARCHAR(100),
                    date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    role VARCHAR(20) NOT NULL,
                    action TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    details TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );
            """)
            
            # Check if users already exist before inserting
            cursor.execute("SELECT COUNT(*) FROM users;")
            user_count = cursor.fetchone()[0]
            
            if user_count == 0:
                # Insert sample users with hashed passwords using hashlib
                sample_users = [
                    ('admin', hash_password('admin123'), 'admin'),
                    ('Dr. Bob', hash_password('doc123'), 'doctor'),
                    ('Alice_recep', hash_password('rec123'), 'receptionist')
                ]
                
                for username, hashed_password, role in sample_users:
                    cursor.execute(
                        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                        (username, hashed_password, role)
                    )
                
                print("Sample users with hashed passwords inserted successfully.")
            else:
                print("Sample users already exist in the database.")
            
            conn.commit()
            cursor.close()
            print("Database initialized successfully!")
            
        except Exception as e:
            print(f"Error initializing database: {e}")
            
        finally:
            conn.close()
    else:
        print("Failed to connect to the database.")

# CRUD Functions for Database Management
def get_table_data(table_name):
    """Get all data from a table"""
    conn = get_db_conn()
    if conn:
        try:
            df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
            conn.close()
            return True, df
        except Exception as e:
            logging.error(f"Error fetching data from {table_name}: {e}")
            conn.close()
            return False, str(e)
    return False, "Failed to connect to database"

def get_table_columns(table_name):
    """Get column information for a table"""
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            conn.close()
            # Return column names and types
            # PRAGMA table_info returns: (cid, name, type, notnull, default_value, pk)
            col_names = [col[1] for col in columns]
            col_types = [col[2] for col in columns]
            return col_names, col_types
        except Exception as e:
            logging.error(f"Error getting columns for {table_name}: {e}")
            conn.close()
            return [], []
    return [], []

def insert_record(table_name, data_dict):
    """Insert a new record into a table"""
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            columns = ', '.join(data_dict.keys())
            placeholders = ', '.join(['?' for _ in data_dict])
            values = tuple(data_dict.values())
            
            query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
            cursor.execute(query, values)
            conn.commit()
            record_id = cursor.lastrowid
            cursor.close()
            conn.close()
            return True, record_id
        except Exception as e:
            logging.error(f"Error inserting record into {table_name}: {e}")
            conn.close()
            return False, str(e)
    return False, "Failed to connect to database"

def update_record(table_name, record_id, data_dict, id_column=None):
    """Update a record in a table"""
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            
            # Determine ID column name
            if not id_column:
                # Try common ID column names
                for col in ['id', f'{table_name}_id', 'user_id', 'patient_id', 'log_id']:
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = [row[1] for row in cursor.fetchall()]
                    if col in columns:
                        id_column = col
                        break
            
            if not id_column:
                return False, "Could not determine ID column"
            
            # Build update query
            set_clause = ', '.join([f"{key} = ?" for key in data_dict.keys()])
            values = tuple(data_dict.values()) + (record_id,)
            
            query = f"UPDATE {table_name} SET {set_clause} WHERE {id_column} = ?"
            cursor.execute(query, values)
            conn.commit()
            rows_affected = cursor.rowcount
            cursor.close()
            conn.close()
            
            if rows_affected > 0:
                return True, "Record updated successfully"
            else:
                return False, "No record found with that ID"
        except Exception as e:
            logging.error(f"Error updating record in {table_name}: {e}")
            conn.close()
            return False, str(e)
    return False, "Failed to connect to database"

def delete_record(table_name, record_id, id_column=None):
    """Delete a record from a table"""
    conn = get_db_conn()
    if conn:
        try:
            cursor = conn.cursor()
            
            # Determine ID column name
            if not id_column:
                for col in ['id', f'{table_name}_id', 'user_id', 'patient_id', 'log_id']:
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = [row[1] for row in cursor.fetchall()]
                    if col in columns:
                        id_column = col
                        break
            
            if not id_column:
                return False, "Could not determine ID column"
            
            query = f"DELETE FROM {table_name} WHERE {id_column} = ?"
            cursor.execute(query, (record_id,))
            conn.commit()
            rows_affected = cursor.rowcount
            cursor.close()
            conn.close()
            
            if rows_affected > 0:
                return True, "Record deleted successfully"
            else:
                return False, "No record found with that ID"
        except Exception as e:
            logging.error(f"Error deleting record from {table_name}: {e}")
            conn.close()
            return False, str(e)
    return False, "Failed to connect to database"

if __name__ == "__main__":
    init_db()