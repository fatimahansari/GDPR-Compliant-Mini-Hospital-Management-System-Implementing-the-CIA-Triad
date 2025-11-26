import os

# SQLite database configuration
# The database file will be created in the project directory
DATABASE_CONFIG = {
    "db_path": os.path.join(os.path.dirname(__file__), "hospital.db")
}