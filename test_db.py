from database import get_db_connection, init_db

# Initialize DB (just in case)
init_db()

# Connect to DB
conn = get_db_connection()
cursor = conn.cursor()

# Insert a test user
try:
    cursor.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        ("test_user", "password123", "applicant")
    )
    conn.commit()
    print("Test user inserted successfully!")
except Exception as e:
    print("Error inserting test user:", e)

# Query the users table
cursor.execute("SELECT * FROM users")
rows = cursor.fetchall()
for row in rows:
    print(dict(row))

conn.close()
