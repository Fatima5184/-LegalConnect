import sqlite3

DATABASE = "legal_platform.db"

def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    connection = get_db_connection()

    # USERS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # LAWYERS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS lawyers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            specialization TEXT NOT NULL,
            experience INTEGER NOT NULL,
            location TEXT,
            bar_registration_no TEXT,
            consultation_fee REAL NOT NULL,
            qualification TEXT,
            bio TEXT,
            verification_document TEXT,
            verification_status TEXT DEFAULT 'pending',
            rating REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # LEGAL DOMAINS / CATEGORIES TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS legal_domains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)

    # Populate default legal domains if table is empty
    cursor = connection.execute("SELECT COUNT(*) FROM legal_domains")
    if cursor.fetchone()[0] == 0:
        default_domains = [
            ("Civil Law",),
            ("Criminal Law",),
            ("Family Law",),
            ("Corporate Law",),
            ("Property Law",),
            ("Labor & Employment Law",),
            ("Intellectual Property Law",),
            ("Tax Law",)
        ]
        connection.executemany("INSERT INTO legal_domains (name) VALUES (?)", default_domains)

    # APPOINTMENTS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            lawyer_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            consultation_type TEXT NOT NULL DEFAULT 'video',
            status TEXT NOT NULL DEFAULT 'pending',
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (lawyer_id) REFERENCES lawyers(id) ON DELETE CASCADE
        )
    """)

    # CONSULTATIONS TABLE (Case Summary after completion)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS consultations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER UNIQUE NOT NULL,
            summary TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
        )
    """)

    # REVIEWS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            lawyer_id INTEGER NOT NULL,
            appointment_id INTEGER,
            rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
            review TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (lawyer_id) REFERENCES lawyers(id) ON DELETE CASCADE
        )
    """)

    # DOCUMENTS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            appointment_id INTEGER,
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
        )
    """)

    connection.commit()
    connection.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully with all tables!")