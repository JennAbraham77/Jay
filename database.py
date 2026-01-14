import sqlite3
import os

DB_NAME = "instance/dets.db"
os.makedirs(os.path.dirname(DB_NAME), exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT CHECK(role IN ('company', 'applicant')) NOT NULL,
            extra1 TEXT,
            extra2 TEXT,
            description TEXT,
            skills TEXT
        )
    ''')
    # --- Add linkedinLk column if it doesn't exist ---
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    if "linkedinLk" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN linkedinLk TEXT")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            fields TEXT NOT NULL,
            requirements TEXT,
            deadline DATE,
            FOREIGN KEY(company_id) REFERENCES users(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            resume_text TEXT,
            score REAL,
            missing_skills TEXT,
            status TEXT DEFAULT 'Applied',
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(job_id) REFERENCES jobs(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS upskill_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            job_title TEXT NOT NULL,
            skills_required TEXT,
            courses_recommended TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
