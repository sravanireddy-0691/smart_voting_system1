import sqlite3

def init_db():
    conn = sqlite3.connect('voting_system.db')
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS voters (
            voter_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            aadhaar TEXT UNIQUE NOT NULL,
            mobile TEXT NOT NULL,
            has_voted INTEGER DEFAULT 0,
            voted_at DATETIME
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            party TEXT NOT NULL,
            symbol TEXT NOT NULL,
            votes INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voter_id TEXT,
            attempt_type TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            ip_address TEXT,
            status TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL
        )
    ''')

    cursor.execute("DELETE FROM voters")
    cursor.execute("DELETE FROM candidates")
    cursor.execute("DELETE FROM admins")

    sample_voters = [
        ('VOTER101', 'Sravani Reddy', '123456789012', '9876543210', 0, None),
        ('VOTER102', 'Pavani', '987654321098', '9876543211', 0, None),
        ('VOTER103', 'Bhargavi', '456789123045', '9876543212', 1, '2026-08-01 10:30:00'),
        ('VOTER104', 'Bhavana', '556677889900', '9876543213', 0, None)
        
        
    ]
    cursor.executemany("INSERT INTO voters VALUES (?, ?, ?, ?, ?, ?)", sample_voters)

    sample_candidates = [
        ('Yeduguri Sandinti RajasekharReddy Congress Party', 'YSRCP', '⚡'),
        ('Telugu Desham Party', 'TDP', '🌟'),
        ('Jana Sena', 'JS', '🕊️'),
        ('Bharatiya Janata Party', 'BJP', '☀️')
    ]
    cursor.executemany("INSERT INTO candidates (name, party, symbol) VALUES (?, ?, ?)", sample_candidates)

    cursor.execute("INSERT INTO admins VALUES (?, ?)", ('admin', 'adminpassword'))

    conn.commit()
    conn.close()
    print("Database initialized successfully with sample data!")

if __name__ == '__main__':
    init_db()